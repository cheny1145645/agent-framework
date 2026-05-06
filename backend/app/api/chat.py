from __future__ import annotations

from typing import Optional, Union

"""
聊天 API
POST /chat          — 同步对话
POST /chat/stream   — SSE 流式对话
POST /chat/abort    — 中止对话 (P0修复)
"""

import asyncio
import json
import time
from collections import OrderedDict
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse
from loguru import logger

from app.schemas import ChatRequest
from app.core.agent import agent
from app.core.memory.short import ShortTermMemory
from app.core.memory.mid import MidTermMemory
from app.core.logger import (
    log_api_request, log_api_response, log_sse_event,
    log_agent_start, log_agent_end, log_error, log_tool_call, log_tool_result
)

# P0: 添加中止控制
_abort_flags: dict = {}  # conversation_id(str) -> asyncio.Event
_session_last_used: dict = {}  # conversation_id(str) -> last_used_timestamp
_session_key_to_conv: dict = {}  # session_key(UUID) -> conversation_id(str)，用于 abort 反查


class AbortRequest(BaseModel):
    session_key: str = Field(alias="sessionKey")
    run_id: Optional[str] = Field(default=None, alias="runId")

    model_config = {"populate_by_name": True}


router = APIRouter(prefix="/chat", tags=["chat"])

# 会话级短期记忆（每个 worker 独立，用数据库兜底）
# 使用 OrderedDict 实现 LRU 淘汰，最多保留 100 个会话
_session_memories: OrderedDict[int, ShortTermMemory] = OrderedDict()
_MAX_SESSIONS = 100
_mid = MidTermMemory()


def get_memory(conv_id: Optional[Union[int, str]]) -> ShortTermMemory:
    """获取或创建会话的短期记忆，超过上限时淘汰最旧的会话"""
    # conv_id 可以是 int（数据库ID）或 str（UUID字符串），直接用作 key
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

    # 更新最后使用时间
    _session_last_used[conv_id] = time.time()

    return _session_memories[conv_id]


def clear_memory(conv_id: int | str) -> None:
    """清除会话的短期记忆和最后使用时间"""
    _session_memories.pop(conv_id, None)
    _session_last_used.pop(conv_id, None)


def cleanup_idle_sessions(max_idle_seconds: int = 3600) -> int:
    """清理超过 max_idle_seconds 未使用的会话，返回清理数量"""
    import time
    now = time.time()
    cleaned = 0
    keys_to_remove = [
        k for k, t in _session_last_used.items()
        if now - t > max_idle_seconds
    ]
    for key in keys_to_remove:
        _session_memories.pop(key, None)
        _session_last_used.pop(key, None)
        cleaned += 1
    return cleaned


@router.post("")
async def chat(req: ChatRequest):
    """同步对话接口 - 带强日志"""
    start_time = time.time()
    
    # 记录请求
    log_api_request("POST", "/api/chat", {
        "conversation_id": req.conversation_id,
        "message": req.message[:100] + "..." if len(req.message) > 100 else req.message,
        "use_tools": req.use_tools,
        "enable_skills": req.enable_skills
    })
    
    try:
        conv_id = req.conversation_id
        if not conv_id:
            conv = await _mid.create_conversation()
            conv_id = conv.id
            logger.info(f"🆕 创建新会话: {conv_id}")

        memory = get_memory(conv_id)

        # 检查是否需要压缩
        if memory.should_compress():
            logger.debug(f"🗜️ 会话 {conv_id} 需要压缩记忆")
            await asyncio.to_thread(memory.compress)

        # 记录 Agent 启动
        log_agent_start(conv_id, req.message)
        
        result = await agent.chat(req.message, memory)
        
        # 记录 Agent 结束
        log_agent_end(conv_id, result["content"], len(result.get("tool_calls", [])))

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

        duration_ms = (time.time() - start_time) * 1000
        response_data = {
            "conversation_id": conv_id,
            "content": result["content"],
            "tool_calls": result["tool_calls"],
            "model": result["model"],
            "latency_ms": result["latency_ms"],
        }
        log_api_response("/api/chat", 200, response_data, duration_ms)
        
        return response_data
        
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        log_error("同步对话", e, {"conversation_id": req.conversation_id})
        log_api_response("/api/chat", 500, {"error": str(e)}, duration_ms)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stream")
async def chat_stream(req: ChatRequest):
    """
    SSE 流式对话接口 - 带强日志和中止功能
    返回事件流: conversation → tool_call → content chunks → done
    """
    conv_id = req.conversation_id
    
    # 记录请求
    log_api_request("POST", "/api/chat/stream", {
        "conversation_id": conv_id,
        "message": req.message[:100] + "..." if len(req.message) > 100 else req.message
    })
    
    # P0: 初始化中止标志
    abort_event = asyncio.Event()
    if conv_id:
        conv_id = str(conv_id)  # 统一为 str 类型
        _abort_flags[conv_id] = abort_event

    async def event_generator():
        nonlocal conv_id
        start_time = time.time()
        
        try:
            # 确保会话存在
            if not conv_id:
                conv = await _mid.create_conversation()
                conv_id = str(conv.id)
                log_sse_event("conversation", {"id": conv_id}, conv_id)
                yield {"event": "conversation", "data": json.dumps({"id": conv_id})}

            memory = get_memory(conv_id)

            if memory.should_compress():
                await asyncio.to_thread(memory.compress)

            tool_calls = []
            full_content = ""

            # 记录 Agent 启动
            log_agent_start(conv_id, req.message)

            async for event in agent.chat_stream(req.message, memory):
                # P0: 检查是否被中止
                if abort_event.is_set():
                    logger.info(f"会话 {conv_id} 被用户中止")
                    yield {"event": "aborted", "data": json.dumps({"reason": "用户中止"})}
                    break

                etype = event["type"]
                log_sse_event(etype, event.get("data", "")[:100], conv_id)

                if etype == "tool_call":
                    tc_data = event["data"]
                    tool_calls.append(tc_data)
                    log_tool_call(tc_data.get("name", "unknown"), tc_data.get("params", {}), conv_id)
                    try:
                        yield {
                            "event": "tool_call",
                            "data": json.dumps(tc_data, ensure_ascii=False),
                        }
                    except Exception as send_err:
                        logger.warning(f"SSE 发送失败: {send_err}")
                        yield {"event": "error", "data": json.dumps({"error": "SSE 发送失败，请刷新重试"})}
                        return
                    
                elif etype == "content":
                    full_content += event["data"]
                    try:
                        yield {"event": "content", "data": json.dumps({"chunk": event["data"]})}
                    except Exception as send_err:
                        logger.warning(f"SSE 内容发送失败: {send_err}")
                        yield {"event": "error", "data": json.dumps({"error": "连接中断，内容可能不完整"})}
                        return

                elif etype == "skill_created":
                    try:
                        yield {"event": "skill_created", "data": json.dumps(event["data"], ensure_ascii=False)}
                    except Exception as send_err:
                        logger.warning(f"SSE skill_created 发送失败: {send_err}")
                    continue

                elif etype == "done":
                    # 记录 Agent 结束
                    duration_ms = (time.time() - start_time) * 1000
                    log_agent_end(conv_id, full_content, len(tool_calls))
                    
                    # 持久化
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
                        logger.info(f"💾 会话 {conv_id} 持久化成功")
                    except asyncio.TimeoutError:
                        logger.warning(f"持久化超时，跳过")
                    except Exception as db_err:
                        logger.error(f"持久化失败: {db_err}")

                    yield {"event": "done", "data": json.dumps({"conversation_id": conv_id})}

        except Exception as e:
            log_error(f"SSE流式对话 [conv:{conv_id}]", e)
            import traceback
            traceback.print_exc()
            yield {"event": "error", "data": json.dumps({"error": str(e)})}
        finally:
            # 清理中止标志
            if conv_id in _abort_flags:
                del _abort_flags[conv_id]

    return EventSourceResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


# P0: 添加中止路由
@router.post("/abort")
async def chat_abort(body: AbortRequest):
    """中止指定会话的对话"""
    conv_id = body.session_key
    log_api_request("POST", "/api/chat/abort", {"conversation_id": conv_id, "run_id": body.run_id})

    if conv_id in _abort_flags:
        _abort_flags[conv_id].set()
        logger.info(f"会话 {conv_id} 中止信号已发送")
        log_api_response("/api/chat/abort", 200, {"status": "aborting"}, 0)
        return {"status": "aborting", "conversation_id": conv_id}
    else:
        logger.warning(f"会话 {conv_id} 不存在或已结束，无法中止")
        log_api_response("/api/chat/abort", 404, {"error": "会话不存在"}, 0)
        raise HTTPException(status_code=404, detail="会话不存在或已结束")


def set_abort_flag(session_key: str) -> bool:
    """设置中止标志，返回是否成功（供 Gateway 调用）"""
    if session_key in _abort_flags:
        _abort_flags[session_key].set()
        return True
    return False


def set_abort_flag_by_conv_id(conv_id: int) -> bool:
    """按 conversation_id(int) 设置中止标志（供 Gateway 端直接调用）"""
    key = str(conv_id)
    if key in _abort_flags:
        _abort_flags[key].set()
        return True
    return False


@router.delete("/session/{conv_id}")
async def clear_session(conv_id: str):
    """清除会话的短期记忆（中期记忆保留在数据库）"""
    log_api_request("DELETE", f"/api/chat/session/{conv_id}")
    clear_memory(conv_id)
    # P0: 同时清除中止标志
    if conv_id in _abort_flags:
        del _abort_flags[conv_id]
    logger.info(f"🧹 会话 {conv_id} 短期记忆已清除")
    log_api_response(f"/api/chat/session/{conv_id}", 200, {"status": "ok"}, 0)
    return {"status": "ok"}
