from __future__ import annotations

"""对话管理 API"""

from fastapi import APIRouter
from app.schemas import ConversationCreate, ConversationResponse
from app.core.memory.mid import MidTermMemory

router = APIRouter(prefix="/conversations", tags=["conversations"])
_mid = MidTermMemory()


@router.get("", response_model=list[ConversationResponse])
async def list_conversations():
    """列出所有对话"""
    convs = await _mid.list_conversations(limit=100)
    return [
        ConversationResponse(
            id=c.id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in convs
    ]


@router.post("", response_model=ConversationResponse)
async def create_conversation(body: ConversationCreate):
    """创建新对话"""
    conv = await _mid.create_conversation(body.title)
    return ConversationResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.get("/{conv_id}", response_model=ConversationResponse)
async def get_conversation(conv_id: str):
    conv = await _mid.get_conversation(conv_id)
    if not conv:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="对话不存在")
    return ConversationResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.delete("/{conv_id}")
async def delete_conversation(conv_id: str):
    """删除对话（同时清除短期记忆）"""
    from app.api.chat import _session_memories
    if conv_id in _session_memories:
        del _session_memories[conv_id]
    return {"status": "ok"}
