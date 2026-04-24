"""
AgentContext：AsyncLocalStorage 零开销上下文隔离
参考 Claude Code 的 AsyncLocalStorage 设计。

核心机制：
- 使用 contextvars.ContextVar（Python 3.7+ 等价于 AsyncLocalStorage）
- 任意层级调用 get_current_agent() 即可获取当前 Agent 身份
- 无需通过函数参数层层传递

对比参数传递：
- 参数传递：必须在每个函数签名中添加 agent_id 参数
- AgentContext：调用链中任何位置都可读取，无需修改签名
"""

from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class AgentContext:
    """
    单个 Agent 的运行时上下文。
    """
    agent_id: str                          # Agent 唯一 ID
    agent_type: str = "general"            # Agent 类型（来自 AgentDefinition）
    parent_id: Optional[str] = None        # 父 Agent ID（用于追溯调用链）
    team_name: str = ""                    # 所属团队名称
    session_id: str = ""                   # 所属会话 ID
    role: str = ""                         # Agent 在团队中的角色
    color: str = "blue"                    # UI 显示颜色
    created_at: str = field(
        default_factory=lambda: datetime.now().isoformat()
    )
    metadata: dict = field(default_factory=dict)  # 扩展元数据


# ============================================================================
# AsyncLocalStorage 等价实现（Python 3.7+ contextvars）
# ============================================================================

# 当前 Agent 上下文（栈式管理，支持嵌套 Agent）
_current_context: contextvars.ContextVar[Optional[AgentContext]] = contextvars.ContextVar(
    "_current_agent_context", default=None
)

# 所有活跃 Agent 的映射（用于查询其他 Agent）
_all_contexts: contextvars.ContextVar[dict[str, AgentContext]] = contextvars.ContextVar(
    "_all_agent_contexts", default=None
)


def _init_contexts_map() -> dict[str, AgentContext]:
    """初始化全局上下文映射"""
    return {}


# ============================================================================
# 上下文管理函数
# ============================================================================

def set_agent_context(ctx: AgentContext) -> contextvars.Token:
    """
    设置当前 Agent 上下文（进入 Agent 时调用）。

    Returns:
        Token，用于 exit_agent_context 恢复
    """
    # 初始化全局映射（首次设置时）
    if _all_contexts.get(None) is None:
        _all_contexts.set({})

    # 加入全局映射
    all_ctx = _all_contexts.get() or {}
    all_ctx[ctx.agent_id] = ctx
    _all_contexts.set(all_ctx)

    # 设置当前上下文
    token = _current_context.set(ctx)
    return token


def exit_agent_context(token: contextvars.Token) -> None:
    """
    退出当前 Agent 上下文（退出 Agent 时调用）。
    """
    _current_context.reset(token)


def get_current_context() -> Optional[AgentContext]:
    """
    获取当前 Agent 上下文（在 Agent 执行期间可用）。

    Returns:
        当前 Agent 的上下文对象，若不在 Agent 执行中则返回 None
    """
    return _current_context.get(None)


def get_current_agent_id() -> Optional[str]:
    """获取当前 Agent 的 ID"""
    ctx = _current_context.get(None)
    return ctx.agent_id if ctx else None


def get_agent_context(agent_id: str) -> Optional[AgentContext]:
    """
    根据 agent_id 查找其他 Agent 的上下文（跨 Agent 查询）。
    """
    all_ctx = _all_contexts.get() or {}
    return all_ctx.get(agent_id)


def is_inside_agent() -> bool:
    """判断当前是否在 Agent 执行上下文中"""
    return _current_context.get(None) is not None


def list_active_agents() -> list[AgentContext]:
    """列出所有活跃的 Agent 上下文"""
    all_ctx = _all_contexts.get() or {}
    return list(all_ctx.values())


# ============================================================================
# 上下文管理器（用于 async with）
# ============================================================================

class AgentContextManager:
    """
    异步上下文管理器，自动化 enter/exit。

    Usage:
        async with AgentContextManager(agent_id="worker_1", agent_type="explorer") as ctx:
            # 这里 get_current_context() 返回 ctx
            ...
        # 退出后上下文自动恢复
    """

    def __init__(self, agent_id: str, **kwargs):
        self.ctx = AgentContext(agent_id=agent_id, **kwargs)
        self._token: Optional[contextvars.Token] = None

    async def __aenter__(self) -> AgentContext:
        self._token = set_agent_context(self.ctx)
        return self.ctx

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._token is not None:
            exit_agent_context(self._token)
        return False  # 不吞异常
