"""
长期记忆：向量库语义检索
基于嵌入向量做相似度搜索，补充中期记忆的精确 CRUD

使用 sqlite-vss（SQLite 向量扩展）实现，无需外部向量库服务。
降级方案：向量库不可用时退化为关键词+BM25 朴素搜索。
"""

from __future__ import annotations

import re
import json
import asyncio
import sqlite3
import math
from datetime import datetime, timezone
from typing import Optional
from pathlib import Path
from dataclasses import dataclass
from loguru import logger

from app.config import settings

# --- 向量库降级策略 ---
USE_VECTOR = False
_vector_store: Optional[object] = None


def _init_vector_store():
    """尝试初始化 sqlite-vss 向量库，失败则静默降级"""
    global USE_VECTOR, _vector_store
    try:
        import sqlite_vss

        db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(db_path))
        conn.enable_load_extension(True)
        sqlite_vss.load(conn)

        conn.execute(
            "CREATE TABLE IF NOT EXISTS long_memories ("
            "  id TEXT PRIMARY KEY,"
            "  content TEXT NOT NULL,"
            "  category TEXT DEFAULT 'general',"
            "  importance REAL DEFAULT 0.5,"
            "  tags TEXT DEFAULT '[]',"
            "  created_at TEXT"
            ")"
        )
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS long_memories_vss "
            "USING vss0(embedding(384))"
        )
        conn.commit()

        USE_VECTOR = True
        _vector_store = conn
        logger.info(f"长期记忆向量库初始化成功: {db_path}")
        return conn
    except ImportError:
        logger.warning("sqlite-vss 未安装，长期记忆退化为关键词搜索")
    except Exception as e:
        logger.warning(f"向量库初始化失败，退化为关键词搜索: {e}")
    return None


# 延迟初始化
_conn = None


def _get_conn():
    global _conn
    if _conn is None:
        _conn = _init_vector_store()
    return _conn


# ===============================
# 数据模型
# ===============================


@dataclass
class LongMemory:
    id: str
    content: str
    category: str
    importance: float
    tags: list[str]
    embedding: Optional[list[float]]
    created_at: str


# ===============================
# 嵌入向量生成（降级 + Ollama 支持）
# ===============================


async def _generate_embedding(text: str) -> Optional[list[float]]:
    """生成文本嵌入向量，优先 Ollama 本地，失败则返回 None"""
    # 方案1: Ollama embeddings（本地，零成本）
    if settings.LLM_PROVIDER == "ollama" and settings.LLM_BASE_URL:
        try:
            import httpx

            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{settings.LLM_BASE_URL}/api/embeddings",
                    json={"model": "mxbai-embed-large", "prompt": text[:2000]},
                )
                if resp.status_code == 200:
                    return resp.json().get("embedding")
        except Exception:
            pass

    # 方案2: OpenAI 兼容接口
    if settings.LLM_API_KEY:
        try:
            import httpx

            base = settings.LLM_BASE_URL or "https://api.openai.com/v1"
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{base}/embeddings",
                    headers={
                        "Authorization": f"Bearer {settings.LLM_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={"model": "text-embedding-3-small", "input": text[:2000]},
                )
                if resp.status_code == 200:
                    return resp.json()["data"][0]["embedding"]
        except Exception:
            pass

    return None


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """计算余弦相似度"""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _bm25_score(query: str, document: str, k1=1.5, b=0.75) -> float:
    """朴素 BM25 评分（降级方案）"""
    query_terms = re.findall(r"[\w]+", query.lower())
    doc_terms = re.findall(r"[\w]+", document.lower())
    doc_len = len(doc_terms)
    avg_len = doc_len + 1
    freq = {t: doc_terms.count(t) for t in query_terms}
    score = 0.0
    N = max(len(doc_terms), 1)
    for term, f in freq.items():
        idf = math.log((N - f + 0.5) / (f + 0.5) + 1)
        score += idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * doc_len / avg_len))
    return score


# ===============================
# 核心操作
# ===============================


class LongTermMemory:
    """长期记忆：向量检索 + 降级 BM25 + 直接 CRUD"""

    # 降级阈值：向量不可用时用 BM25
    BM25_THRESHOLD = 0.1

    def __init__(self):
        self._conn = _get_conn()
        self._pending: list[dict] = []  # 缓存待写入

    # --- 写入 ---
    async def add(
        self,
        content: str,
        category: str = "general",
        importance: float = 0.5,
        tags: list[str] = None,
    ) -> LongMemory:
        """添加长期记忆，自动生成嵌入向量"""
        import uuid

        mem_id = str(uuid.uuid4())[:12]
        tags = tags or []

        # 生成向量（异步，不阻塞）
        embedding = await _generate_embedding(content)

        memory = LongMemory(
            id=mem_id,
            content=content,
            category=category,
            importance=importance,
            tags=tags,
            embedding=embedding,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        if self._conn and USE_VECTOR and embedding:
            try:
                self._conn.execute(
                    "INSERT INTO long_memories VALUES (?, ?, ?, ?, ?, ?)",
                    (mem_id, content, category, importance, json.dumps(tags), memory.created_at),
                )
                embedding_str = json.dumps(embedding)
                self._conn.execute(
                    "INSERT INTO long_memories_vss(rowid, embedding) VALUES ("
                    "(SELECT rowid FROM long_memories WHERE id=?), ?)",
                    (mem_id, embedding_str),
                )
                self._conn.commit()
            except Exception as e:
                logger.warning(f"向量库写入失败，退化存储: {e}")
                self._save_plain_db(mem_id, memory)
        else:
            self._save_plain_db(mem_id, memory)

        logger.debug(f"长期记忆写入: {mem_id} ({category}), 向量={embedding is not None}")
        return memory

    def _save_plain_db(self, mem_id: str, memory: LongMemory):
        """无向量模式：只写 plain 表"""
        db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            "CREATE TABLE IF NOT EXISTS long_memories ("
            "  id TEXT PRIMARY KEY,"
            "  content TEXT NOT NULL,"
            "  category TEXT DEFAULT 'general',"
            "  importance REAL DEFAULT 0.5,"
            "  tags TEXT DEFAULT '[]',"
            "  created_at TEXT"
            ")"
        )
        conn.execute(
            "INSERT OR REPLACE INTO long_memories VALUES (?, ?, ?, ?, ?, ?)",
            (
                mem_id,
                memory.content,
                memory.category,
                memory.importance,
                json.dumps(memory.tags),
                memory.created_at,
            ),
        )
        conn.commit()
        conn.close()

    # --- 检索 ---
    async def search(
        self, query: str, top_k: int = 5, category: str = None
    ) -> list[LongMemory]:
        """语义检索记忆，支持向量搜索或 BM25 降级"""
        results: list[tuple[LongMemory, float]] = []

        if self._conn and USE_VECTOR:
            # 方案1: 向量检索
            query_emb = await _generate_embedding(query)
            if query_emb:
                try:
                    db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
                    conn = sqlite3.connect(str(db_path))
                    conn.enable_load_extension(True)
                    try:
                        import sqlite_vss

                        sqlite_vss.load(conn)
                    except Exception:
                        pass

                    cur = conn.execute(
                        """
                        SELECT lm.*, lv.embedding,
                               vss_search.distance as vss_dist
                        FROM long_memories_vss lv
                        JOIN long_memories lm ON lm.rowid = lv.rowid
                        WHERE lm.category = ?
                        ORDER BY lv.vss_search.distance ASC
                        LIMIT ?
                        """,
                        (category or "general", top_k),
                    )
                    for row in cur.fetchall():
                        emb = None  # vss 查询不返回 embedding 列，通过 separate join 获取
                        sim = 1.0 - (row[-1] or 0.0)  # distance越小越相似
                        sim = _cosine_similarity(query_emb, emb) if emb else 0.0
                        mem = LongMemory(
                            id=row[0],
                            content=row[1],
                            category=row[2],
                            importance=row[3],
                            tags=json.loads(row[4] or "[]"),
                            embedding=emb,
                            created_at=row[5],
                        )
                        results.append((mem, sim))
                    conn.close()
                except Exception as e:
                    logger.warning(f"向量检索异常，降级 BM25: {e}")

        # 方案2: BM25 降级搜索（向量不可用时或结果不足时）
        if len(results) < top_k:
            db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
            if db_path.exists():
                conn = sqlite3.connect(str(db_path))
                cur = conn.execute(
                    "SELECT * FROM long_memories WHERE category = ? OR ? IS NULL",
                    (category or "general", category),
                )
                seen_ids = {r[0] for r, _ in results}
                for row in cur.fetchall():
                    if row[0] in seen_ids:
                        continue
                    bm25 = _bm25_score(query, row[1])
                    if bm25 > self.BM25_THRESHOLD:
                        mem = LongMemory(
                            id=row[0],
                            content=row[1],
                            category=row[2],
                            importance=row[3],
                            tags=json.loads(row[4] or "[]"),
                            embedding=None,
                            created_at=row[5],
                        )
                        results.append((mem, bm25))
                conn.close()

        # 按得分排序，取 top_k
        results.sort(key=lambda x: x[1], reverse=True)
        return [mem for mem, _ in results[:top_k]]

    # --- 列表 ---
    def list_all(self, category: str = None, limit: int = 100) -> list[LongMemory]:
        """列出记忆（按重要性/时间）"""
        db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
        if not db_path.exists():
            return []

        conn = sqlite3.connect(str(db_path))
        if category:
            cur = conn.execute(
                "SELECT * FROM long_memories WHERE category = ? "
                "ORDER BY importance DESC, created_at DESC LIMIT ?",
                (category, limit),
            )
        else:
            cur = conn.execute(
                "SELECT * FROM long_memories "
                "ORDER BY importance DESC, created_at DESC LIMIT ?",
                (limit,),
            )

        memories = [
            LongMemory(
                id=row[0],
                content=row[1],
                category=row[2],
                importance=row[3],
                tags=json.loads(row[4] or "[]"),
                embedding=None,
                created_at=row[5],
            )
            for row in cur.fetchall()
        ]
        conn.close()
        return memories

    # --- 删除 ---
    def delete(self, mem_id: str) -> bool:
        """删除指定记忆"""
        db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
        if not db_path.exists():
            return False

        conn = sqlite3.connect(str(db_path))
        cur = conn.execute("DELETE FROM long_memories WHERE id = ?", (mem_id,))
        conn.commit()
        affected = cur.rowcount
        conn.close()
        return affected > 0

    # --- 统计 ---
    def stats(self) -> dict:
        """获取长期记忆统计"""
        db_path = settings.PROJECT_ROOT / ".omniagent" / "long_memory.db"
        if not db_path.exists():
            return {"total": 0, "by_category": {}, "vector_enabled": USE_VECTOR}

        conn = sqlite3.connect(str(db_path))
        total = conn.execute("SELECT COUNT(*) FROM long_memories").fetchone()[0]
        cur = conn.execute(
            "SELECT category, COUNT(*) FROM long_memories GROUP BY category"
        )
        by_category = {row[0]: row[1] for row in cur.fetchall()}
        conn.close()
        return {
            "total": total,
            "by_category": by_category,
            "vector_enabled": USE_VECTOR,
        }


# 全局单例
long_memory = LongTermMemory()
