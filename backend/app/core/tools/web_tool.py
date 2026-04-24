from __future__ import annotations

"""
网页搜索和抓取工具
使用必应搜索（cn.bing.com，国内可访问）
"""

import httpx
from urllib.parse import quote
from bs4 import BeautifulSoup
from app.core.tools import BaseTool, ToolResult


class WebSearchTool(BaseTool):
    name = "web_search"
    description = "使用必应搜索网页，返回标题+链接。无需 API Key。"
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "搜索关键词"},
            "count": {
                "type": "integer",
                "description": "返回结果数量，默认 5",
                "default": 5,
            },
        },
        "required": ["query"],
    }

    async def execute(self, query: str, count: int = 5) -> ToolResult:
        try:
            url = f"https://cn.bing.com/search?q={quote(query, safe='')}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept-Language": "zh-CN,zh;q=0.9",
            }

            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                response = await client.get(url, headers=headers)

            soup = BeautifulSoup(response.text, "html.parser")
            # 必应搜索结果结构
            results = soup.find_all("li", class_="b_algo")[:count]

            if not results:
                # 备用：尝试找其他结构
                results = soup.select("div[class*=result]")[:count]

            if not results:
                return ToolResult(success=True, output="未找到相关结果。")

            output_lines = [f"搜索结果（必应）: {query}\n"]
            for i, li in enumerate(results, 1):
                a = li.find("h2")
                if a:
                    title = a.get_text(strip=True)
                else:
                    title = "（无标题）"
                link_a = li.find("a", href=True)
                href = link_a.get("href", "") if link_a else ""
                output_lines.append(f"{i}. {title}\n   链接: {href}\n")

            return ToolResult(success=True, output="\n".join(output_lines))

        except httpx.TimeoutException:
            return ToolResult(success=False, output="", error="搜索超时，请重试")
        except httpx.HTTPStatusError as e:
            return ToolResult(success=False, output="", error=f"HTTP错误: {e.response.status_code}")
        except Exception as e:
            return ToolResult(success=False, output="", error=f"搜索失败: {e}")


class WebFetchTool(BaseTool):
    name = "web_fetch"
    description = "抓取指定网页的正文内容，提取标题和段落文本。"
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "网页 URL"},
            "max_length": {
                "type": "integer",
                "description": "最大字符数，默认 3000",
                "default": 3000,
            },
        },
        "required": ["url"],
    }

    async def execute(self, url: str, max_length: int = 3000) -> ToolResult:
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                response = await client.get(url, headers=headers)
                response.raise_for_status()

            content_type = response.headers.get("content-type", "")
            if "text/html" not in content_type:
                return ToolResult(
                    success=True, output=f"[非HTML内容 {content_type}]\n{response.text[:max_length]}"
                )

            soup = BeautifulSoup(response.text, "html.parser")

            # 移除 script / style / nav / footer
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()

            title = soup.title.string if soup.title else ""
            paragraphs = soup.find_all("p")
            content = "\n".join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))

            if len(content) > max_length:
                content = content[:max_length] + f"\n... [内容已截断，原始长度 {len(content)} 字符]"

            output = f"[网页: {url}]\n[标题: {title}]\n\n{content}"
            return ToolResult(success=True, output=output)

        except httpx.TimeoutException:
            return ToolResult(success=False, output="", error="抓取超时")
        except Exception as e:
            return ToolResult(success=False, output="", error=f"抓取失败: {e}")
