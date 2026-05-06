"""
Hook 系统
支持 PreHook / PostHook / Stop / SessionStart 等事件钩子
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Callable, Any, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from loguru import logger


class HookEvent(Enum):
    """Hook 事件类型"""
    PRE_TOOL_USE = "pre_tool_use"      # 工具调用前
    POST_TOOL_USE = "post_tool_use"    # 工具调用后
    PRE_SESSION = "pre_session"        # 会话开始前
    POST_SESSION = "post_session"       # 会话结束后
    STOP = "stop"                      # Agent 停止时
    ERROR = "error"                    # 错误发生时


@dataclass
class HookContext:
    """Hook 上下文"""
    event: HookEvent
    agent_id: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    # 事件相关数据
    tool_name: str = None
    tool_args: dict = None
    tool_result: Any = None
    session_id: str = None
    error: Exception = None
    # 拦截控制
    skip: bool = False
    modified_args: dict = None


@dataclass
class Hook:
    """Hook 定义"""
    id: str
    name: str
    event: HookEvent
    handler: Callable  # async def handler(ctx: HookContext) -> HookContext
    enabled: bool = True
    priority: int = 0  # 优先级，数字越小越先执行
    description: str = ""


class BaseHook(ABC):
    """
    Hook 抽象基类。
    子类只需实现 `handle` 方法，init 传入基本属性。
    """

    def __init__(
        self,
        id: str,
        name: str,
        event: HookEvent,
        priority: int = 0,
        description: str = "",
    ):
        self.id = id
        self.name = name
        self.event = event
        self.priority = priority
        self.description = description
        self.enabled = True

    @abstractmethod
    async def handle(self, ctx: HookContext) -> HookContext:
        """处理 Hook 事件，子类必须实现"""
        ...

    def to_hook(self) -> Hook:
        """将 BaseHook 实例转成 Hook dataclass（用于注册到 HookSystem）"""
        return Hook(
            id=self.id,
            name=self.name,
            event=self.event,
            handler=self.handle,
            enabled=self.enabled,
            priority=self.priority,
            description=self.description,
        )


class HookSystem:
    """
    Hook 系统

    支持的事件：
    - PreToolUse: 工具调用前（可拦截、修改参数）
    - PostToolUse: 工具调用后（可处理结果）
    - PreSession: 会话开始前
    - PostSession: 会话结束后
    - Stop: Agent 停止时
    - Error: 错误发生时
    """

    def __init__(self):
        self._hooks: dict[HookEvent, list[Hook]] = {
            event: [] for event in HookEvent
        }

    def register(
        self,
        hook_id: str,
        name: str,
        event: HookEvent,
        handler: Callable,
        enabled: bool = True,
        priority: int = 0,
        description: str = ""
    ) -> Hook:
        """注册 Hook"""
        hook = Hook(
            id=hook_id,
            name=name,
            event=event,
            handler=handler,
            enabled=enabled,
            priority=priority,
            description=description,
        )

        hooks = self._hooks[event]
        hooks.append(hook)
        # 按优先级排序
        hooks.sort(key=lambda h: h.priority)

        logger.debug(f"注册 Hook: {name} ({event.value})")
        return hook

    def unregister(self, hook_id: str, event: HookEvent = None):
        """注销 Hook"""
        if event:
            self._hooks[event] = [h for h in self._hooks[event] if h.id != hook_id]
        else:
            for event_hooks in self._hooks.values():
                event_hooks[:] = [h for h in event_hooks if h.id != hook_id]

    def enable(self, hook_id: str, event: HookEvent):
        """启用 Hook"""
        for hook in self._hooks[event]:
            if hook.id == hook_id:
                hook.enabled = True
                break

    def disable(self, hook_id: str, event: HookEvent):
        """禁用 Hook"""
        for hook in self._hooks[event]:
            if hook.id == hook_id:
                hook.enabled = False
                break

    async def trigger(self, event: HookEvent, ctx: HookContext) -> HookContext:
        """触发 Hook 链"""
        hooks = self._hooks.get(event, [])
        results: list[Any] = []

        for hook in hooks:
            if not hook.enabled:
                continue

            try:
                if asyncio.iscoroutinefunction(hook.handler):
                    ctx = await hook.handler(ctx)
                else:
                    ctx = hook.handler(ctx)

                results.append({"hook": hook.id, "success": True})

                # 如果被标记跳过，停止执行后续 Hook
                if ctx.skip:
                    logger.debug(f"Hook {hook.id} 请求跳过")
                    break

            except Exception as e:
                logger.error(f"Hook {hook.id} 执行失败: {e}")
                results.append({"hook": hook.id, "success": False, "error": str(e)})

        ctx._hook_results = results
        return ctx

    def list_hooks(self, event: HookEvent = None) -> list[dict]:
        """列出 Hook"""
        if event:
            return [
                {
                    "id": h.id,
                    "name": h.name,
                    "event": h.event.value,
                    "enabled": h.enabled,
                    "priority": h.priority,
                    "description": h.description,
                }
                for h in self._hooks.get(event, [])
            ]

        all_hooks = []
        for evt, hooks in self._hooks.items():
            all_hooks.extend([
                {
                    "id": h.id,
                    "name": h.name,
                    "event": evt.value,
                    "enabled": h.enabled,
                    "priority": h.priority,
                    "description": h.description,
                }
                for h in hooks
            ])
        return all_hooks


# ============= 内置 Hooks =============

def create_security_hook() -> Hook:
    """创建安全检查 Hook"""

    async def security_check(ctx: HookContext) -> HookContext:
        """检查工具调用权限"""
        if ctx.event == HookEvent.PRE_TOOL_USE:
            dangerous_tools = {"bash_command", "file_write", "code_interpreter"}

            if ctx.tool_name in dangerous_tools:
                # TODO: 实现实际权限检查
                logger.warning(f"危险工具调用: {ctx.tool_name}")

            # 可以在这里拦截
            # if some_condition:
            #     ctx.skip = True
            #     logger.warning(f"工具 {ctx.tool_name} 被安全策略拦截")

        return ctx

    return Hook(
        id="builtin_security",
        name="安全检查",
        event=HookEvent.PRE_TOOL_USE,
        handler=security_check,
        priority=100,  # 较低优先级，后执行
        description="内置安全检查"
    )


def create_logging_hook() -> Hook:
    """创建日志 Hook"""

    async def log_tool(ctx: HookContext) -> HookContext:
        """记录工具调用"""
        if ctx.event == HookEvent.POST_TOOL_USE:
            if ctx.tool_result:
                # tool_result 可能是 ToolResult dataclass 或 dict
                if hasattr(ctx.tool_result, 'success'):
                    ok = ctx.tool_result.success
                    err = getattr(ctx.tool_result, 'error', '') or ''
                elif isinstance(ctx.tool_result, dict):
                    ok = ctx.tool_result.get("success", False)
                    err = ctx.tool_result.get("error", '') or ''
                else:
                    ok = False
                    err = str(ctx.tool_result)
                status = "成功" if ok else "失败"
                if err:
                    logger.info(f"[Hook] 工具调用: {ctx.tool_name} - {status} | {err}")
                else:
                    logger.info(f"[Hook] 工具调用: {ctx.tool_name} - {status}")

        if ctx.event == HookEvent.ERROR:
            logger.error(f"[Hook] 错误: {ctx.error}")

        return ctx

    return Hook(
        id="builtin_logging",
        name="日志记录",
        event=HookEvent.POST_TOOL_USE,
        handler=log_tool,
        priority=50,
        description="内置日志记录"
    )


def create_memory_hook() -> Hook:
    """创建记忆 Hook"""

    async def record_session(ctx: HookContext) -> HookContext:
        """记录会话信息"""
        if ctx.event == HookEvent.POST_SESSION:
            # TODO: 将会话信息写入记忆
            logger.info(f"[Hook] 会话结束: {ctx.session_id}")

        return ctx

    return Hook(
        id="builtin_memory",
        name="记忆记录",
        event=HookEvent.POST_SESSION,
        handler=record_session,
        priority=30,
        description="内置记忆记录"
    )


# 全局 Hook 系统
hook_system = HookSystem()

# 注册内置 Hooks（先实例化再注册，避免同一行多次调用工厂函数产生不同实例）
_security_hook = create_security_hook()
hook_system.register(
    _security_hook.id,
    _security_hook.name,
    _security_hook.event,
    _security_hook.handler,
    priority=100,
    description=_security_hook.description,
)

_logging_hook = create_logging_hook()
hook_system.register(
    _logging_hook.id,
    _logging_hook.name,
    _logging_hook.event,
    _logging_hook.handler,
    priority=50,
    description=_logging_hook.description,
)

_memory_hook = create_memory_hook()
hook_system.register(
    _memory_hook.id,
    _memory_hook.name,
    _memory_hook.event,
    _memory_hook.handler,
    priority=30,
    description=_memory_hook.description,
)
