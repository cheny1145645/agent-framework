from __future__ import annotations

"""
LLM 配置 API
GET  /config          — 获取当前配置（不暴露 Key 明文）
POST /config           — 更新配置
GET  /config/test      — 测试连接
GET  /models           — 获取可用模型列表
"""
import json
import httpx
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger

from app.config import settings

router = APIRouter(prefix="/config", tags=["config"])

# .env 路径
_ENV_PATH = Path(__file__).parent.parent.parent / ".env"


def _mask_key(key: str) -> str:
    """脱敏 API Key"""
    if not key or len(key) < 8:
        return "***"
    return key[:6] + "***" + key[-4:]


def _read_env() -> dict[str, str]:
    if not _ENV_PATH.exists():
        return {}
    result = {}
    for line in _ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            result[k.strip()] = v.strip()
    return result


def _write_env(patch: dict[str, str]) -> None:
    """仅更新指定 key，保留其他配置"""
    env = _read_env()
    env.update(patch)
    lines = []
    for k, v in env.items():
        lines.append(f"{k}={v}")
    _ENV_PATH.write_text("\n".join(lines), encoding="utf-8")


class ConfigUpdate(BaseModel):
    provider: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    timeout: Optional[int] = None


class GatewayConfigUpdate(BaseModel):
    gateway_url: Optional[str] = None
    api_base: Optional[str] = None
    gateway_token: Optional[str] = None


# ===================== 端点 =====================

@router.get("")
async def get_config():
    """获取当前 LLM 配置（脱敏）"""
    env = _read_env()
    return {
        # Gateway 配置
        "gateway_url": env.get("GATEWAY_URL", "ws://localhost:8000/gateway"),
        "api_base": env.get("API_BASE", "http://localhost:8000"),
        "gateway_token": env.get("GATEWAY_TOKEN", ""),
        # LLM 配置
        "provider": settings.LLM_PROVIDER,
        "base_url": settings.LLM_BASE_URL,
        "model": settings.LLM_MODEL,
        "api_key": _mask_key(settings.LLM_API_KEY),
        "timeout": settings.LLM_TIMEOUT,
    }


@router.post("")
async def update_config(body: ConfigUpdate):
    """更新 LLM 配置，写入 .env 并重载"""
    patch = {}
    if body.provider is not None:
        patch["LLM_PROVIDER"] = body.provider
    if body.base_url is not None:
        patch["LLM_BASE_URL"] = body.base_url
    if body.model is not None:
        patch["LLM_MODEL"] = body.model
    if body.api_key is not None and body.api_key != "***":
        patch["LLM_API_KEY"] = body.api_key
    if body.timeout is not None:
        patch["LLM_TIMEOUT"] = str(body.timeout)

    if patch:
        _write_env(patch)

    # 动态重载 settings（通过重新读取）
    # 注：生产环境建议用 reload=True 或环境变量注入
    from app.config import Settings
    new_settings = Settings()

    # 更新 AgentCore 的运行时配置
    from app.core.agent import agent
    agent.provider = new_settings.LLM_PROVIDER
    agent.llm_base_url = new_settings.LLM_BASE_URL
    agent.llm_model = new_settings.LLM_MODEL
    agent.llm_timeout = new_settings.LLM_TIMEOUT

    # 重置 LLM 客户端，下次调用时用新配置重建
    from app.core.llm_client import reset_llm_client
    reset_llm_client()

    return {"status": "ok", "config": await get_config()}


@router.get("/test")
async def test_connection():
    """测试 LLM 连接（OpenAI 兼容协议）"""
    from app.core.llm_client import get_llm_client

    try:
        client = get_llm_client(
            base_url=settings.LLM_BASE_URL,
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
            timeout=15,
        )
        messages = [{"role": "user", "content": "hi"}]
        result = await client.chat(messages)
        return {"ok": True, "message": "连接成功", "sample": result[:100]}
    except Exception as e:
        return {"ok": False, "message": str(e)}


@router.get("/models")
async def list_models():
    """获取可用模型列表（OpenAI 兼容协议）"""
    # OpenAI 兼容 API 通常通过模型列表接口获取
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            base = settings.LLM_BASE_URL.rstrip("/")
            resp = await client.get(
                f"{base}/models",
                headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
            )
            if resp.status_code == 200:
                data = resp.json()
                models = data.get("data", []) if isinstance(data, dict) else []
                return {
                    "provider": "openai_compatible",
                    "models": [{"id": m.get("id", ""), "name": m.get("id", "")} for m in models],
                }
    except Exception:
        pass
    # 降级：返回当前配置模型
    return {
        "provider": "openai_compatible",
        "models": [{"id": settings.LLM_MODEL, "name": settings.LLM_MODEL}],
    }


# ===================== Gateway 配置端点 =====================

@router.get("/gateway")
async def get_gateway_config():
    """获取 Gateway 配置"""
    env = _read_env()
    return {
        "gateway_url": env.get("GATEWAY_URL", "ws://localhost:8000/gateway"),
        "api_base": env.get("API_BASE", "http://localhost:8000"),
        "gateway_token": env.get("GATEWAY_TOKEN", ""),
    }


@router.post("/gateway")
async def update_gateway_config(body: GatewayConfigUpdate):
    """更新 Gateway 配置"""
    patch = {}
    if body.gateway_url is not None:
        patch["GATEWAY_URL"] = body.gateway_url
    if body.api_base is not None:
        patch["API_BASE"] = body.api_base
    if body.gateway_token is not None:
        patch["GATEWAY_TOKEN"] = body.gateway_token

    if patch:
        _write_env(patch)
        logger.info(f"Gateway 配置已更新: {list(patch.keys())}")

    return {"status": "ok"}
