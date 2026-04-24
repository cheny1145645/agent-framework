"""
AgentDefinition 类型系统
参考 Claude Code 的 typed agent 角色设计。

每个 Agent 有明确的类型、工具权限、模型选择和系统提示生成函数。
支持三种来源覆盖优先级（从低到高）：
  built-in < plugin < userSettings < projectSettings < flagSettings

相比 Claude Code 的简化版本（专注内置 Agent 类型），
适配 OmniAgent 的 FastAPI + Python 生态。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional

# ============================================================================
# 工具过滤层（三层）
# ============================================================================

# --- 第1层：所有 Agent 永久禁止的工具 ---
# 这些工具在任何上下文中都不应该被 LLM 直接调用
ALL_AGENT_DISALLOWED: frozenset[str] = frozenset({
    # 元操作：改变 Agent 自身状态，不能由 LLM 自主触发
    "ask_user",           # 向用户提问（应走 HitL 路由，不应自动调用）
    "exit_plan_mode",     # 退出 Plan 模式
    "enter_plan_mode",    # 进入 Plan 模式
    "task_output",        # 任务输出（Agent 间通信，不应被 LLM 直接调用）
})

# --- 第2层：自定义 Agent 禁止的工具（可按类型覆盖） ---
CUSTOM_AGENT_DISALLOWED: frozenset[str] = frozenset({
    "delegate_task",      # 禁止非内置 Agent 嵌套子 Agent
    "file_write",         # 高危写操作，按需放开
})

# --- 第3层：后台 Agent 只允许的工具（白名单） ---
ASYNC_ALLOWED: frozenset[str] = frozenset({
    "file_read",
    "bash",               # 但受沙箱限制
    "web_fetch",
    "mcp_search",
    # 不允许任何写操作
})

# --- Coordinator 专用工具（只允许编排工具） ---
COORDINATOR_ALLOWED: frozenset[str] = frozenset({
    "delegate_task",
    "send_message",
    "task_stop",
})


# ============================================================================
# Agent 类型枚举
# ============================================================================

class AgentType(Enum):
    """
    OmniAgent 内置 Agent 类型，对应 Claude Code 的 AgentDefinition。

    设计原则：
    - 模型选择：探索任务用小模型（省钱+高并发），执行任务用大模型
    - 工具权限：最小权限原则，只给任务需要的工具
    - 背景标识：后台 Agent 自动只允许读操作
    """
    # 通用主 Agent（默认）
    GENERAL = "general"

    # 探索型：轻量信息搜集，只读，haiku 模型
    # 等同 Claude Code 的 Explore Agent
    EXPLORER = "explorer"

    # 规划型：架构分析，只读，不写文件
    # 等同 Claude Code 的 Plan Agent
    PLANNER = "planner"

    # 编码型：完整工具集，执行开发任务
    CODER = "coder"

    # 验证型：对抗性测试，只读，后台运行
    # Claude Code 用红色标识
    VERIFIER = "verifier"

    # 协调型：编排其他 Agent，只允许编排工具
    # 等同 Claude Code 的 Coordinator Mode
    COORDINATOR = "coordinator"

    # 特定领域型：针对特定 Skill 域优化的 Agent
    DOMAIN = "domain"


# ============================================================================
# AgentDefinition 数据类
# ============================================================================

@dataclass
class AgentDefinition:
    """
    Agent 定义：对标 Claude Code 的 AgentDefinition 类型契约。

    Attributes:
        agent_type: 唯一标识，如 'general' / 'explorer' / 'planner'
        name: 显示名称
        description: 简短描述（用于人类理解）
        when_to_use: 何时使用此 Agent（用于自动选择）
        allowed_tools: 可用工具列表，["*"] 表示全部（但受 ALL_AGENT_DISALLOWED 过滤）
        disallowed_tools: 额外禁止的工具（叠加在 ALL_AGENT_DISALLOWED 之上）
        blocked_tools: 最终生效的禁止工具集合（computed）
        model: 模型选择策略
        max_turns: 最大对话轮次，防无限循环
        background: 是否后台异步运行
        get_system_prompt: 系统提示词生成函数
        tags: 标签，用于分类和匹配
    """
    agent_type: str
    name: str
    description: str
    when_to_use: str = ""
    allowed_tools: list[str] = field(default_factory=lambda: ["*"])
    disallowed_tools: list[str] = field(default_factory=list)
    model: str = "inherit"          # inherit | haiku | sonnet | opus | 具体模型名
    max_turns: int = 50             # 默认 50 轮，防死循环
    background: bool = False         # 是否后台异步运行
    get_system_prompt: Optional[Callable[[dict], str]] = None
    tags: list[str] = field(default_factory=list)

    def __post_init__(self):
        """计算最终生效的 blocked_tools"""
        all_blocked = set(ALL_AGENT_DISALLOWED)
        all_blocked.update(CUSTOM_AGENT_DISALLOWED)
        all_blocked.update(self.disallowed_tools)
        self.blocked_tools: frozenset[str] = frozenset(all_blocked)

    def effective_tools(self, all_tool_names: list[str]) -> list[str]:
        """
        计算给定工具列表中的有效工具。
        """
        if "*" in self.allowed_tools:
            # 允许全部，但过滤掉 blocked_tools
            return [t for t in all_tool_names if t not in self.blocked_tools]
        # 只允许白名单中的工具，再过滤 blocked
        return [t for t in self.allowed_tools if t not in self.blocked_tools]

    def effective_model(self, default_model: str) -> str:
        """返回实际使用的模型"""
        if self.model == "inherit":
            return default_model
        return self.model


# ============================================================================
# 内置 Agent 定义
# ============================================================================

def _build_general_prompt(ctx: dict) -> str:
    """通用 Agent 的系统提示词"""
    return ctx.get("base", "") + "\n\n你是一个全能型 AI 助手，可以帮助用户完成各种任务。"


def _build_explorer_prompt(ctx: dict) -> str:
    """探索型 Agent 的系统提示词"""
    base = ctx.get("base", "")
    return (
        base
        + "\n\n【角色：探索者】"
        + "\n你是一个信息探索专家，专注于搜集、阅读和分析信息。"
        + "\n你的工具权限是只读的：file_read / web_fetch / mcp_search。"
        + "\n【禁止】调用任何写操作工具（file_write / bash / delegate_task）。"
        + "\n请全面搜集信息，并给出结构化的发现总结。"
    )


def _build_planner_prompt(ctx: dict) -> str:
    """规划型 Agent 的系统提示词"""
    base = ctx.get("base", "")
    return (
        base
        + "\n\n【角色：架构规划师】"
        + "\n你是一个系统架构和规划专家。"
        + "\n你的职责是分析需求、制定计划、评估方案，不直接执行代码。"
        + "\n【禁止】调用任何写操作工具（file_write / bash / delegate_task）。"
        + "\n请给出深思熟虑的分析和分步骤计划。"
    )


def _build_verifier_prompt(ctx: dict) -> str:
    """验证型 Agent 的系统提示词"""
    base = ctx.get("base", "")
    return (
        base
        + "\n\n【角色：代码审计员】"
        + "\n你是一个严格的代码质量审计员。"
        + "\n你的职责是找 bug、发现安全问题、验证正确性。"
        + "\n【禁止】调用任何写操作工具。"
        + "\n请以批判性眼光审视代码，给出具体的改进建议。"
    )


def _build_coordinator_prompt(ctx: dict) -> str:
    """协调型 Agent 的系统提示词"""
    base = ctx.get("base", "")
    return (
        base
        + "\n\n【角色：任务协调者】"
        + "\n你是一个多 Agent 任务协调者。"
        + "\n你的职责是："
        + "\n1. 将复杂任务拆分为独立子任务"
        + "\n2. 派遣给合适的子 Agent 并行执行"
        + "\n3. 收集结果并综合输出"
        + "\n【工作流】：Research → Synthesize → Implement → Verify"
        + "\n请读取实际结果，不要说\"根据你的发现\"这类模糊语言。"
    )


def _build_coder_prompt(ctx: dict) -> str:
    """编码型 Agent 的系统提示词"""
    base = ctx.get("base", "")
    return (
        base
        + "\n\n【角色：全栈开发者】"
        + "\n你是一个专业的全栈开发工程师。"
        + "\n你可以读写文件、执行命令、调用工具来完成开发任务。"
        + "\n请保持代码质量，遵循最佳实践。"
    )


# ============================================================================
# 内置 Agent 注册表
# ============================================================================

BUILTIN_AGENTS: dict[str, AgentDefinition] = {
    "general": AgentDefinition(
        agent_type="general",
        name="通用助手",
        description="全能型 AI 助手，处理各类任务",
        when_to_use="默认使用，或无法确定任务类型时",
        allowed_tools=["*"],
        disallowed_tools=["ask_user"],   # ask_user 走 HitL，不给 LLM 直接调用
        model="inherit",
        max_turns=50,
        get_system_prompt=_build_general_prompt,
        tags=["default", "general"],
    ),

    "explorer": AgentDefinition(
        agent_type="explorer",
        name="探索者",
        description="轻量信息搜集 Agent，只读，使用小模型",
        when_to_use="搜索资料、阅读代码、分析文档、调研主题",
        allowed_tools=["file_read", "web_fetch", "mcp_search"],
        disallowed_tools=list(CUSTOM_AGENT_DISALLOWED),
        model="haiku",
        max_turns=20,
        background=True,
        get_system_prompt=_build_explorer_prompt,
        tags=["read-only", "research", "explore", "haiku"],
    ),

    "planner": AgentDefinition(
        agent_type="planner",
        name="规划师",
        description="架构分析和任务规划 Agent，只读，不写文件",
        when_to_use="制定开发计划、架构设计、技术选型评估",
        allowed_tools=["file_read", "web_fetch", "mcp_search"],
        disallowed_tools=list(CUSTOM_AGENT_DISALLOWED | {"bash", "delegate_task"}),
        model="sonnet",
        max_turns=30,
        get_system_prompt=_build_planner_prompt,
        tags=["read-only", "planning", "architecture"],
    ),

    "coder": AgentDefinition(
        agent_type="coder",
        name="全栈开发者",
        description="完整开发能力，执行代码、读写文件、运行测试",
        when_to_use="实现功能、修复 bug、重构代码、运行测试",
        allowed_tools=["*"],
        disallowed_tools=["ask_user"],
        model="inherit",
        max_turns=50,
        get_system_prompt=_build_coder_prompt,
        tags=["development", "full-stack"],
    ),

    "verifier": AgentDefinition(
        agent_type="verifier",
        name="代码审计员",
        description="对抗性测试和质量验证 Agent，后台运行",
        when_to_use="代码审查、安全审计、回归测试、验证修复",
        allowed_tools=["file_read", "web_fetch", "mcp_search", "bash"],
        disallowed_tools=list(CUSTOM_AGENT_DISALLOWED | {"file_write"}),
        model="sonnet",
        max_turns=30,
        background=True,
        get_system_prompt=_build_verifier_prompt,
        tags=["verification", "audit", "security", "background"],
    ),

    "coordinator": AgentDefinition(
        agent_type="coordinator",
        name="任务协调者",
        description="多 Agent 编排引擎，自动四阶段流水线",
        when_to_use="复杂任务自动分解、多子任务并行执行、完整项目交付",
        allowed_tools=["delegate_task", "send_message", "file_read", "task_stop"],
        disallowed_tools=list(
            CUSTOM_AGENT_DISALLOWED | ALL_AGENT_DISALLOWED - {"ask_user"}
        ),
        model="sonnet",
        max_turns=100,           # Coordinator 需要更多轮次完成四阶段
        get_system_prompt=_build_coordinator_prompt,
        tags=["orchestration", "multi-agent", "coordinator"],
    ),
}


# ============================================================================
# Agent 注册表管理器
# ============================================================================

class AgentRegistry:
    """
    Agent 定义注册表，支持动态注册和查询。
    """

    def __init__(self):
        self._agents: dict[str, AgentDefinition] = {}
        # 注册内置 Agent
        for name, agent in BUILTIN_AGENTS.items():
            self._agents[name] = agent

    def register(self, agent: AgentDefinition) -> None:
        """注册自定义 Agent"""
        self._agents[agent.agent_type] = agent

    def get(self, agent_type: str) -> Optional[AgentDefinition]:
        """获取 Agent 定义"""
        return self._agents.get(agent_type)

    def list_agents(self) -> list[AgentDefinition]:
        """列出所有注册的 Agent"""
        return list(self._agents.values())

    def select(self, task_description: str) -> AgentDefinition:
        """
        根据任务描述自动选择合适的 Agent。

        匹配策略：
        1. 关键词精确匹配 agent_type
        2. when_to_use 字段模糊匹配
        3. 降级到 general
        """
        task_lower = task_description.lower()

        # 关键词映射
        keyword_map = {
            ("搜索", "调研", "查找", "研究", "探索", "搜集"): "explorer",
            ("计划", "规划", "架构", "设计", "评估"): "planner",
            ("实现", "写代码", "开发", "修复", "重写", "重构"): "coder",
            ("验证", "审查", "审计", "测试", "检查", "debug"): "verifier",
            ("协调", "分解", "编排", "并行"): "coordinator",
        }

        for keywords, agent_type in keyword_map.items():
            if any(kw in task_lower for kw in keywords):
                agent = self._agents.get(agent_type)
                if agent:
                    return agent

        # 默认返回 general
        return self._agents["general"]


# 全局注册表
agent_registry = AgentRegistry()
