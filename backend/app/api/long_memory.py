"""
长期记忆 API
向量检索 + 直接 CRUD
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from app.core.memory.long import long_memory

router = APIRouter(prefix="/memory/long", tags=["long-memory"])


class MemoryAdd(BaseModel):
    content: str
    category: str = "general"
    importance: float = 0.5
    tags: list[str] = []


class MemorySearch(BaseModel):
    query: str
    top_k: int = 5
    category: Optional[str] = None


@router.get("/")
async def list_memories(
    category: str = None,
    limit: int = Query(100, le=500),
):
    """列出长期记忆"""
    memories = long_memory.list_all(category=category, limit=limit)
    return [
        {
            "id": m.id,
            "content": m.content,
            "category": m.category,
            "importance": m.importance,
            "tags": m.tags,
            "created_at": m.created_at,
        }
        for m in memories
    ]


@router.post("/")
async def add_memory(body: MemoryAdd):
    """添加长期记忆"""
    mem = await long_memory.add(
        content=body.content,
        category=body.category,
        importance=body.importance,
        tags=body.tags,
    )
    return {"id": mem.id, "created_at": mem.created_at}


@router.post("/search")
async def search_memories(body: MemorySearch):
    """语义检索记忆"""
    results = await long_memory.search(
        query=body.query,
        top_k=body.top_k,
        category=body.category,
    )
    return [
        {
            "id": m.id,
            "content": m.content,
            "category": m.category,
            "importance": m.importance,
            "tags": m.tags,
            "created_at": m.created_at,
        }
        for m in results
    ]


@router.delete("/{mem_id}")
async def delete_memory(mem_id: str):
    """删除长期记忆"""
    ok = long_memory.delete(mem_id)
    if not ok:
        raise HTTPException(status_code=404, detail="记忆不存在")
    return {"ok": True}


@router.get("/stats")
async def long_stats():
    """长期记忆统计"""
    return long_memory.stats()
