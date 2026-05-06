from __future__ import annotations

"""对话管理 API"""

from fastapi import APIRouter
from app.schemas import ConversationCreate, ConversationResponse
from app.core.memory.mid import MidTermMemory
from app.core.logger import log_api_request, log_api_response
import time

router = APIRouter(prefix="/conversations", tags=["conversations"])
_mid = MidTermMemory()


@router.get("", response_model=list[ConversationResponse])
async def list_conversations():
    """列出所有对话"""
    start = time.time()
    log_api_request("GET", "/api/conversations")
    
    convs = await _mid.list_conversations(limit=100)
    response = [
        ConversationResponse(
            id=c.id,
            title=c.title,
            sessionKey=c.session_key,  # P0: 返回 sessionKey
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in convs
    ]
    
    duration = (time.time() - start) * 1000
    log_api_response("/api/conversations", 200, {"count": len(response)}, duration)
    return response


@router.post("", response_model=ConversationResponse)
async def create_conversation(body: ConversationCreate):
    """创建新对话"""
    start = time.time()
    log_api_request("POST", "/api/conversations", {"title": body.title})
    
    conv = await _mid.create_conversation(body.title)
    response = ConversationResponse(
        id=conv.id,
        title=conv.title,
        sessionKey=conv.session_key,  # P0: 返回 sessionKey
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )
    
    duration = (time.time() - start) * 1000
    log_api_response("/api/conversations", 200, {"id": conv.id, "sessionKey": conv.session_key}, duration)
    return response


@router.get("/{conv_id}", response_model=ConversationResponse)
async def get_conversation(conv_id: str):
    start = time.time()
    log_api_request("GET", f"/api/conversations/{conv_id}")
    
    conv = await _mid.get_conversation(conv_id)
    if not conv:
        from fastapi import HTTPException
        log_api_response(f"/api/conversations/{conv_id}", 404, {"error": "对话不存在"}, (time.time()-start)*1000)
        raise HTTPException(status_code=404, detail="对话不存在")
    
    response = ConversationResponse(
        id=conv.id,
        title=conv.title,
        sessionKey=conv.session_key,  # P0: 返回 sessionKey
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )
    
    duration = (time.time() - start) * 1000
    log_api_response(f"/api/conversations/{conv_id}", 200, {"id": conv.id}, duration)
    return response


@router.delete("/{conv_id}")
async def delete_conversation(conv_id: str):
    """删除对话（同时清除短期记忆）"""
    start = time.time()
    log_api_request("DELETE", f"/api/conversations/{conv_id}")
    
    from app.api.chat import _session_memories, _abort_flags
    # 删除会话记忆
    if conv_id in _session_memories:
        del _session_memories[conv_id]
    # 删除中止标志
    if conv_id in _abort_flags:
        del _abort_flags[conv_id]
    # 删除数据库记录
    success = await _mid.delete_conversation(int(conv_id))
    
    duration = (time.time() - start) * 1000
    log_api_response(f"/api/conversations/{conv_id}", 200 if success else 404, {"status": "ok" if success else "not_found"}, duration)
    return {"status": "ok" if success else "not_found"}
