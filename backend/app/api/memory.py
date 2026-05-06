from __future__ import annotations

"""记忆 API"""

from typing import Union
from fastapi import APIRouter
from app.core.memory.mid import MidTermMemory

router = APIRouter(prefix="/memory", tags=["memory"])
_mid = MidTermMemory()


@router.get("/stats")
async def get_stats():
    """获取记忆统计数据"""
    return await _mid.get_stats()


@router.get("/conversations/{conv_id}/messages")
async def get_messages(conv_id: Union[int, str], limit: int = 50):
    """获取对话消息历史"""
    msgs = await _mid.get_conversation_messages(conv_id, limit)
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "tool_calls": m.tool_calls,
            "model": m.model,
            "latency_ms": m.latency_ms,
            "created_at": m.created_at.isoformat(),
        }
        for m in msgs
    ]
