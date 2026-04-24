"""
/api/config  —— LLM 配置读写 + 连接测试 + Gateway 配置
"""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel
import httpx

from app.config import settings

router = APIRouter(tags=["config"])


# ── Schemas ────────────────────────────────────────────────────────────────

class LLMConfigPayload(BaseModel):
    provider: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    timeout: Optional[int] = None


class GatewayConfigPayload(BaseModel):
    gateway_url: Optional[str] = None
    api_base: Optional[str] = None
    gateway_token: Optional[str] = None


# ── 运行时覆盖缓存（重启后恢复 .env 默认值）────────────────────────────────
_runtime: dict = {}


def _get_current() -> dict:
    return {
        "provider":      _runtime.get("provider",      settings.LLM_PROVIDER),
        "base_url":      _runtime.get("base_url",      settings.LLM_BASE_URL),
        "model":         _runtime.get("model",         settings.LLM_MODEL),
        "api_key":       "***" if _runtime.get("api_key", settings.LLM_API_KEY) else "",
        "timeout":       _runtime.get("timeout",       settings.LLM_TIMEOUT),
        "gateway_url":   _runtime.get("gateway_url",   "ws://localhost:8000/gateway"),
        "api_base":      _runtime.get("api_base",      "http://localhost:8000"),
        "gateway_token": _runtime.get("gateway_token", ""),
    }


# ── Routes ─────────────────────────────────────────────────────────────────

@router.get("/config")
async def get_config():
    """返回当前 LLM + Gateway 配置（api_key 脱敏）"""
    return _get_current()


@router.post("/config")
async def update_config(payload: LLMConfigPayload):
    """更新 LLM 配置（运行时生效，重启恢复）"""
    if payload.provider is not None:
        _runtime["provider"] = payload.provider
        settings.LLM_PROVIDER = payload.provider
    if payload.base_url is not None:
        _runtime["base_url"] = payload.base_url
        settings.LLM_BASE_URL = payload.base_url
    if payload.model is not None:
        _runtime["model"] = payload.model
        settings.LLM_MODEL = payload.model
    if payload.api_key is not None and "***" not in payload.api_key:
        _runtime["api_key"] = payload.api_key
        settings.LLM_API_KEY = payload.api_key
    if payload.timeout is not None:
        _runtime["timeout"] = payload.timeout
        settings.LLM_TIMEOUT = payload.timeout
    return {"status": "ok"}


@router.post("/config/gateway")
async def update_gateway(payload: GatewayConfigPayload):
    """更新 Gateway 配置"""
    if payload.gateway_url is not None:
        _runtime["gateway_url"] = payload.gateway_url
    if payload.api_base is not None:
        _runtime["api_base"] = payload.api_base
    if payload.gateway_token is not None:
        _runtime["gateway_token"] = payload.gateway_token
    return {"status": "ok"}


@router.get("/config/test")
async def test_connection():
    """测试当前 LLM 配置是否可连通"""
    provider = _runtime.get("provider", settings.LLM_PROVIDER)
    base_url = _runtime.get("base_url", settings.LLM_BASE_URL)
    api_key  = _runtime.get("api_key",  settings.LLM_API_KEY)
    timeout  = _runtime.get("timeout",  settings.LLM_TIMEOUT)

    try:
        if provider == "ollama":
            # Ollama: GET /api/tags
            url = base_url.rstrip("/") + "/api/tags"
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url)
            if resp.status_code == 200:
                return {"ok": True, "message": f"Ollama 连接成功，URL: {url}"}
            return {"ok": False, "message": f"Ollama 返回 {resp.status_code}"}
        else:
            # OpenAI-compatible: GET /models
            url = base_url.rstrip("/") + "/models"
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url, headers=headers)
            if resp.status_code in (200, 401):
                # 401 也说明服务可达（key 问题）
                return {"ok": resp.status_code == 200, "message": f"HTTP {resp.status_code}"}
            return {"ok": False, "message": f"返回 {resp.status_code}"}
    except Exception as e:
        return {"ok": False, "message": str(e)}


@router.get("/config/models")
async def list_models():
    """列出当前 provider 可用模型"""
    provider = _runtime.get("provider", settings.LLM_PROVIDER)
    base_url = _runtime.get("base_url", settings.LLM_BASE_URL)
    api_key  = _runtime.get("api_key",  settings.LLM_API_KEY)

    try:
        if provider == "ollama":
            url = base_url.rstrip("/") + "/api/tags"
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url)
            data = resp.json()
            models = [{"id": m["name"], "name": m["name"]} for m in data.get("models", [])]
            return {"provider": "ollama", "models": models}
        else:
            url = base_url.rstrip("/") + "/models"
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url, headers=headers)
            data = resp.json()
            models = [{"id": m.get("id", ""), "name": m.get("id", "")} for m in data.get("data", [])]
            return {"provider": provider, "models": models}
    except Exception as e:
        return {"provider": provider, "models": [], "error": str(e)}
