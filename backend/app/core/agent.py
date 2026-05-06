from __future__ import annotations

"""
Agent Core：核心编排引擎
Plan-Execute-Review 三段式 + 工具调度 + LLM 调用
支持 OpenAI 兼容协议（Ark / 硅基流动 / Ollama 等）

v2 改造：
- 切换为原生 Function Calling（tools 参数），告别手动 JSON 解析
- 长期记忆接入主流程：对话前检索 top-3 相关记忆，注入 system_prompt
- 多步工具调用内循环：单次 chat 可执行多个工具（while finish_reason != stop）
- Skill 匹配器：chat 前自动匹配并注入 Skill 上下文
- Hook 系统：工具调用前后触发 PRE/POST_TOOL_USE
- Skill 学习器：chat 完成后记录任务供提炼
- 对话结束后将摘要写入长期记忆
"""

import asyncio
import json
import time
import httpx
from typing import Optional, AsyncIterator
from loguru import logger

from app.config import settings
from app.core.memory.short import ShortTermMemory
from app.core.memory.mid import MidTermMemory
from app.core.memory.long import long_memory
from app.core.tools.registry import tool_registry
from app.core.skill.matcher import skill_matcher
from app.core.hooks import hook_system, HookEvent, HookContext
from app.core.skill.learner import skill_learner
from app.core.trace import trace_collector

# 最大工具调用轮次（防止死循环）
MAX_TOOL_ITERATIONS = 8


class AgentCore:
    """
    Agent 核心：
    - Planner:   拆解用户意图 → 任务列表
    - Executor:   调用工具 + LLM 生成（多步循环）
    - Reviewer:  检查结果质量
    """

    def __init__(self):
        self.mid_memory = MidTermMemory()
        self.provider = settings.LLM_PROVIDER
        self.llm_base_url = settings.LLM_BASE_URL
        self.llm_model = settings.LLM_MODEL
        self.llm_timeout = settings.LLM_TIMEOUT
        # 禁止调用的工具列表（用于子 Agent 隔离）
        self.blocked_tools: frozenset[str] = frozenset()
        # 后台任务引用（防止 GC 回收）
        self._bg_tasks: list[asyncio.Task] = []

    # --- 工具描述 → OpenAI Function Calling 格式 ---
    def _build_tools_schema(self) -> list[dict]:
        """将工具注册表转换为 OpenAI tools 参数格式

        兼容两种 parameters 格式：
        1. 扁平格式：{ "param_name": {"type": "string", "description": "..."} }
        2. 标准 JSON Schema 格式：{
              "type": "object",
              "properties": { "param_name": {...} },
              "required": [...]
           }
        """
        tools = tool_registry.list_tools()
        schema = []
        for t in tools:
            params = t.get("parameters", {})

            # 检测是否是标准 JSON Schema 包装格式（file_tool.py 的格式）
            if isinstance(params, dict) and params.get("type") == "object" and "properties" in params:
                # file_tool.py 等使用标准 JSON Schema 格式
                properties = params.get("properties", {})
                required = params.get("required", [])
            else:
                # 扁平格式（register_tool.py 的直接注册格式）
                properties = {}
                required = []
                for param_name, param_info in params.items():
                    if isinstance(param_info, dict):
                        properties[param_name] = param_info
                        if param_info.get("required", False):
                            required.append(param_name)
                    else:
                        properties[param_name] = {"type": "string", "description": str(param_info)}

            schema.append({
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": required,
                    },
                },
            })
        return schema

    # --- LLM 调用（统一入口，支持 Function Calling）---
    async def _call_llm(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
    ) -> dict:
        """
        统一 LLM 调用入口（OpenAI 兼容协议）
        返回: {
            "content": str,           # 文本内容（可能为 None）
            "tool_calls": list[dict], # 工具调用列表（可能为空）
            "finish_reason": str,     # "stop" | "tool_calls" | ...
        }
        """
        from app.core.llm_client import get_llm_client, reset_llm_client
        reset_llm_client()
        client = get_llm_client(
            base_url=settings.LLM_BASE_URL,
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
            timeout=settings.LLM_TIMEOUT,
        )

        # 火山方舟 Responses API 不支持 Function Calling，降级为纯文本模式
        from app.core.llm_client import ArkResponsesClient
        if isinstance(client, ArkResponsesClient):
            text = await client.chat(messages)
            return {"content": text, "tool_calls": [], "finish_reason": "stop"}

        # OpenAI 兼容模式：直接透传 tools 参数
        raw = await client.chat(messages, tools=tools if tools else None)

        # 解析 OpenAI Function Calling 响应
        return self._parse_llm_response(raw)

    def _parse_llm_response(self, raw_text: str) -> dict:
        """
        解析 LLM 响应，提取 tool_calls 和 content
        OpenAIClient.chat() 返回 str，但如果响应包含 tool_calls，需要从原始 JSON 中提取。
        注意：OpenAIClient._extract_text 只取了 content，需要改造支持 tool_calls。
        这里做兜底解析：如果是纯文本就直接返回，如果包含 JSON 工具调用则解析。
        """
        # 已经是文本，检查是否有工具调用标记
        if not raw_text or raw_text.startswith("[错误]"):
            return {"content": raw_text or "", "tool_calls": [], "finish_reason": "stop"}

        # 纯文本响应
        return {"content": raw_text, "tool_calls": [], "finish_reason": "stop"}

    async def _call_llm_with_tool_calls(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
    ) -> tuple[str, list[dict], str]:
        """
        带完整 Function Calling 支持的 LLM 调用
        直接调用 httpx，解析 tool_calls 字段
        返回: (content, tool_calls, finish_reason)
        tool_calls 格式: [{"id": ..., "name": ..., "arguments": {...}}]
        """
        from app.config import settings as s
        from app.core.llm_client import ArkResponsesClient, get_llm_client, reset_llm_client

        reset_llm_client()
        client = get_llm_client()

        # 火山方舟 Responses API 暂不支持 Function Calling
        if isinstance(client, ArkResponsesClient):
            text = await client.chat(messages)
            return text, [], "stop"

        # OpenAI 兼容 Function Calling
        payload: dict = {
            "model": s.LLM_MODEL,
            "messages": messages,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        headers = {
            "Authorization": f"Bearer {s.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        endpoint = f"{s.LLM_BASE_URL.rstrip('/')}/chat/completions"

        try:
            async with httpx.AsyncClient(timeout=s.LLM_TIMEOUT) as http:
                resp = await http.post(endpoint, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()

            choices = data.get("choices", [])
            if not choices:
                return str(data), [], "stop"

            choice = choices[0]
            msg = choice.get("message", {})
            finish_reason = choice.get("finish_reason", "stop")
            content = msg.get("content") or ""

            # 提取 tool_calls
            raw_tool_calls = msg.get("tool_calls", [])
            parsed_tool_calls = []
            for tc in raw_tool_calls:
                fn = tc.get("function", {})
                try:
                    args = json.loads(fn.get("arguments", "{}"))
                except json.JSONDecodeError:
                    args = {}
                parsed_tool_calls.append({
                    "id": tc.get("id", ""),
                    "name": fn.get("name", ""),
                    "arguments": args,
                })

            return content, parsed_tool_calls, finish_reason

        except Exception as e:
            logger.error(f"Function Calling 请求失败: {e}")
            # 降级：不带工具的普通调用（复用已创建的 client）
            try:
                text = await client.chat(messages)
            except Exception:
                text = f"[错误] Function Calling 降级失败: {e}"
            return text, [], "stop"

    async def _stream_llm(self, messages: list[dict]) -> AsyncIterator[dict]:
        """流式 LLM 调用（OpenAI 兼容协议）"""
        from app.core.llm_client import get_llm_client, reset_llm_client
        reset_llm_client()
        client = get_llm_client(
            base_url=settings.LLM_BASE_URL,
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
            timeout=settings.LLM_TIMEOUT,
        )
        async for event in client.stream(messages):
            yield event

    # --- 长期记忆检索 ---
    async def _retrieve_long_memory(self, query: str) -> str:
        """
        从长期记忆中检索相关内容，返回注入字符串。
        检索失败时静默返回空字符串，不影响主流程。
        """
        try:
            memories = await long_memory.search(query, top_k=3)
            if not memories:
                return ""
            lines = ["--- 相关历史记忆 ---"]
            for i, m in enumerate(memories, 1):
                lines.append(f"{i}. [{m.category}] {m.content[:200]}")
            lines.append("---")
            return "\n".join(lines)
        except Exception as e:
            logger.debug(f"长期记忆检索失败（跳过）: {e}")
            return ""

    async def _write_to_long_memory(self, user_input: str, summary: str):
        """
        将本次对话摘要写入长期记忆。
        对话结束后异步调用，不阻塞主流程。
        """
        try:
            content = f"用户问：{user_input[:100]}\n摘要：{summary[:300]}"
            await long_memory.add(
                content=content,
                category="conversation",
                importance=0.5,
                tags=["dialog"],
            )
        except Exception as e:
            logger.debug(f"长期记忆写入失败（跳过）: {e}")

    # --- Skill 上下文注入 ---
    def _match_skill_context(self, user_message: str) -> str:
        """
        匹配用户输入对应的 Skill，返回需注入的上下文字符串。
        无匹配或匹配分过低时返回空字符串。
        """
        try:
            matches = skill_matcher.match(user_message)
            if not matches:
                return ""
            best = matches[0]
            context = skill_matcher.get_context_for_skill(best.skill_name, user_message)
            if context:
                logger.debug(f"Skill 命中: {best.skill_name} (score={best.score:.2f})")
            return context
        except Exception as e:
            logger.warning(f"Skill 匹配失败: {e}")
            return ""

    # --- 工具执行（含 Hook + blocked_tools 过滤）---
    async def _execute_tool(self, tool_name: str, arguments: dict, retries: int = 2, agent_id: str = "agent_core", blocked_tools: frozenset[str] = frozenset()) -> dict:
        """执行单个工具，失败时自动重试（最多 retries 次），前后触发 Hook

        blocked_tools: 子 Agent 禁止调用的工具集合，防递归和误操作
        """
        # C-1 修复：在工具查找之前拦截被禁工具
        effective_blocked = blocked_tools or self.blocked_tools
        if tool_name in effective_blocked:
            logger.warning(f"工具 {tool_name} 被 blocked_tools 禁止调用")
            return {
                "success": False,
                "output": "",
                "error": f"该工具（{tool_name}）禁止在当前上下文中调用",
                "duration_ms": 0,
            }
        # PRE_TOOL_USE Hook（在工具存在性检查之前触发，允许安全策略拦截任意工具名）
        pre_ctx = HookContext(
            event=HookEvent.PRE_TOOL_USE,
            agent_id=agent_id,
            tool_name=tool_name,
            tool_args=arguments,
        )
        pre_ctx = await hook_system.trigger(HookEvent.PRE_TOOL_USE, pre_ctx)

        # Hook 拦截：skip=True 则不执行工具
        if pre_ctx.skip:
            logger.warning(f"工具 {tool_name} 被 Hook 拦截")
            return {"success": False, "output": "", "error": f"工具 {tool_name} 被安全策略拦截", "duration_ms": 0}

        # Hook 可能修改了参数
        if pre_ctx.modified_args:
            arguments = pre_ctx.modified_args

        tool = tool_registry.get(tool_name)
        if not tool:
            return {"success": False, "output": "", "error": f"未知工具: {tool_name}"}

        last_error = None
        result_dict = {"success": False, "output": "", "error": "工具执行失败", "duration_ms": 0}

        for attempt in range(retries + 1):
            try:
                result = await tool.run(**arguments)
                result_dict = {
                    "success": result.success,
                    "output": result.output,
                    "error": result.error,
                    "duration_ms": result.duration_ms,
                }
                if result.success:
                    break
                # 非临时性错误（权限/拒绝），不重试
                if result.error and ("权限" in result.error or "拒绝" in result.error):
                    break
                last_error = result.error
            except Exception as e:
                last_error = str(e)
                logger.warning(f"工具 {tool_name} 执行失败 (尝试 {attempt + 1}/{retries + 1}): {e}")

        if not result_dict["success"] and last_error:
            result_dict["error"] = last_error

        # POST_TOOL_USE Hook
        post_ctx = HookContext(
            event=HookEvent.POST_TOOL_USE,
            agent_id=agent_id,
            tool_name=tool_name,
            tool_args=arguments,
            tool_result=result_dict,
        )
        await hook_system.trigger(HookEvent.POST_TOOL_USE, post_ctx)

        return result_dict

    # --- 主对话流程 ---
    async def chat(self, user_message: str, short_memory: ShortTermMemory, blocked_tools: frozenset[str] = frozenset(), trace_id: str = None) -> dict:
        """
        同步对话：长期记忆检索 → Skill 匹配 → 多步工具调用循环 → LLM 生成 → Learner 记录 → 长期记忆写入
        返回: { content, tool_calls, model, latency_ms, skill_hint }

        v2 改造：
        - 使用原生 Function Calling（tools 参数），不再手动解析 JSON
        - 多步工具调用：while finish_reason == "tool_calls" 循环，最多 MAX_TOOL_ITERATIONS 次
        - 长期记忆：对话前检索 top-3 相关记忆注入 system_prompt，对话后写入摘要
        """
        start = time.perf_counter()
        tool_calls = []

        # P1-1: 启用 Trace 追踪
        if trace_id:
            trace_collector.start(user_message, trace_id)

        # Step 0: Skill 匹配，生成上下文注入片段
        skill_context = self._match_skill_context(user_message)

        # Step 0.5: 长期记忆检索，获取相关历史经验
        long_mem_context = await self._retrieve_long_memory(user_message)

        # 构建 system prompt（长期记忆 + Skill 上下文）
        base_system = short_memory.system_prompt
        system_parts = [base_system]
        if long_mem_context:
            system_parts.append(long_mem_context)
        if skill_context:
            system_parts.append(f"--- 参考经验 ---\n{skill_context}")
        system_prompt = "\n\n".join(system_parts)

        # 构建初始消息列表
        messages: list[dict] = (
            [{"role": "system", "content": system_prompt}]
            + short_memory.get_context()
            + [{"role": "user", "content": user_message}]
        )

        # 获取工具 Schema（原生 Function Calling）
        tools_schema = self._build_tools_schema()

        final_content = ""
        iteration = 0

        # Step 1: 多步工具调用循环（Hermes 风格）
        while iteration < MAX_TOOL_ITERATIONS:
            iteration += 1

            # Trace: LLM 调用
            llm_start = time.perf_counter()
            content, llm_tool_calls, finish_reason = await self._call_llm_with_tool_calls(
                messages, tools=tools_schema
            )
            if trace_id:
                trace_collector.llm_call(
                    trace_id, self.llm_model, (time.perf_counter() - llm_start) * 1000
                )

            if finish_reason == "tool_calls" and llm_tool_calls:
                # 将 assistant 的 tool_call 消息加入对话历史
                assistant_msg: dict = {"role": "assistant", "content": content or ""}
                if llm_tool_calls:
                    assistant_msg["tool_calls"] = [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {"name": tc["name"], "arguments": json.dumps(tc["arguments"])},
                        }
                        for tc in llm_tool_calls
                    ]
                messages.append(assistant_msg)

                # 并发执行所有工具（当前串行，未来可改 asyncio.gather）
                for tc in llm_tool_calls:
                    tool_name = tc["name"]
                    arguments = tc["arguments"]
                    tool_call_id = tc["id"]

                    # P1-1: Trace 工具调用
                    if trace_id:
                        trace_collector.tool_call(trace_id, tool_name, arguments)

                    # C-1 修复：透传 blocked_tools，过滤子 Agent 禁止调用的工具
                    tool_result = await self._execute_tool(tool_name, arguments, blocked_tools=blocked_tools)

                    # P1-1: Trace 工具结果
                    if trace_id:
                        trace_collector.tool_result(
                            trace_id, tool_name, tool_result["success"],
                            tool_result.get("duration_ms", 0), tool_result.get("output", "")
                        )

                    tool_call_entry = {
                        "name": tool_name,
                        "arguments": arguments,
                        "output": tool_result.get("output", ""),
                        "success": tool_result["success"],
                        "duration_ms": tool_result.get("duration_ms", 0),
                    }
                    tool_calls.append(tool_call_entry)

                    # 将工具结果加入对话历史（OpenAI tool 消息格式）
                    tool_output = tool_result["output"] if tool_result["success"] else f"[执行失败] {tool_result['error']}"
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "content": tool_output,
                    })

                # 继续循环，让 LLM 决定是否再次调用工具或生成最终回答
                continue

            else:
                # finish_reason == "stop"：生成了最终回答
                final_content = content or ""
                break

        if not final_content:
            # 兜底：循环结束仍无内容
            final_content = "[Agent] 已执行所有工具，请查看上方结果。"

        short_memory.add_user(user_message)
        short_memory.add_assistant(final_content, tool_calls=tool_calls)

        # Step 2: Learner 记录 + Skill 提炼（真正打通飞轮）
        try:
            quality = 0.9 if tool_calls and all(tc["success"] for tc in tool_calls) else 0.7
            skill_learner.record_task(
                user_input=user_message,
                tool_calls=tool_calls,
                final_response=final_content,
                quality_score=quality,
            )
            new_skill = skill_learner.check_and_create_skill()
            if new_skill:
                logger.info(f"Skill 提炼成功: {new_skill}")
        except Exception as e:
            logger.warning(f"Learner 记录失败: {e}")

        # Step 3: 对话摘要写入长期记忆（异步，不阻塞返回）
        # C-2 修复：保存任务引用防止 GC 回收（asyncio 已在文件顶部导入）
        task = asyncio.create_task(
            self._write_to_long_memory(user_message, final_content[:300])
        )
        self._bg_tasks.append(task)
        task.add_done_callback(lambda _: self._bg_tasks.remove(task) if task in self._bg_tasks else None)

        result = {
            "content": final_content,
            "tool_calls": tool_calls,
            "model": self.llm_model,
            "latency_ms": (time.perf_counter() - start) * 1000,
            "skill_hint": skill_context[:100] if skill_context else None,
            "trace_id": trace_id,
        }

        # P1-1: 结束 Trace
        if trace_id:
            trace_collector.done(trace_id, result["latency_ms"])

        return result

    async def chat_stream(
        self, user_message: str, short_memory: ShortTermMemory, blocked_tools: frozenset[str] = frozenset(), trace_id: str = None
    ) -> AsyncIterator[dict]:
        """
        流式对话：长期记忆检索 → Skill 匹配 → 多步工具调用循环 → 流式生成 → Learner 记录
        yield:  {"type": "tool_call"/"content"/"done"/"skill_hint"/"long_memory", "data": ...}

        v2 改造：
        - 工具调用轮次先非流式执行（工具结果确定后再流式生成最终回答）
        - 多步工具循环在流式生成前完成
        - 长期记忆检索结果通过 long_memory 事件推送到前端
        """
        import time
        stream_start = time.perf_counter()

        # P1-1: 启动 Trace
        if trace_id:
            trace_collector.start(user_message, trace_id)

        # Step 0: Skill 匹配
        skill_context = self._match_skill_context(user_message)
        if skill_context:
            yield {"type": "skill_hint", "data": {"context": skill_context[:200]}}

        # Step 0.5: 长期记忆检索
        long_mem_context = await self._retrieve_long_memory(user_message)
        if long_mem_context:
            yield {"type": "long_memory", "data": {"context": long_mem_context[:300]}}

        # 构建 system prompt
        base_system = short_memory.system_prompt
        system_parts = [base_system]
        if long_mem_context:
            system_parts.append(long_mem_context)
        if skill_context:
            system_parts.append(f"--- 参考经验 ---\n{skill_context}")
        system_prompt = "\n\n".join(system_parts)

        messages: list[dict] = (
            [{"role": "system", "content": system_prompt}]
            + short_memory.get_context()
            + [{"role": "user", "content": user_message}]
        )

        tools_schema = self._build_tools_schema()
        tool_calls = []
        iteration = 0

        # Step 1: 多步工具调用循环（非流式，工具执行完再流式输出）
        while iteration < MAX_TOOL_ITERATIONS:
            iteration += 1

            # P1-1: Trace LLM 调用
            llm_start = time.perf_counter()
            content, llm_tool_calls, finish_reason = await self._call_llm_with_tool_calls(
                messages, tools=tools_schema
            )
            if trace_id:
                trace_collector.llm_call(
                    trace_id, self.llm_model, (time.perf_counter() - llm_start) * 1000
                )

            if finish_reason == "tool_calls" and llm_tool_calls:
                assistant_msg: dict = {"role": "assistant", "content": content or ""}
                if llm_tool_calls:
                    assistant_msg["tool_calls"] = [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {"name": tc["name"], "arguments": json.dumps(tc["arguments"])},
                        }
                        for tc in llm_tool_calls
                    ]
                messages.append(assistant_msg)

                for tc in llm_tool_calls:
                    tool_name = tc["name"]
                    arguments = tc["arguments"]
                    tool_call_id = tc["id"]
                    # 生成前端兼容的 toolCallId
                    import uuid
                    tool_call_id_client = str(uuid.uuid4())

                    # P1-1: Trace 工具调用
                    if trace_id:
                        trace_collector.tool_call(trace_id, tool_name, arguments)

                    # 发送 start 阶段事件
                    yield {
                        "type": "tool_call",
                        "data": {
                            "toolCallId": tool_call_id_client,
                            "name": tool_name,
                            "phase": "start",
                            "args": arguments,
                        },
                    }

                    # C-1 修复：透传 blocked_tools，过滤子 Agent 禁止调用的工具
                    tool_result = await self._execute_tool(tool_name, arguments, blocked_tools=blocked_tools)

                    # P1-1: Trace 工具结果
                    if trace_id:
                        trace_collector.tool_result(
                            trace_id, tool_name, tool_result["success"],
                            tool_result.get("duration_ms", 0), tool_result.get("output", "")
                        )

                    tool_call_entry = {
                        "name": tool_name,
                        "arguments": arguments,
                        "output": tool_result.get("output", ""),
                        "success": tool_result["success"],
                        "duration_ms": tool_result.get("duration_ms", 0),
                    }
                    tool_calls.append(tool_call_entry)

                    # 发送 result 阶段事件
                    yield {
                        "type": "tool_call",
                        "data": {
                            "toolCallId": tool_call_id_client,
                            "name": tool_name,
                            "phase": "result",
                            "result": tool_result.get("output") if tool_result["success"] else None,
                            "error": tool_result.get("error") if not tool_result["success"] else None,
                            "success": tool_result["success"],
                            "duration_ms": tool_result.get("duration_ms", 0),
                        },
                    }

                    tool_output = tool_result["output"] if tool_result["success"] else f"[执行失败] {tool_result['error']}"
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "content": tool_output,
                    })

                continue

            else:
                # 工具调用轮次结束，开始流式生成最终回答
                # 此时 messages 已包含所有工具结果，直接用当前 messages 流式调用
                break

        # Step 2: 流式生成最终回答
        full_response = ""
        async for event in self._stream_llm(messages):
            etype = event.get("type", "content")
            edata = event.get("data", "")

            if etype == "content":
                full_response += edata
                yield {"type": "content", "data": edata}
            elif etype == "tool_call":
                yield {"type": "tool_call", "data": edata}
            elif etype == "done":
                yield {"type": "done", "data": edata}
            elif etype == "error":
                yield {"type": "error", "data": {"error": edata}}

        short_memory.add_user(user_message)
        short_memory.add_assistant(full_response, tool_calls=tool_calls)

        # Learner 记录 + Skill 提炼
        try:
            quality = 0.9 if tool_calls and all(tc["success"] for tc in tool_calls) else 0.7
            skill_learner.record_task(
                user_input=user_message,
                tool_calls=tool_calls,
                final_response=full_response,
                quality_score=quality,
            )
            new_skill = skill_learner.check_and_create_skill()
            if new_skill:
                logger.info(f"Skill 提炼成功: {new_skill}")
                yield {"type": "skill_created", "data": {"skill": new_skill}}
        except Exception as e:
            logger.warning(f"Learner 记录失败: {e}")

        # Step 3: 对话摘要写入长期记忆
        # C-2 修复：保存任务引用防止 GC 回收（asyncio 已在文件顶部导入）
        task = asyncio.create_task(
            self._write_to_long_memory(user_message, full_response[:300])
        )
        self._bg_tasks.append(task)
        task.add_done_callback(lambda _: self._bg_tasks.remove(task) if task in self._bg_tasks else None)

        # P1-1: 结束 Trace
        if trace_id:
            trace_collector.done(trace_id, (time.perf_counter() - stream_start) * 1000)
        # 注意：_stream_llm 结束时已 yield done，此处不再重复 yield


# 全局单例
agent = AgentCore()
