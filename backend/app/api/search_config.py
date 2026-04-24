from __future__ import annotations

"""
搜索配置 API（五层降级，全部免费）

GET  /search-config/status  — 查询当前搜索配置
POST /search-config/exa-key — 设置 Exa API Key（可选）
POST /search-config/test    — 测试搜索功能
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List
from app.core.tools.mcp_search import (
    set_exa_key, get_exa_key,
    duckduckgo_search, openwebsearch_mcp,
    search_engine_tool, bing_crawl, exa_search
)

router = APIRouter(prefix="/search-config", tags=["搜索配置"])


class SearchStatus(BaseModel):
    layers: List[dict]
    note: str


class ExaKeyRequest(BaseModel):
    key: str


class ExaKeyResponse(BaseModel):
    configured: bool
    message: str


@router.get("/status", response_model=SearchStatus)
async def get_search_status():
    """查询当前搜索配置（五层降级，全部免费）"""
    return SearchStatus(
        layers=[
            {"layer": 1, "engine": "DuckDuckGo", "key": "无需", "priority": "主体"},
            {"layer": 2, "engine": "OpenWebSearch MCP", "key": "无需", "priority": "主体"},
            {"layer": 3, "engine": "search-engine-tool", "key": "无需", "priority": "兜底1"},
            {"layer": 4, "engine": "Bing 爬虫", "key": "无需", "priority": "兜底2"},
            {"layer": 5, "engine": "Exa Search", "key": "可选（免费1000次/月）", "priority": "增强"},
        ],
        note="自动降级：按1→2→3→4→5顺序尝试，任一成功即返回。Exa Key 可选，配了搜索质量更高。",
    )


@router.post("/exa-key", response_model=ExaKeyResponse)
async def configure_exa_key(req: ExaKeyRequest):
    """设置 Exa API Key（运行时生效，无需重启服务）"""
    if req.key:
        key = req.key.strip()
        set_exa_key(key)
        return ExaKeyResponse(
            configured=True,
            message=f"Exa Key 已配置（{key[:8]}...），搜索时自动启用 Exa Search",
        )
    else:
        set_exa_key(None)
        return ExaKeyResponse(
            configured=False,
            message="Exa Key 已清除，将跳过 Exa 层",
        )


@router.get("/exa-key")
async def get_exa_key_status():
    """查询 Exa Key 是否已配置"""
    key = get_exa_key()
    return {
        "configured": bool(key),
        "key_hint": (key[:8] + "...") if key else None,
    }


@router.post("/test")
async def test_search():
    """测试搜索功能，按五层顺序尝试"""
    test_query = "人工智能最新进展"
    engines_tested = []
    succeeded = None


    for name, fn in [
        ("DuckDuckGo", duckduckgo_search),
        ("OpenWebSearch", openwebsearch_mcp),
        ("search-engine-tool", search_engine_tool),
        ("Bing 爬虫", bing_crawl),
        ("Exa Search", exa_search),
    ]:
        try:
            result = await fn(test_query, count=1)
            engines_tested.append({"engine": name, "success": result.success, "error": result.error or ""})
            if result.success and succeeded is None:
                succeeded = name
        except Exception as e:
            engines_tested.append({"engine": name, "success": False, "error": str(e)})

    return {
        "query": test_query,
        "primary_engine": succeeded,
        "engines": engines_tested,
        "message": f"首选引擎 {succeeded} 可用" if succeeded else "所有引擎均失败，请检查网络",
    }
