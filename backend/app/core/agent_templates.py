"""
Agent 模板系统 — 可配置的 Agent 定义
支持从 JSON/YAML 加载/保存 Agent 模板
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from app.config import settings


class AgentRole(Enum):
    """Agent 角色类型"""
    RESEARCHER = "researcher"      # 研究员
    PLANNER = "planner"            # 规划师
    CODER = "coder"               # 开发者
    VERIFIER = "verifier"         # 审计员
    ORCHESTRATOR = "orchestrator" # 协调器


@dataclass
class AgentTemplate:
    """Agent 模板定义"""
    id: str
    name: str
    display_name: str
    description: str
    role: str  # AgentRole.value
    system_prompt: str
    blocked_tools: list[str]  # 禁止调用的工具
    allowed_tools: list[str]  # 允许的工具（空=全部）
    max_iterations: int = 8
    temperature: float = 0.7
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


# ===============================
# 内置模板
# ===============================

BUILTIN_TEMPLATES: list[AgentTemplate] = [
    AgentTemplate(
        id="builtin_explorer",
        name="explorer",
        display_name="探索研究员",
        description="广泛搜集信息，支持文件、网页搜索、代码分析",
        role=AgentRole.RESEARCHER.value,
        system_prompt="""你是一个探索研究员。
你的职责是广泛搜集信息，注明来源。
特点：
- 善于搜索和分析文件内容
- 能够抓取和解析网页
- 注重信息的准确性和来源
- 提供结构化的研究发现""",
        blocked_tools=[],
        allowed_tools=["file_read", "web_search", "web_fetch", "mcp_search"],
        max_iterations=10,
    ),
    AgentTemplate(
        id="builtin_planner",
        name="planner",
        display_name="架构规划师",
        description="分析需求，制定详细可行的分步骤计划",
        role=AgentRole.PLANNER.value,
        system_prompt="""你是一个架构规划师。
你的职责是分析发现并制定详细可行的分步骤计划。
特点：
- 善于拆解复杂问题
- 提供清晰的执行步骤
- 预估风险和资源需求
- 制定验收标准""",
        blocked_tools=["file_write", "bash"],
        allowed_tools=[],
        max_iterations=5,
    ),
    AgentTemplate(
        id="builtin_coder",
        name="coder",
        display_name="全栈开发者",
        description="按计划执行开发任务，输出代码和修改记录",
        role=AgentRole.CODER.value,
        system_prompt="""你是一个全栈开发者。
你的职责是按计划执行具体开发任务。
特点：
- 编写高质量代码
- 遵循项目规范
- 注重代码可维护性
- 输出修改的文件列表""",
        blocked_tools=[],
        allowed_tools=["file_read", "file_write", "bash", "delegate_task"],
        max_iterations=15,
    ),
    AgentTemplate(
        id="builtin_verifier",
        name="verifier",
        display_name="代码审计员",
        description="验证代码正确性、安全隐患和测试覆盖率",
        role=AgentRole.VERIFIER.value,
        system_prompt="""你是一个代码审计员。
你的职责是验证代码正确性、安全隐患和测试覆盖率。
特点：
- 善于发现潜在 bug
- 关注安全漏洞
- 评估测试覆盖
- 提供改进建议""",
        blocked_tools=["file_write", "bash"],
        allowed_tools=["file_read", "web_search", "web_fetch"],
        max_iterations=8,
    ),
    AgentTemplate(
        id="builtin_assistant",
        name="assistant",
        display_name="AI 助手",
        description="通用对话助手，支持文件操作和简单任务",
        role=AgentRole.ORCHESTRATOR.value,
        system_prompt="""你是一个友好的 AI 助手。
你的职责是帮助用户完成各种任务。
特点：
- 清晰简洁地回答问题
- 主动询问需求
- 诚实告知局限性
- 提供有用的建议""",
        blocked_tools=[],
        allowed_tools=[],
        max_iterations=6,
    ),
]


# ===============================
# 模板存储
# ===============================

class TemplateStore:
    """Agent 模板存储（支持内置 + 自定义）"""

    def __init__(self):
        self._templates: dict[str, AgentTemplate] = {}
        self._load_builtins()
        self._load_custom()

    def _load_builtins(self):
        """加载内置模板"""
        for t in BUILTIN_TEMPLATES:
            self._templates[t.id] = t

    def _load_custom(self):
        """从文件加载自定义模板"""
        templates_path = self._get_templates_path()
        if templates_path.exists():
            try:
                data = json.loads(templates_path.read_text(encoding="utf-8"))
                for t_data in data.get("templates", []):
                    t = AgentTemplate(**t_data)
                    self._templates[t.id] = t
            except Exception:
                pass

    def _get_templates_path(self) -> Path:
        path = settings.PROJECT_ROOT / ".omniagent" / "agent_templates.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def _save_custom(self):
        """保存自定义模板到文件"""
        custom = [t for t in self._templates.values() if not t.id.startswith("builtin_")]
        templates_path = self._get_templates_path()
        templates_path.write_text(
            json.dumps({"templates": [t.__dict__ for t in custom]}, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

    def list(self) -> list[dict]:
        """列出所有模板"""
        return [
            {
                "id": t.id,
                "name": t.name,
                "display_name": t.display_name,
                "description": t.description,
                "role": t.role,
                "blocked_tools": t.blocked_tools,
                "allowed_tools": t.allowed_tools,
                "max_iterations": t.max_iterations,
                "is_builtin": t.id.startswith("builtin_"),
            }
            for t in self._templates.values()
        ]

    def get(self, name: str) -> Optional[AgentTemplate]:
        """按 name 获取模板"""
        for t in self._templates.values():
            if t.name == name:
                return t
        return None

    def get_by_id(self, template_id: str) -> Optional[AgentTemplate]:
        """按 id 获取模板"""
        return self._templates.get(template_id)

    def create(self, template: AgentTemplate) -> AgentTemplate:
        """创建自定义模板"""
        template.id = "custom_" + uuid.uuid4().hex[:8]
        template.created_at = datetime.now().isoformat()
        self._templates[template.id] = template
        self._save_custom()
        return template

    def update(self, template_id: str, updates: dict) -> Optional[AgentTemplate]:
        """更新模板"""
        if template_id.startswith("builtin_"):
            return None  # 内置模板不可修改

        template = self._templates.get(template_id)
        if not template:
            return None

        for key, value in updates.items():
            if hasattr(template, key):
                setattr(template, key, value)

        self._save_custom()
        return template

    def delete(self, template_id: str) -> bool:
        """删除模板"""
        if template_id.startswith("builtin_"):
            return False

        if template_id in self._templates:
            del self._templates[template_id]
            self._save_custom()
            return True
        return False


# 全局单例
template_store = TemplateStore()
