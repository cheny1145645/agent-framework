"""
OpenAI 兼容 LLM 客户端
支持任意兼容 OpenAI API 格式的推理服务：
  - 火山方舟 Ark (OpenAI 兼容端点)
  - 硅基流动
  - OpenAI / Azure OpenAI
  - 本地 Ollama (with openai_compat 插件)
  - 其他 OpenAI API 兼容服务

接口：/v1/chat/completions 或 /responses (火山方舟)
"""
from __future__ import annotations

import json
import httpx
from typing import Optional, AsyncIterator
from loguru import logger


class ArkResponsesClient:
    """
    火山方舟 Responses API 客户端
    端点: POST /responses
    格式不同于 OpenAI Chat Completions
    """

    def __init__(self, base_url: str, model: str, api_key: str, timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _endpoint(self) -> str:
        return f"{self.base_url}/responses"

    def _build_input(self, messages: list[dict]) -> list:
        """将 messages 转换为火山方舟 input 格式"""
        input_items = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            # 构建 content 数组
            content_array = []
            if isinstance(content, str):
                content_array.append({"type": "input_text", "text": content})
            elif isinstance(content, list):
                for item in content:
                    if item.get("type") == "text":
                        content_array.append({"type": "input_text", "text": item.get("text", "")})

            # 系统消息转为 user 角色的文本
            if role == "system" and content_array:
                input_items.append({
                    "role": "user",
                    "content": content_array
                })
            elif role in ("user", "assistant"):
                input_items.append({
                    "role": role,
                    "content": content_array if content_array else [{"type": "input_text", "text": ""}]
                })

        return input_items

    async def chat(self, messages: list[dict]) -> str:
        """非流式调用"""
        payload = {
            "model": self.model,
            "input": self._build_input(messages),
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    self._endpoint(),
                    headers=self._headers(),
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()

            # 解析 Responses API 响应
            return self._extract_text(data)

        except httpx.ConnectError:
            return "[错误] 无法连接到 API 服务"
        except httpx.HTTPStatusError as e:
            return f"[错误] API 请求失败 ({e.response.status_code})"
        except Exception as e:
            return f"[错误] API 调用失败: {e}"

    def _extract_text(self, data: dict) -> str:
        """从 Responses API 响应中提取文本"""
        try:
            output = data.get("output", [])
            for item in output:
                if item.get("type") == "message":
                    content = item.get("content", [])
                    for c in content:
                        if c.get("type") == "output_text":
                            return c.get("text", "")
            return str(data)
        except Exception:
            return str(data)

    async def stream(self, messages: list[dict]) -> AsyncIterator[dict]:
        """流式调用"""
        payload = {
            "model": self.model,
            "input": self._build_input(messages),
            "stream": True,
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
            ) as client:
                async with client.stream(
                    "POST",
                    self._endpoint(),
                    headers=self._headers(),
                    json=payload,
                ) as resp:
                    resp.raise_for_status()

                    async for raw in resp.aiter_lines():
                        if not raw.strip():
                            continue

                        if not raw.startswith("data: "):
                            continue

                        raw = raw[6:].strip()
                        if raw == "[DONE]":
                            yield {"type": "done", "data": None}
                            return

                        try:
                            chunk = json.loads(raw)
                            # 解析火山方舟 Responses API 流式响应
                            text = self._parse_stream_chunk(chunk)
                            if text:
                                yield {"type": "content", "data": text}
                        except json.JSONDecodeError:
                            continue

        except Exception as e:
            logger.error(f"流式调用失败: {e}")
            yield {"type": "error", "data": str(e)}

    def _parse_stream_chunk(self, chunk: dict) -> Optional[str]:
        """解析火山方舟流式响应块"""
        try:
            # 事件类型可能是 "done", "content_block", "message", etc.
            item = chunk.get("item", {})
            if item.get("type") == "message":
                content = item.get("content", [])
                for c in content:
                    if c.get("type") == "output_text":
                        return c.get("text", "")

            # 另一种可能的格式
            output = chunk.get("output", [])
            for o in output:
                if o.get("type") == "content_block":
                    content = o.get("content", [])
                    for c in content:
                        if c.get("type") == "output_text":
                            return c.get("text", "")

            # 简化的 text 字段
            if "text" in chunk:
                return chunk.get("text", "")
            if "delta" in chunk:
                return chunk.get("delta", "")

            return None
        except Exception:
            return None


class OpenAIClient:
    """
    OpenAI 兼容 API 客户端
    用法：
        client = OpenAIClient(
            base_url="https://ark.cn-beijing.volces.com/api/v3",
            model="deepseek-v3-2-251201",
            api_key="ark-xxx",
        )
        # 非流式
        text = await client.chat([{"role": "user", "content": "hello"}])
        # 流式
        async for chunk in client.stream([{"role": "user", "content": "hello"}]):
            print(chunk)
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        timeout: int = 120,
    ):
        # 统一规范 base_url，去掉末尾斜杠
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _endpoint(self) -> str:
        """OpenAI 兼容的 chat/completions 端点"""
        return f"{self.base_url}/chat/completions"

    # ==================== 非流式 ====================

    async def chat(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        非流式调用，返回完整文本
        messages: [{"role": "user"|"assistant"|"system", "content": "..."}, ...]
        """
        payload = {
            "model": self.model,
            "messages": messages,          # 直接透传，调用方保证格式
        }
        if tools:
            payload["tools"] = tools
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    self._endpoint(),
                    headers=self._headers(),
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()

            # 提取文本
            return self._extract_text(data)

        except httpx.ConnectError:
            return "[错误] 无法连接到 API 服务，请检查 baseURL 地址是否正确"
        except httpx.HTTPStatusError as e:
            err_text = e.response.text[:300]
            logger.error(f"API HTTP 错误 {e.response.status_code}: {err_text}")
            return f"[错误] API 请求失败 ({e.response.status_code}): {err_text}"
        except Exception as e:
            logger.error(f"API 调用失败: {e}")
            return f"[错误] API 调用失败: {e}"

    def _extract_text(self, data: dict) -> str:
        """从 chat/completions 响应中提取文本"""
        try:
            choices = data.get("choices", [])
            if not choices:
                return str(data)
            # 取最后一条
            choice = choices[-1]
            msg = choice.get("message", {})
            return msg.get("content", "") or str(data)
        except Exception as e:
            logger.error(f"解析响应失败: {e}")
            return str(data)

    # ==================== 流式 ====================

    async def stream(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[dict]:
        """
        流式调用，yield 分块事件
        yield {"type": "content"|"done"|"tool_call"|"error", "data": ...}

        OpenAI SSE 格式解析：
          data: {"choices":[{"delta":{"content":"..."}}]}
          data: {"choices":[{"delta":{"tool_calls":[...]}}]}
          data: [DONE]
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
        }
        if tools:
            payload["tools"] = tools
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
            ) as client:
                async with client.stream(
                    "POST",
                    self._endpoint(),
                    headers=self._headers(),
                    json=payload,
                ) as resp:
                    resp.raise_for_status()

                    async for raw in resp.aiter_lines():
                        if not raw.strip():
                            continue

                        if not raw.startswith("data: "):
                            continue

                        raw = raw[6:].strip()
                        if raw == "[DONE]":
                            yield {"type": "done", "data": None}
                            return

                        try:
                            chunk = json.loads(raw)
                        except json.JSONDecodeError:
                            continue

                        # OpenAI chunk 格式
                        choices = chunk.get("choices", [])
                        if not choices:
                            continue

                        choice = choices[0]

                        # 文本增量
                        delta = choice.get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield {"type": "content", "data": content}

                        # 工具调用
                        tool_calls = delta.get("tool_calls", [])
                        for tc in tool_calls:
                            yield {
                                "type": "tool_call",
                                "data": {
                                    "name": tc.get("function", {}).get("name", ""),
                                    "arguments": tc.get("function", {}).get("arguments", ""),
                                },
                            }

                        # streaming 结束标志
                        finish = choice.get("finish_reason", "")
                        if finish and finish != "tool_calls":
                            yield {"type": "done", "data": finish}

        except httpx.ConnectError:
            yield {"type": "error", "data": "无法连接到 API 服务，请检查 baseURL 地址"}
        except httpx.HTTPStatusError as e:
            err_text = e.response.text[:300]
            logger.error(f"API HTTP 错误 {e.response.status_code}: {err_text}")
            yield {"type": "error", "data": f"API 请求失败 ({e.response.status_code}): {err_text}"}
        except Exception as e:
            logger.error(f"API 流式调用失败: {e}")
            yield {"type": "error", "data": f"API 流式调用失败: {e}"}


# ==================== 客户端工厂 ====================

# 全局客户端缓存
_llm_client: Optional[OpenAIClient | ArkResponsesClient] = None


def get_llm_client(
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    timeout: Optional[int] = None,
) -> OpenAIClient | ArkResponsesClient:
    """获取（或重建）LLM 客户端单例，自动选择火山方舟或 OpenAI 兼容模式"""
    global _llm_client

    from app.config import settings

    base_url = base_url or settings.LLM_BASE_URL
    model = model or settings.LLM_MODEL
    api_key = api_key or settings.LLM_API_KEY
    timeout = timeout or settings.LLM_TIMEOUT

    # 检测 API 版本以选择客户端类型
    # /v3/ 使用 Responses API（ArkResponsesClient）
    # /v1/ 使用 Chat Completions API（OpenAIClient，支持 Function Calling）
    use_responses_api = ("volces.com" in base_url and "/v3" in base_url) or (model.startswith("ep-") and "/v1" not in base_url)

    if use_responses_api:
        if not isinstance(_llm_client, ArkResponsesClient):
            logger.info(f"使用火山方舟 Responses API: {base_url}, 模型: {model}")
            _llm_client = ArkResponsesClient(
                base_url=base_url,
                model=model,
                api_key=api_key,
                timeout=timeout,
            )
    else:
        if not isinstance(_llm_client, OpenAIClient):
            logger.info(f"使用 OpenAI 兼容 API: {base_url}, 模型: {model}")
            _llm_client = OpenAIClient(
                base_url=base_url,
                model=model,
                api_key=api_key,
                timeout=timeout,
            )

    return _llm_client


def reset_llm_client() -> None:
    """重置客户端（配置变更后调用），下次调用时重建"""
    global _llm_client
    _llm_client = None
