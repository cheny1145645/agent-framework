from __future__ import annotations

"""
APi (火山引擎 Ark) LLM 客户端
支持流式 / 非流式，支持 web_search 工具
API 参考: https://www.volcengine.com/docs/82379/1399008
"""

import json
import time
import httpx
from typing import Optional, AsyncIterator
from loguru import logger


class ArkLLMClient:
    """字节豆包 APi (火山引擎 Ark) 客户端"""

    def __init__(self, base_url: str, model: str, api_key: str, timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def _build_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def chat(
        self,
        messages: list[dict],
        stream: bool = False,
        tools: Optional[list[dict]] = None,
    ) -> str:
        """
        非流式调用，返回完整文本
        """
        url = f"{self.base_url}/responses"
        payload = {
            "model": self.model,
            "stream": False,
            "input": self._format_messages(messages),
        }
        if tools:
            payload["tools"] = tools

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=self._build_headers(), json=payload)
                response.raise_for_status()
                data = response.json()
                return self._extract_text(data)
        except httpx.ConnectError:
            return "[错误] 无法连接到 APi 服务，请检查网络或 API 地址"
        except httpx.HTTPStatusError as e:
            logger.error(f"APi HTTP 错误: {e.response.status_code} - {e.response.text[:200]}")
            return f"[错误] APi 请求失败 ({e.response.status_code}): {e.response.text[:200]}"
        except Exception as e:
            logger.error(f"APi 调用失败: {e}")
            return f"[错误] APi 调用失败: {e}"

    async def stream(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
    ) -> AsyncIterator[dict]:
        """
        流式调用，yield 分块事件
        yield: {"type": "content"|"done"|"error", "data": ...}
        """
        url = f"{self.base_url}/responses"
        payload = {
            "model": self.model,
            "stream": True,
            "input": self._format_messages(messages),
        }
        if tools:
            payload["tools"] = tools

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
            ) as client:
                async with client.stream("POST", url, headers=self._build_headers(), json=payload) as resp:
                    resp.raise_for_status()
                    current_event = ""
                    async for line in resp.aiter_lines():
                        if line.startswith("event: "):
                            current_event = line[7:].strip()
                        elif line.startswith("data: "):
                            raw = line[6:].strip()
                            if raw == "[DONE]":
                                continue
                            try:
                                edata = json.loads(raw)
                            except json.JSONDecodeError:
                                current_event = ""
                                continue

                            # APi SSE 事件路由
                            if current_event == "error":
                                yield {"type": "error", "data": edata.get("message", str(edata))}
                                return

                            if current_event == "response.done":
                                yield {"type": "done", "data": edata}
                                return

                            if current_event == "response.output_text.delta":
                                delta = edata.get("delta", "")
                                if delta:
                                    yield {"type": "content", "data": delta}

                            if current_event == "response.output_item.added":
                                item = edata.get("item", {})
                                if item.get("type") == "function":
                                    yield {
                                        "type": "tool_call",
                                        "data": {
                                            "name": item.get("name", ""),
                                            "arguments": item.get("arguments", ""),
                                        },
                                    }

                            current_event = ""

        except httpx.ConnectError:
            yield {"type": "error", "data": "无法连接到 APi 服务，请检查网络或 API 地址"}
        except httpx.HTTPStatusError as e:
            err_text = e.response.text[:200]
            logger.error(f"APi HTTP 错误: {e.response.status_code} - {err_text}")
            yield {"type": "error", "data": f"APi 请求失败 ({e.response.status_code}): {err_text}"}
        except Exception as e:
            logger.error(f"APi 流式调用失败: {e}")
            yield {"type": "error", "data": f"APi 流式调用失败: {e}"}

    def _format_messages(self, messages: list[dict]) -> list[dict]:
        """
        将 [{role, content}, ...] 格式转换为 APi input 格式
        APi 要求: content 是 [{type: "input_text", text: "..."}]
        """
        result = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if isinstance(content, str):
                result.append({
                    "role": role,
                    "content": [{"type": "input_text", "text": content}],
                })
            else:
                # 已经是 [{type, text}] 格式，原样保留
                result.append({"role": role, "content": content})
        return result

    def _extract_text(self, data: dict) -> str:
        """从 APi 响应中提取文本"""
        try:
            outputs = data.get("output", [])
            for item in outputs:
                if item.get("type") == "message":
                    content_blocks = item.get("content", [])
                    texts = []
                    for block in content_blocks:
                        if block.get("type") == "output_text":
                            texts.append(block.get("text", ""))
                    return "\n".join(texts)
        except Exception as e:
            logger.error(f"解析 APi 响应失败: {e}")
        return str(data)
