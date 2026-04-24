"""
ToolFilter：工具过滤层
参考 Claude Code 的三层工具过滤设计。

三层过滤（从内到外）：
  1. ALL_AGENT_DISALLOWED   — 所有 Agent 永久禁止
  2. AgentDefinition.blocked_tools  — 按 Agent 类型配置
  3. 运行时动态过滤     — 上下文感知的安全策略

核心原则：
- 工具过滤在代码层面强制执行，不依赖 LLM 的"自觉"
- 过滤结果对 LLM 透明（只暴露允许的工具 schema）
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.core.agent_types import (
    ALL_AGENT_DISALLOWED,
    ASYNC_ALLOWED,
    COORDINATOR_ALLOWED,
    AgentDefinition,
)


@dataclass
class ToolFilterContext:
    """工具过滤上下文"""
    agent_type: str = "general"
    session_id: str = ""
    allow_write: bool = True          # 是否允许写操作
    allow_bash: bool = True           # 是否允许执行命令
    allow_network: bool = True        # 是否允许网络访问
    allow_delegate: bool = True       # 是否允许委派子 Agent
    additional_blocked: frozenset[str] = frozenset()  # 额外的运行时禁止


class ToolFilter:
    """
    工具过滤器：计算给定 Agent 类型和上下文下可用的工具。

    Usage:
        filter = ToolFilter()
        allowed = filter.filter_tools(
            all_tools=tool_registry.list_tools(),
            agent_def=agent_def,
            ctx=ToolFilterContext(agent_type="explorer"),
        )
    """

    # 工具分类（按功能特性）
    WRITE_TOOLS = {"file_write", "delegate_task"}
    BASH_TOOLS = {"bash"}
    NETWORK_TOOLS = {"web_fetch", "mcp_search"}
    DANGEROUS_TOOLS = {"bash", "file_write", "delegate_task"}

    def filter_tools(
        self,
        all_tool_names: list[str],
        agent_def: AgentDefinition,
        ctx: Optional[ToolFilterContext] = None,
    ) -> list[str]:
        """
        对工具列表进行三层过滤，返回允许的工具名称列表。

        Args:
            all_tool_names: 所有可用工具的名称列表
            agent_def: Agent 定义（包含 blocked_tools）
            ctx: 运行时上下文（可选）

        Returns:
            过滤后的工具名称列表
        """
        ctx = ctx or ToolFilterContext()
        blocked = set(agent_def.blocked_tools)  # 基础层

        # --- 第1层：运行时上下文扩展禁止列表 ---
        if not ctx.allow_write:
            blocked.update(self.WRITE_TOOLS)
        if not ctx.allow_bash:
            blocked.update(self.BASH_TOOLS)
        if not ctx.allow_network:
            blocked.update(self.NETWORK_TOOLS)
        if not ctx.allow_delegate:
            blocked.discard("delegate_task")  # 先移除再重新加回来（如果禁止）
            blocked.add("delegate_task")
        blocked.update(ctx.additional_blocked)

        # --- 第2层：按 Agent 类型特殊处理 ---
        if agent_def.agent_type == "explorer":
            # 探索型：只读，不允许任何写操作
            blocked.update({"file_write", "bash", "delegate_task"})
        elif agent_def.agent_type == "planner":
            # 规划型：只读 + 不执行命令
            blocked.update({"file_write", "bash", "delegate_task", "ask_user"})
        elif agent_def.agent_type == "coordinator":
            # 协调型：只允许编排工具（但 file_read 用于读取子 Agent 结果）
            allowed_names = {"delegate_task", "send_message", "task_stop", "file_read"}
            return [t for t in all_tool_names if t in allowed_names and t not in blocked]
        elif agent_def.background:
            # 后台 Agent：严格只读
            blocked.update({"file_write", "bash", "delegate_task", "ask_user"})

        # --- 第3层：始终应用 ALL_AGENT_DISALLOWED ---
        blocked.update(ALL_AGENT_DISALLOWED)

        # 过滤
        return [t for t in all_tool_names if t not in blocked]

    def is_dangerous(self, tool_name: str) -> bool:
        """
        判断工具是否为危险操作（需要 HitL 确认）。
        """
        return tool_name in self.DANGEROUS_TOOLS

    def get_risk_level(self, tool_name: str) -> str:
        """
        返回工具的风险等级：safe / warning / danger

        - safe: 无风险，直接执行
        - warning: 需要提示，可自动执行
        - danger: 高风险，需要人工确认
        """
        if tool_name in {"bash"}:
            return "danger"
        elif tool_name in {"file_write", "delegate_task"}:
            return "warning"
        elif tool_name in {"web_fetch", "mcp_search"}:
            return "warning"
        else:
            return "safe"


# 全局单例
tool_filter = ToolFilter()
