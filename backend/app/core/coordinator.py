"""
Coordinator：四阶段自动编排引擎
参考 Claude Code 的 Coordinator Mode 设计。
四阶段：Research → Synthesize → Implement → Verify
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from loguru import logger


class Stage(Enum):
    IDLE = "idle"
    RESEARCH = "research"
    SYNTHESIZE = "synthesize"
    IMPLEMENT = "implement"
    VERIFY = "verify"
    DONE = "done"


@dataclass
class StageResult:
    stage: Stage
    agent_id: str
    output: str
    summary: str
    success: bool
    error: str = ""
    started_at: str = ""
    completed_at: str = ""


@dataclass
class CoordinatorTask:
    id: str
    user_goal: str
    team_name: str
    parent_agent_id: str
    current_stage: Stage = Stage.IDLE
    stage_results: list = field(default_factory=list)
    status: str = "pending"
    final_output: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


def _build_stage_prompt(stage: Stage, user_goal: str) -> str:
    prompts = {
        Stage.RESEARCH: "你是一个探索研究员。请广泛搜集信息（文档、代码、网页），注明来源。\n目标：" + user_goal,
        Stage.SYNTHESIZE: "你是一个架构规划师。请分析发现并制定详细可行的分步骤计划。\n目标：" + user_goal,
        Stage.IMPLEMENT: "你是一个全栈开发者。请按计划执行具体开发任务，输出修改的文件列表和关键结果。\n目标：" + user_goal,
        Stage.VERIFY: "你是一个代码审计员。请验证代码正确性、安全隐患和测试覆盖率。\n目标：" + user_goal,
    }
    return prompts.get(stage, user_goal)


class Coordinator:
    """
    四阶段自动编排引擎。

    用法：
        coord = Coordinator()
        result = await coord.run(
            user_goal="帮我分析这个代码库并找出潜在 bug",
            team_name="my_team",
            parent_agent_id="main",
        )
    """

    def __init__(self):
        self._tasks: dict = {}
        self._mailbox = None  # 延迟导入

    @property
    def mailbox(self):
        if self._mailbox is None:
            from app.core.mailbox import get_mailbox
            self._mailbox = get_mailbox()
        return self._mailbox

    async def run(
        self,
        user_goal: str,
        team_name: str = "default_team",
        parent_agent_id: str = "main",
    ) -> CoordinatorTask:
        """执行四阶段流水线"""
        task = CoordinatorTask(
            id="coord_" + uuid.uuid4().hex[:8],
            user_goal=user_goal,
            team_name=team_name,
            parent_agent_id=parent_agent_id,
            status="running",
        )
        self._tasks[task.id] = task

        # 设置 Agent 上下文
        from app.core.agent_context import set_agent_context, exit_agent_context, AgentContext
        token = set_agent_context(AgentContext(
            agent_id=task.id,
            agent_type="coordinator",
            team_name=team_name,
            role="coordinator",
        ))

        try:
            stages = [
                (Stage.RESEARCH, "explorer"),
                (Stage.SYNTHESIZE, "planner"),
                (Stage.IMPLEMENT, "coder"),
                (Stage.VERIFY, "verifier"),
            ]

            for stage, agent_type in stages:
                task.current_stage = stage
                logger.info(f"[{task.id}] 开始 {stage.value} 阶段")
                sr = await self._run_stage(task, stage, agent_type, user_goal, team_name)
                task.stage_results.append(sr)

            task.current_stage = Stage.DONE
            task.status = "completed"
            task.final_output = self._build_report(task)
            logger.info(f"[{task.id}] 四阶段完成")

            # 通过邮箱通知父 Agent
            from app.core.mailbox import MailMessage
            self.mailbox.write_message(team_name, parent_agent_id, MailMessage(
                from_agent=task.id,
                text=task.final_output,
                summary="Coordinator 四阶段完成",
            ))

        except Exception as e:
            logger.error(f"[{task.id}] 异常: {e}")
            task.status = "failed"
            task.final_output = "Coordinator 执行失败: " + str(e)

        finally:
            exit_agent_context(token)
            self._tasks.pop(task.id, None)

        return task

    async def _run_stage(
        self,
        task: CoordinatorTask,
        stage: Stage,
        agent_type: str,
        user_goal: str,
        team_name: str,
        timeout: float = 120.0,
    ) -> StageResult:
        """执行单个阶段"""
        from app.core.agent import AgentCore
        from app.core.memory.short import ShortTermMemory
        from app.core.agent_types import agent_registry
        from app.core.agent_context import set_agent_context, exit_agent_context, AgentContext

        stage_agent_id = task.id + "_" + stage.value
        sr = StageResult(
            stage=stage,
            agent_id=stage_agent_id,
            output="",
            summary="",
            success=False,
            started_at=datetime.now().isoformat(),
        )

        try:
            core = AgentCore()
            agent_def = agent_registry.get(agent_type)
            if agent_def:
                core.blocked_tools = agent_def.blocked_tools

            memory = ShortTermMemory(system_prompt=_build_stage_prompt(stage, user_goal))

            # 设置子 Agent 上下文
            ctx_token = set_agent_context(AgentContext(
                agent_id=stage_agent_id,
                agent_type=agent_type,
                parent_id=task.id,
                team_name=team_name,
                role=stage.value,
            ))

            try:
                resp = await asyncio.wait_for(
                    core.chat(user_message=user_goal, short_memory=memory),
                    timeout=timeout,
                )
            finally:
                exit_agent_context(ctx_token)

            sr.output = resp.get("content", "")
            sr.summary = (sr.output[:80] + "...") if len(sr.output) > 80 else sr.output
            sr.success = True
            logger.info(f"[{task.id}] {stage.value} 完成，输出 {len(sr.output)} 字符")

        except asyncio.TimeoutError:
            sr.error = f"{stage.value} 超时（>{timeout}s）"
            sr.summary = "[超时]"
            logger.error(f"[{task.id}] {stage.value} 超时")

        except Exception as e:
            sr.error = str(e)
            sr.summary = "[失败] " + str(e)[:50]
            logger.error(f"[{task.id}] {stage.value} 异常: {e}")

        sr.completed_at = datetime.now().isoformat()
        return sr

    def _build_report(self, task: CoordinatorTask) -> str:
        """构建最终报告"""
        lines = [
            "# 任务完成报告",
            "",
            "目标：" + task.user_goal,
            "",
            "## 各阶段结果",
            "",
        ]

        stage_names = {
            Stage.RESEARCH: "Research 研究",
            Stage.SYNTHESIZE: "Synthesize 综合",
            Stage.IMPLEMENT: "Implement 实现",
            Stage.VERIFY: "Verify 验证",
        }

        for sr in task.stage_results:
            icon = "OK" if sr.success else "FAIL"
            lines.append(f"### {icon} {stage_names.get(sr.stage, str(sr.stage))}")
            lines.append(f"摘要：{sr.summary}")
            if sr.error:
                lines.append(f"问题：{sr.error}")
            lines.append("")

        lines += [
            "## 详细输出",
            "",
        ]
        for sr in task.stage_results:
            lines.append(f"### {stage_names.get(sr.stage, str(sr.stage))}")
            lines.append(sr.output[:2000])
            lines.append("---")
            lines.append("")

        return "\n".join(lines)

    def get_task(self, task_id: str) -> CoordinatorTask:
        """查询任务"""
        return self._tasks.get(task_id)

    def list_tasks(self) -> list[CoordinatorTask]:
        """列出活跃任务"""
        return list(self._tasks.values())
