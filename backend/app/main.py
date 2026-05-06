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

# ==================== Windows 事件循环修复 ====================
# uvloop 在 Windows 上不支持 subprocess，强制使用 Windows 原生事件循环
import asyncio
import platform
if platform.system() == "Windows":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        logger.info("[启动] WindowsProactorEventLoopPolicy 已激活（subprocess 支持）")
    except Exception as e:
        logger.warning(f"[启动] 事件循环策略设置失败: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动
    logger.info("=" * 50)
    logger.info("🚀 OmniAgent 启动中...")
    logger.info("=" * 50)
    
    # 创建日志目录
    logs_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
    os.makedirs(logs_dir, exist_ok=True)
    logger.info(f"📁 日志目录: {logs_dir}")
    
    await init_db()
    logger.info(f"✅ 数据库初始化完成: {settings.DATA_DIR}")
    logger.info(f"🤖 LLM 配置: {settings.LLM_BASE_URL} / {settings.LLM_MODEL}")
    # 注册 HitL Hook
    from app.core.hitl import register_hitl
    register_hitl()
    # 加载已保存的 MCP Servers
    await load_saved_servers()
    # 启动任务调度器
    start_scheduler()
    # 自动加载 skills 目录
    try:
        from app.api.skills import load_skills_directory
        result = await load_skills_directory()
        logger.info(f"Skills 目录加载完成: 新增 {result.get('loaded', 0)} 个，跳过 {result.get('skipped', 0)} 个已存在")
    except Exception as e:
        logger.warning(f"Skills 目录加载失败: {e}")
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

# CORS — allow_origins=["*"] + allow_credentials=True 是非法组合，浏览器会报错
# 明确列出允许的 origins；生产环境建议从环境变量读取
ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:3000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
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

# 静态文件 — Vue 前端 dist 目录（直接用浏览器打开，无需 npm）
# __file__ = E:\agent-framework\backend\app\main.py
# parent = E:\agent-framework\backend
# grandparent = E:\agent-framework
# dist 目录 = E:\agent-framework\frontend\dist
import mimetypes

frontend_dist_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "frontend", "dist"
)

if os.path.exists(frontend_dist_path):
    # 挂载静态文件目录
    from fastapi.staticfiles import StaticFiles
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist_path, "assets")), name="assets")
    
    @app.get("/")
    async def serve_frontend():
        return FileResponse(os.path.join(frontend_dist_path, "index.html"), media_type="text/html")

    @app.get("/ui")
    async def serve_ui():
        return FileResponse(os.path.join(frontend_dist_path, "index.html"), media_type="text/html")
else:
    # dist 不存在时降级到 ui-preview.html
    logger.warning(f"前端 dist 目录不存在: {frontend_dist_path}")
    frontend_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "ui-preview.html"
    )
    if os.path.exists(frontend_path):
        @app.get("/")
        async def serve_frontend():
            return FileResponse(frontend_path, media_type="text/html")

        @app.get("/ui")
        async def serve_ui():
            return FileResponse(frontend_path, media_type="text/html")

# 导入 HTTPException（上面用到了）
from fastapi import HTTPException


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


# 别名：/api/health 与所有其他 API 保持一致
@app.get("/api/health")
async def health_api():
    return {"status": "healthy"}


# ===================== WebSocket Gateway =====================


async def _ws_gateway_handler(websocket: WebSocket):
    """WebSocket Gateway 核心处理逻辑（供 /gateway 和 /ws 共用）"""
    await websocket.accept()
    logger.info("WebSocket 客户端连接")

    try:
        while True:
            data = await websocket.receive_text()
            try:
                frame = json.loads(data)
                frame_type = frame.get("type", "")

                if frame_type == "connect":
                    await websocket.send_json({
                        "type": "hello-ok",
                        "protocol": 1,
                        "server": {"version": "0.1.0", "uptimeMs": 0},
                        "features": {
                            "methods": ["ping", "chat.send", "chat.history", "chat.abort", "tools.list", "tools.invoke"],
                            "events": ["message", "typing", "session.updated"],
                        },
                        "snapshot": {"sessionsCount": 0, "uptimeMs": 0}
                    })
                    logger.info("Gateway handshake 完成")

                elif frame_type == "ping":
                    await websocket.send_json({"type": "pong"})

                elif frame_type == "req":
                    method = frame.get("method", "")
                    req_id = frame.get("id")
                    params = frame.get("params", {})

                    if method == "ping":
                        await websocket.send_json({"type": "res", "id": req_id, "ok": True, "result": {}})

                    elif method == "chat.send":
                        from app.api.chat import chat
                        from app.core.memory.mid import MidTermMemory
                        try:
                            mid = MidTermMemory()
                            session_key = params.get("sessionKey")
                            # P0-2: 前端传sessionKey(UUID)，需转为int conv_id
                            conv_id = None
                            if session_key:
                                conv = await mid.get_conversation_by_session_key(session_key)
                                if conv:
                                    conv_id = conv.id
                            result = await chat(
                                ChatRequest(
                                    message=params.get("message", ""),
                                    conversation_id=conv_id,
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
                            session_key = params.get("sessionKey")  # 前端传sessionKey(UUID字符串)
                            if session_key:
                                conv = await mid.get_conversation_by_session_key(session_key)
                                msgs = await mid.get_conversation_messages(conv.id) if conv else []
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

                    elif method == "chat.abort":
                        from app.api.chat import set_abort_flag_by_conv_id
                        from app.core.memory.mid import MidTermMemory
                        session_key = str(params.get("sessionKey", ""))
                        mid = MidTermMemory()
                        conv = await mid.get_conversation_by_session_key(session_key)
                        if conv and set_abort_flag_by_conv_id(conv.id):
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": True,
                                "result": {"status": "aborting"}
                            })
                        else:
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": False,
                                "error": {"code": "ABORT_FAILED", "message": "会话不存在或已结束"}
                            })

                    elif method == "tools.list":
                        try:
                            from app.core.tools.registry import tool_registry
                            tools_list = tool_registry.list_tools()
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": True,
                                "result": {"tools": tools_list}
                            })
                        except Exception as e:
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": False,
                                "error": {"code": "TOOLS_LIST_ERROR", "message": str(e)}
                            })

                    elif method == "tools.invoke":
                        try:
                            from app.core.tools.registry import tool_registry
                            name = params.get("name", "")
                            args = params.get("arguments", {})
                            tool = tool_registry.get(name)
                            if not tool:
                                await websocket.send_json({
                                    "type": "res", "id": req_id, "ok": False,
                                    "error": {"code": "TOOL_NOT_FOUND", "message": f"工具不存在: {name}"}
                                })
                            else:
                                result = await tool.run(**args)
                                await websocket.send_json({
                                    "type": "res", "id": req_id, "ok": True,
                                    "result": {"output": result.output, "success": result.success}
                                })
                        except Exception as e:
                            await websocket.send_json({
                                "type": "res", "id": req_id, "ok": False,
                                "error": {"code": "TOOL_INVOKE_ERROR", "message": str(e)}
                            })

                    else:
                        await websocket.send_json({
                            "type": "res", "id": req_id, "ok": False,
                            "error": {"code": "METHOD_NOT_FOUND",
                                      "message": f"方法 '{method}' 暂未实现，请使用 HTTP API"}
                        })

                else:
                    await websocket.send_json({
                        "type": "res", "id": frame.get("id", ""), "ok": False,
                        "error": {"code": "UNKNOWN_FRAME", "message": f"未知帧类型: {frame_type}"}
                    })
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
    except WebSocketDisconnect:
        logger.info("WebSocket 客户端断开")
    except Exception as e:
        logger.error(f"WebSocket 错误: {e}")


@app.websocket("/ws")
async def websocket_ws(websocket: WebSocket):
    await _ws_gateway_handler(websocket)


@app.websocket("/gateway")
async def websocket_gateway(websocket: WebSocket):
    """/gateway 与 /ws 共用同一处理逻辑（兼容前端默认配置）"""
    await _ws_gateway_handler(websocket)
