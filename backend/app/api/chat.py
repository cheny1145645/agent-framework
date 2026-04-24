from __future__ import annotations

"""
聊天 API
POST /chat          — 同步对话
POST /chat/stream   — SSE 流式对话
"""

import asyncio
import json
from collections import OrderedDict
from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse
from loguru import logger

from app.schemas import ChatRequest
from app.core.agent import agent
from app.core.memory.short import ShortTermMemory
from app.core.memory.mid import MidTermMemory

router = APIRouter(prefix="/chat", tags=["chat"])

# 会话级短期记忆（每个 worker 独立，用数据库兜底）
# 使用 OrderedDict 实现 LRU 淘汰，最多保留 100 个会话
_session_memories: OrderedDict[int, ShortTermMemory] = OrderedDict()
_MAX_SESSIONS = 100
_mid = MidTermMemory()


def get_memory(conv_id: str) -> ShortTermMemory:
    """获取或创建会话的短期记忆，超过上限时淘汰最旧的会话"""
    if conv_id not in _session_memories:
        # LRU 淘汰：如果超过上限，移除最旧的条目
        if len(_session_memories) >= _MAX_SESSIONS:
            oldest_key = next(iter(_session_memories))
            logger.debug(f"LRU 淘汰会话: {oldest_key}")
            _session_memories.pop(oldest_key)
        _session_memories[conv_id] = ShortTermMemory()
    else:
        # 移到末尾（最近使用）
        _session_memories.move_to_end(conv_id)
    return _session_memories[conv_id]


def clear_memory(conv_id: int) -> None:
    """清除会话的短期记忆"""
    _session_memories.pop(conv_id, None)


def cleanup_idle_sessions(max_idle_seconds: int = 3600) -> int:
    """清理超过 max_idle_seconds 未使用的会话，返回清理数量"""
    cleaned = 0
    # 从头遍历（最旧的），保留后半段（最近使用的）
    keys_to_remove = list(_session_memories.keys())[:- _MAX_SESSIONS // 2] if len(_session_memories) > _MAX_SESSIONS // 2 else []
    for key in keys_to_remove:
        _session_memories.pop(key, None)
        cleaned += 1
    return cleaned


@router.post("")
async def chat(req: ChatRequest):
    """同步对话接口"""
    try:
        conv_id = req.conversation_id
        if not conv_id:
            conv = await _mid.create_conversation()
            conv_id = conv.id

        memory = get_memory(conv_id)

        # 检查是否需要压缩（同步调用，用 to_thread 避免阻塞事件循环）
        if memory.should_compress():
            await asyncio.to_thread(memory.compress)

        result = await agent.chat(req.message, memory)

        # 持久化到数据库
        await _mid.save_message(
            conversation_id=conv_id,
            role="user",
            content=req.message,
        )
        await _mid.save_message(
            conversation_id=conv_id,
            role="assistant",
            content=result["content"],
            tool_calls=result["tool_calls"],
            model=result["model"],
            latency_ms=result["latency_ms"],
        )

        return {
            "conversation_id": conv_id,
            "content": result["content"],
            "tool_calls": result["tool_calls"],
            "model": result["model"],
            "latency_ms": result["latency_ms"],
        }
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stream")
async def chat_stream(req: ChatRequest):
    """
    SSE 流式对话接口
    返回事件流: conversation → tool_call → content chunks → done
    """
    conv_id = req.conversation_id

    async def event_generator():
        nonlocal conv_id
        try:
            # P1-2: 确保会话存在
            if not conv_id:
                conv = await _mid.create_conversation()
                conv_id = str(conv.id)
                yield {"event": "conversation", "data": json.dumps({"id": conv_id})}

            memory = get_memory(conv_id)

            if memory.should_compress():
                await asyncio.to_thread(memory.compress)

            tool_calls = []
            full_content = ""
            error_occurred = False

            async for event in agent.chat_stream(req.message, memory):
                # P1-2: 错误恢复 - 如果已发送过错误，跳过后续事件
                if error_occurred:
                    continue

                etype = event["type"]

                if etype == "tool_call":
                    tc_data = event["data"]
                    tool_calls.append(tc_data)
                    try:
                        yield {
                            "event": "tool_call",
                            "data": json.dumps(tc_data, ensure_ascii=False),
                        }
                    except Exception as send_err:
                        logger.warning(f"SSE 发送失败: {send_err}")
                        error_occurred = True
                        yield {"event": "error", "data": json.dumps({"error": "SSE 发送失败，请刷新重试"})}
                        continue

                elif etype == "content":
                    full_content += event["data"]
                    try:
                        yield {"event": "content", "data": json.dumps({"chunk": event["data"]})}
                    except Exception as send_err:
                        logger.warning(f"SSE 内容发送失败: {send_err}")
                        error_occurred = True
                        yield {"event": "error", "data": json.dumps({"error": "连接中断，内容可能不完整"})}
                        continue

                elif etype == "done":
                    # P1-2: 持久化（带超时保护）
                    try:
                        await asyncio.wait_for(
                            asyncio.gather(
                                _mid.save_message(conversation_id=conv_id, role="user", content=req.message),
                                _mid.save_message(
                                    conversation_id=conv_id,
                                    role="assistant",
                                    content=full_content,
                                    tool_calls=tool_calls,
                                    model=agent.llm_model,
                                ),
                            ),
                            timeout=10.0,
                        )
                    except asyncio.TimeoutError:
                        logger.warning(f"持久化超时，跳过")
                    except Exception as db_err:
                        logger.error(f"持久化失败: {db_err}")

                    yield {"event": "done", "data": json.dumps({"conversation_id": conv_id})}

        except Exception as e:
            logger.error(f"Stream error: {e}")
            import traceback
            traceback.print_exc()
            yield {"event": "error", "data": json.dumps({"error": str(e)})}

    return EventSourceResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.delete("/session/{conv_id}")
async def clear_session(conv_id: str):
    """清除会话的短期记忆（中期记忆保留在数据库）"""
    clear_memory(conv_id)
    return {"status": "ok"}
