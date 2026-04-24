from __future__ import annotations

"""
OmniAgent Backend — FastAPI 入口
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
import sys
import os
import json

# Loguru 配置
logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:HH:mm:ss}</green> | <level>{level}</level> | <level>{message}</level>",
    level="INFO",
)

from app.config import settings
from app.models.database import init_db
from app.schemas import ChatRequest
from app.api import chat_router, conversations_router, memory_router, long_memory_router, tools_router, skills_router, config_router, coordinator_router, rag_router
from app.api.search_config import router as search_config_router
from app.api.mcp_api import router as mcp_router, load_saved_servers
from app.api.scheduler_api import router as scheduler_router, start_scheduler, stop_scheduler
from app.api.mcp_presets_api import router as mcp_presets_router
from app.api.agent_templates_api import router as agent_templates_router
from app.api.multimodal_api import router as multimodal_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动
    logger.info("OmniAgent 启动中...")
    await init_db()
    logger.info(f"数据库初始化完成: {settings.DATA_DIR}")
    logger.info(f"LLM 配置: {settings.LLM_BASE_URL} / {settings.LLM_MODEL}")
    # 注册 HitL Hook
    from app.core.hitl import register_hitl
    register_hitl()
    # 加载已保存的 MCP Servers
    await load_saved_servers()
    # 启动任务调度器
    start_scheduler()
    yield
    # 关闭
    stop_scheduler()
    logger.info("OmniAgent 关闭")


app = FastAPI(
    title="OmniAgent API",
    description="融合 OpenClaw + Hermes + WorkBuddy 的自研 Agent 框架",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由（统一加 /api 前缀）
app.include_router(chat_router, prefix="/api")
app.include_router(conversations_router, prefix="/api")
app.include_router(memory_router, prefix="/api")
app.include_router(long_memory_router, prefix="/api")
app.include_router(tools_router, prefix="/api")
app.include_router(skills_router, prefix="/api")
app.include_router(search_config_router, prefix="/api")
app.include_router(config_router, prefix="/api")
app.include_router(mcp_router, prefix="/api")
app.include_router(mcp_presets_router, prefix="/api")
app.include_router(scheduler_router, prefix="/api")
app.include_router(coordinator_router, prefix="/api")
app.include_router(rag_router, prefix="/api")
app.include_router(agent_templates_router, prefix="/api")
app.include_router(multimodal_router, prefix="/api")

# P1-1: Trace API
from app.core.trace import create_trace_api
app.include_router(create_trace_api(), prefix="/api")

# 静态文件 — CDN 前端（直接用浏览器打开，无需 npm）
# __file__ = E:\agent-framework\backend\app\main.py
# parent = E:\agent-framework\backend
# grandparent = E:\agent-framework
frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "ui-preview.html")
if os.path.exists(frontend_path):
    @app.get("/")
    async def serve_frontend():
        return FileResponse(frontend_path, media_type="text/html")

    @app.get("/ui")
    async def serve_ui():
        return FileResponse(frontend_path, media_type="text/html")


@app.get("/api")
async def root():
    return {
        "name": "OmniAgent",
        "version": "0.1.0",
        "status": "running",
        "llm": f"{settings.LLM_BASE_URL}/{settings.LLM_MODEL}",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


# ===================== WebSocket Gateway =====================

@app.websocket("/ws")
async def websocket_gateway(websocket: WebSocket):
    """
    简化的 WebSocket Gateway 端点
    支持基本的 connect/disconnect/ping 协议
    """
    await websocket.accept()
    logger.info("WebSocket 客户端连接")

    try:
        while True:
            data = await websocket.receive_text()
            try:
                frame = json.loads(data)
                frame_type = frame.get("type", "")

                if frame_type == "connect":
                    # 连接握手
                    await websocket.send_json({
                        "type": "hello-ok",
                        "protocol": 1,
                        "server": {
                            "version": "0.1.0",
                            "uptimeMs": 0,
                        },
                        "features": {
                            "methods": ["ping", "chat.send", "chat.history"],
                            "events": ["message", "typing", "session.updated"],
                        },
                        "snapshot": {
                            "sessionsCount": 0,
                            "uptimeMs": 0,
                        }
                    })
                    logger.info("Gateway handshake 完成")

                elif frame_type == "ping":
                    await websocket.send_json({"type": "pong"})

                elif frame_type == "req":
                    # 请求处理
                    method = frame.get("method", "")
                    req_id = frame.get("id")
                    params = frame.get("params", {})

                    if method == "ping":
                        await websocket.send_json({"type": "res", "id": req_id, "ok": True, "result": {}})

                    elif method == "chat.send":
                        # 通过 HTTP API 转发（避免在 WS 内阻塞）
                        from app.api.chat import chat
                        try:
                            result = await chat(
                                ChatRequest(
                                    message=params.get("message", ""),
                                    conversation_id=params.get("conversation_id"),
                                    stream=False,
                                )
                            )
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": True,
                                "result": {"reply": result["content"], "conversation_id": result["conversation_id"]}
                            })
                        except Exception as e:
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": False,
                                "error": {"code": "CHAT_ERROR", "message": str(e)}
                            })

                    elif method == "chat.history":
                        try:
                            from app.core.memory.mid import MidTermMemory
                            mid = MidTermMemory()
                            conv_id = params.get("conversation_id")
                            if conv_id:
                                conv = await mid.get_conversation(int(conv_id))
                                msgs = await mid.get_conversation_messages(int(conv_id)) if conv else []
                            else:
                                msgs = []
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": True,
                                "result": {"messages": [{"role": m.role, "content": m.content} for m in msgs]}
                            })
                        except Exception as e:
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": False,
                                "error": {"code": "HISTORY_ERROR", "message": str(e)}
                            })

                    else:
                        await websocket.send_json({
                            "type": "res",
                            "id": req_id,
                            "ok": False,
                            "error": {
                                "code": "METHOD_NOT_FOUND",
                                "message": f"方法 '{method}' 暂未实现，请使用 HTTP API",
                            }
                        })

                else:
                    await websocket.send_json({
                        "type": "res",
                        "id": frame.get("id", ""),
                        "ok": False,
                        "error": {
                            "code": "UNKNOWN_FRAME",
                            "message": f"未知帧类型: {frame_type}",
                        }
                    })
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid JSON"
                })
    except WebSocketDisconnect:
        logger.info("WebSocket 客户端断开")
    except Exception as e:
        logger.error(f"WebSocket 错误: {e}")
