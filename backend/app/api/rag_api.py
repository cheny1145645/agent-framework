"""
RAG Pipeline API — 增强版检索增强生成
POST /api/rag/query       — 混合检索 + Rerank + 生成
POST /api/rag/ingest      — 文档入库
GET  /api/rag/stats       — RAG 统计信息
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger

from app.config import settings

router = APIRouter(prefix="/rag", tags=["rag"])


class RAGQueryRequest(BaseModel):
    """RAG 查询请求"""
    query: str
    top_k: int = 5
    use_rerank: bool = True
    use_bm25: bool = True
    use_vector: bool = True
    vector_weight: float = 0.7
    bm25_weight: float = 0.3


class RAGQueryResponse(BaseModel):
    """RAG 查询响应"""
    results: list
    query: str
    total: int
    method: str  # "vector", "bm25", "hybrid"


class RAGIngestRequest(BaseModel):
    """RAG 入库请求"""
    content: str
    category: str = "document"
    importance: float = 0.5
    tags: list[str] = []


# ===============================
# Reranking（轻量实现）
# ===============================


def _simple_rerank(query: str, documents: list[dict], top_k: int = 5) -> list[dict]:
    """
    简单 Reranking：基于查询和文档的词重叠 + 位置加权
    适用于无专门 Rerank 模型的情况。
    """
    query_terms = set(re.findall(r"[\w]+", query.lower()))
    reranked = []

    for i, doc in enumerate(documents):
        content = doc.get("content", "")
        content_lower = content.lower()
        content_terms = set(re.findall(r"[\w]+", content_lower))

        # 词重叠分数
        overlap = len(query_terms & content_terms)
        overlap_score = overlap / max(len(query_terms), 1)

        # 精确匹配bonus
        exact_bonus = 1.0 if query.lower() in content_lower else 0.0

        # 原始分数（如果有）
        original_score = doc.get("score", 0.5)

        # 综合分数
        final_score = original_score * 0.6 + overlap_score * 0.3 + exact_bonus * 0.1

        reranked.append({**doc, "rerank_score": final_score, "rank": i + 1})

    reranked.sort(key=lambda x: x["rerank_score"], reverse=True)
    return reranked[:top_k]


# ===============================
# Hybrid Search
# ===============================


async def _bm25_search(query: str, top_k: int = 10) -> list[dict]:
    """
    独立 BM25 搜索：强制走关键词检索，不依赖向量库。
    """
    import math
    import re
    from app.core.memory.long import long_memory

    db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
    if not db_path.exists():
        return []

    conn = sqlite3.connect(str(db_path))
    cur = conn.execute("SELECT * FROM long_memories")
    rows = cur.fetchall()
    conn.close()

    def bm25_score(doc_content: str) -> float:
        query_terms = re.findall(r"[\w]+", query.lower())
        doc_terms = re.findall(r"[\w]+", doc_content.lower())
        if not query_terms:
            return 0.0
        freq = {t: doc_terms.count(t) for t in query_terms}
        score = 0.0
        N = max(len(doc_terms), 1)
        avg_len = N
        for term, f in freq.items():
            idf = math.log((N - f + 0.5) / (f + 0.5) + 1)
            score += idf * (f * (1.5 + 1)) / (f + 1.5 * (1 - 0.75 + 0.75 * len(doc_terms) / avg_len))
        return score

    scored = []
    for row in rows:
        score = bm25_score(row[1])
        if score > 0.01:  # BM25 阈值
            scored.append(({
                "id": row[0],
                "content": row[1],
                "category": row[2],
                "importance": row[3],
                "tags": json.loads(row[4] or "[]"),
                "created_at": row[5],
                "score": score,
                "source": "bm25",
            }, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    return [doc for doc, _ in scored[:top_k]]


async def _hybrid_search(
    query: str,
    top_k: int = 5,
    use_vector: bool = True,
    use_bm25: bool = True,
    vector_weight: float = 0.7,
    bm25_weight: float = 0.3,
) -> list[dict]:
    """
    混合搜索：向量检索 + BM25，取前 N 条后 RRF 融合。
    """
    from app.core.memory.long import long_memory

    vector_scores: dict[str, tuple[dict, float]] = {}
    bm25_scores: dict[str, tuple[dict, float]] = {}

    # 向量搜索
    if use_vector:
        try:
            vector_results = await long_memory.search(query, top_k=top_k * 2)
            for m in vector_results:
                vector_scores[m.id] = ({
                    "id": m.id,
                    "content": m.content,
                    "category": m.category,
                    "importance": m.importance,
                    "tags": m.tags,
                    "created_at": m.created_at,
                    "score": 0.9 if m.embedding else 0.5,
                    "source": "vector",
                }, 0.9 if m.embedding else 0.5)
        except Exception as e:
            logger.warning(f"向量检索失败: {e}")

    # BM25 搜索（独立实现，不依赖 long_memory.search）
    if use_bm25:
        try:
            bm25_results = await _bm25_search(query, top_k=top_k * 2)
            for doc in bm25_results:
                if doc["id"] not in vector_scores:
                    bm25_scores[doc["id"]] = (doc, doc["score"])
        except Exception as e:
            logger.warning(f"BM25 检索失败: {e}")

    # RRF 融合（考虑权重）
    all_docs: dict[str, tuple[dict, float]] = {}

    # 向量来源：记录排名
    vector_rank = 1
    for doc_id in sorted(vector_scores.keys(), key=lambda x: vector_scores[x][1], reverse=True):
        doc, base_score = vector_scores[doc_id]
        rrf_score = vector_weight * (1.0 / (60 + vector_rank))
        if doc_id in all_docs:
            all_docs[doc_id] = (doc, all_docs[doc_id][1] + rrf_score)
        else:
            all_docs[doc_id] = (doc, rrf_score)
        vector_rank += 1

    # BM25 来源：记录排名
    bm25_rank = 1
    for doc_id in sorted(bm25_scores.keys(), key=lambda x: bm25_scores[x][1], reverse=True):
        doc, base_score = bm25_scores[doc_id]
        rrf_score = bm25_weight * (1.0 / (60 + bm25_rank))
        if doc_id in all_docs:
            all_docs[doc_id] = (doc, all_docs[doc_id][1] + rrf_score)
        else:
            all_docs[doc_id] = (doc, rrf_score)
        bm25_rank += 1

    # 按 RRF 分数排序
    fused_list = sorted(all_docs.values(), key=lambda x: x[1], reverse=True)
    return [doc for doc, _ in fused_list[:top_k]]


# ===============================
# API 端点
# ===============================


@router.post("/query", response_model=RAGQueryResponse)
async def rag_query(req: RAGQueryRequest):
    """
    RAG 查询：混合检索 + Rerank。
    返回最相关的 top_k 条记忆，支持 rerank 重排。
    """
    try:
        # 混合搜索
        results = await _hybrid_search(
            query=req.query,
            top_k=req.top_k * 2,  # 多取一些用于 rerank
            use_vector=req.use_vector,
            use_bm25=req.use_bm25,
            vector_weight=req.vector_weight,
            bm25_weight=req.bm25_weight,
        )

        # Rerank
        if req.use_rerank and results:
            results = _simple_rerank(req.query, results, top_k=req.top_k)

        # 格式化输出
        formatted = []
        for r in results:
            formatted.append({
                "id": r["id"],
                "content": r["content"][:500] + "..." if len(r["content"]) > 500 else r["content"],
                "category": r["category"],
                "importance": r["importance"],
                "source": r.get("source", "unknown"),
                "score": round(r.get("rerank_score", r.get("score", 0)), 4),
            })

        return RAGQueryResponse(
            results=formatted,
            query=req.query,
            total=len(formatted),
            method="hybrid_rerank" if req.use_rerank else "hybrid",
        )

    except Exception as e:
        logger.error(f"RAG 查询失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ingest")
async def rag_ingest(req: RAGIngestRequest):
    """
    RAG 入库：将内容写入长期记忆，自动生成向量。
    """
    try:
        from app.core.memory.long import long_memory

        memory = await long_memory.add(
            content=req.content,
            category=req.category,
            importance=req.importance,
            tags=req.tags,
        )

        return {
            "success": True,
            "id": memory.id,
            "message": f"内容已入库（向量={'是' if memory.embedding else '否'}）",
        }

    except Exception as e:
        logger.error(f"RAG 入库失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def rag_stats():
    """
    RAG 统计信息：记忆总数、各类别数量、向量状态等。
    """
    try:
        from app.core.memory.long import long_memory

        stats = long_memory.stats()
        return {
            "total_memories": stats["total"],
            "by_category": stats["by_category"],
            "vector_enabled": stats.get("vector_enabled", False),
            "rerank_available": True,
            "hybrid_search_available": True,
        }

    except Exception as e:
        logger.error(f"RAG 统计失败: {e}")
        return {
            "total_memories": 0,
            "by_category": {},
            "error": str(e),
        }
