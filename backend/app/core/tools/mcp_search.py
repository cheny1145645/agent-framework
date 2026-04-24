from __future__ import annotations

"""
MCP 搜索工具：五层降级方案（全部免费，无需 Key）
├─ 主体1：DuckDuckGo（零配置，最稳定）
├─ 主体2：OpenWebSearch（腾讯云，多引擎聚合）
├─ 兜底1：search-engine-tool（Google/Bing/DuckDuckGo/Yahoo）
├─ 兜底2：Bing 爬虫（零配置保底）
└─ 终局：Exa Search（需 Key，免费额度 1000次/月）

DuckDuckGo：https://lite.duckduckgo.com/lite/
OpenWebSearch：https://cloud.tencent.com/developer/mcp/server/11739
search-engine-tool：https://github.com/bravekingzhang/search-engine-tool
Exa Search：https://exa.ai/（免费1000次/月）
"""

import os
import httpx
from bs4 import BeautifulSoup
from typing import Optional
from urllib.parse import quote
from app.core.tools import BaseTool, ToolResult


# ========================
# 运行时配置
# ========================

_runtime_exa_key: Optional[str] = None


def set_exa_key(key: Optional[str]) -> None:
    global _runtime_exa_key
    _runtime_exa_key = key.strip() if key else None


def get_exa_key() -> Optional[str]:
    return _runtime_exa_key or os.environ.get("EXA_API_KEY") or None


# ========================
# 第一层：DuckDuckGo（零配置）
# ========================


async def duckduckgo_search(query: str, count: int = 5) -> ToolResult:
    try:
        params = {
            "q": query,
            "format": "json",
            "no_redirect": 1,
            "no_html": 1,
            "skip_disambig": 1,
        }
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get("https://lite.duckduckgo.com/lite/", params=params)
            resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        results = soup.find_all("a", class_="result__a")

        if not results:
            return ToolResult(success=False, output="", error="DuckDuckGo 未找到相关结果")

        lines = [f"搜索结果（DuckDuckGo）: {query}\n"]
        for i, a in enumerate(results[:count], 1):
            title = a.get_text(strip=True) or "（无标题）"
            href = a.get("href", "")
            li = a.find_parent("li")
            desc = li.find("a", class_="result__snippet") if li else None
            snippet = desc.get_text(strip=True) if desc else ""
            lines.append(f"{i}. {title}\n   链接: {href}\n   摘要: {snippet}\n")

        return ToolResult(success=True, output="\n".join(lines))

    except Exception as e:
        return ToolResult(success=False, output="", error=f"DuckDuckGo 失败: {e}")


# ========================
# 第二层：OpenWebSearch MCP（腾讯云）
# ========================


async def openwebsearch_mcp(query: str, count: int = 5) -> ToolResult:
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://mcp.searchplugin.top/search",
                json={"query": query, "count": count, "engines": ["bing", "duckduckgo", "baidu"]},
            )
            resp.raise_for_status()
            try:
                data = resp.json()
            except Exception:
                return ToolResult(success=False, output="", error="OpenWebSearch 返回非 JSON 响应")

        results = data.get("results", [])
        if not results:
            return ToolResult(success=False, output="", error="OpenWebSearch 未找到相关结果")

        lines = [f"搜索结果（OpenWebSearch 多引擎）: {query}\n"]
        for i, item in enumerate(results[:count], 1):
            lines.append(
                f"{i}. {item.get('title', '（无标题）')} [{item.get('engine', '')}]\n"
                f"   链接: {item.get('url', '')}\n"
                f"   摘要: {item.get('snippet', '')}\n"
            )
        return ToolResult(success=True, output="\n".join(lines))

    except Exception as e:
        return ToolResult(success=False, output="", error=f"OpenWebSearch 失败: {e}")


# ========================
# 第三层：search-engine-tool（多引擎）
# ========================


async def search_engine_tool(query: str, count: int = 5) -> ToolResult:
    """
    search-engine-tool：SearX 开源聚合搜索（Google/Bing/DuckDuckGo 多引擎）
    GitHub: https://github.com/bravekingzhang/search-engine-tool
    """
    searx_instances = [
        "https://searx.be/search",
        "https://search.bus-hit.me/search",
    ]
    for instance in searx_instances:
        try:
            params = {
                "q": query,
                "format": "json",
                "engines": "google,bing,duckduckgo",
                "limit": count,
            }
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(instance, params=params)
                if resp.status_code != 200:
                    continue
                try:
                    data = resp.json()
                except Exception:
                    continue
                results = data.get("results", []) if isinstance(data, dict) else data
                if not results:
                    continue
                lines = [f"搜索结果（SearX 聚合）: {query}\n"]
                for i, r in enumerate(results[:count], 1):
                    if isinstance(r, dict):
                        lines.append(
                            f"{i}. {r.get('title', '（无标题）')}\n"
                            f"   链接: {r.get('url', '')}\n"
                            f"   摘要: {r.get('content', '')}\n"
                        )
                    else:
                        lines.append(f"{i}. {r}\n")
                return ToolResult(success=True, output="\n".join(lines))
        except Exception:
            continue

    return ToolResult(success=False, output="", error="SearX 全部不可用")


# ========================
# 第四层：Bing 爬虫（零配置）
# ========================


async def bing_crawl(query: str, count: int = 5) -> ToolResult:
    try:
        encoded = quote(query, safe="")
        url = f"https://cn.bing.com/search?q={encoded}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)

        soup = BeautifulSoup(resp.text, "html.parser")
        results = soup.find_all("li", class_="b_algo")[:count]
        if not results:
            results = soup.select("div[class*=result]")[:count]
        if not results:
            return ToolResult(success=False, output="", error="Bing 爬虫未找到相关结果")

        lines = [f"搜索结果（Bing 爬虫）: {query}\n"]
        for i, li in enumerate(results, 1):
            h2 = li.find("h2")
            title = h2.get_text(strip=True) if h2 else "（无标题）"
            a = li.find("a", href=True)
            href = a.get("href", "") if a else ""
            lines.append(f"{i}. {title}\n   链接: {href}\n")

        return ToolResult(success=True, output="\n".join(lines))

    except httpx.TimeoutException:
        return ToolResult(success=False, output="", error="Bing 爬虫超时")
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Bing 爬虫失败: {e}")


# ========================
# 第五层：Exa Search（需 Key，免费1000次/月）
# ========================


async def exa_search(query: str, count: int = 5) -> ToolResult:
    """Exa Search：专为 LLM 设计的搜索引擎，免费1000次/月"""
    key = get_exa_key()
    if not key:
        return ToolResult(success=False, output="", error="未配置 EXA_API_KEY")

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.exa.ai/search",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "query": query,
                    "numResults": count,
                    "type": "auto",
                    "contents": {"text": True},
                },
            )
            resp.raise_for_status()
            try:
                data = resp.json()
            except Exception:
                return ToolResult(success=False, output="", error="Exa 返回非 JSON 响应")

        results = data.get("results", [])
        if not results:
            return ToolResult(success=False, output="", error="Exa 未找到相关结果")

        lines = [f"搜索结果（Exa AI）: {query}\n"]
        for i, item in enumerate(results[:count], 1):
            lines.append(
                f"{i}. {item.get('title', '（无标题）')}\n"
                f"   链接: {item.get('url', '')}\n"
                f"   摘要: {item.get('snippet', '')}\n"
            )
        return ToolResult(success=True, output="\n".join(lines))

    except httpx.HTTPStatusError as e:
        return ToolResult(success=False, output="", error=f"Exa HTTP错误: {e.response.status_code}")
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Exa Search 失败: {e}")


# ========================
# 统一搜索工具
# ========================


class MCPSearchTool(BaseTool):
    """
    五层降级网页搜索工具（全部免费）

    优先级：
    1. DuckDuckGo（零配置，最稳定）⭐
    2. OpenWebSearch（腾讯云，多引擎聚合）
    3. search-engine-tool（Google/Bing/DuckDuckGo/Yahoo）
    4. Bing 爬虫（零配置保底）
    5. Exa Search（需 Key，免费1000次/月）

    环境变量：
    - EXA_API_KEY：Exa Search Key（可选）
    - SEARCH_FORCE：强制首选引擎
    """

    name = "web_search"
    description = (
        "使用搜索引擎查询网页信息。五层降级："
        "DuckDuckGo > OpenWebSearch > search-engine-tool > Bing > Exa。全部免费。"
    )
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "搜索关键词"},
            "count": {"type": "integer", "description": "返回结果数量，默认 5", "default": 5},
            "force_engine": {
                "type": "string",
                "description": "强制使用某引擎（duckduckgo/openwebsearch/searchengine/bing/exa），默认自动降级",
                "default": "auto",
            },
        },
        "required": ["query"],
    }

    async def execute(self, query: str, count: int = 5, force_engine: str = "auto") -> ToolResult:
        engine_map = {
            "duckduckgo": duckduckgo_search,
            "openwebsearch": openwebsearch_mcp,
            "searchengine": search_engine_tool,
            "bing": bing_crawl,
            "exa": exa_search,
        }

        if force_engine != "auto" and force_engine in engine_map:
            return await engine_map[force_engine](query, count)

        # 自动降级顺序
        engines = [
            ("DuckDuckGo", duckduckgo_search),
            ("OpenWebSearch", openwebsearch_mcp),
            ("search-engine-tool", search_engine_tool),
            ("Bing 爬虫", bing_crawl),
            ("Exa Search", exa_search),
        ]

        for name, fn in engines:
            result = await fn(query, count)
            if result.success:
                return result

        # 全部失败
        return ToolResult(
            success=False,
            output="",
            error="所有搜索引擎均不可用，请检查网络连接",
        )
