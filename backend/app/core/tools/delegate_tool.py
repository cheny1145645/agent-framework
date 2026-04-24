"""
delegate_task 工具
让主 Agent 能将子任务委派给子 Agent 并行执行。

设计参考 Hermes Agent 的 delegate_tool.py：
- 创建一个独立的子 Agent（独立上下文，不污染主 Agent）
- 子 Agent 通过 WorkerPool 管理，最多并发 MAX_CONCURRENT 个
- 子 Agent 执行完毕后返回结果给主 Agent
- BLOCKED_TOOLS 防止子 Agent 递归委派

安全限制：
- 子 Agent 不能调用 delegate_task（防递归）
- 子 Agent 不能调用 file_write（防止意外修改文件）
- 最大执行时间 120 秒
"""

from __future__ import annotations

import asyncio
import uuid
from loguru import logger

from app.core.tools import BaseTool, ToolResult

# 子 Agent 不允许调用的工具（防递归/防误操作）
DELEGATE_BLOCKED_TOOLS = {"delegate_task", "file_write"}

# 最大并发子 Agent 数（参考 Hermes：3）
MAX_CONCURRENT = 3

# 超时（秒）
DELEGATE_TIMEOUT = 120


class DelegateTaskTool(BaseTool):
    """
    delegate_task：将子任务委派给子 Agent 执行

    主 Agent 可以用这个工具将复杂任务拆分成独立子任务，
    每个子任务由一个独立的子 Agent 执行，不共享上下文。

    适用场景：
    - 并行搜索多个主题："搜索A" + "搜索B" 同时进行
    - 隔离执行危险操作：文件分析在独立沙箱中进行
    - 大任务拆分："调研 X，Y，Z 三个方面"
    """

    name = "delegate_task"
    description = (
        "将子任务委派给独立的子 Agent 执行。"
        "适用于需要并行处理的独立子任务，或需要与主对话隔离的任务。"
        "子 Agent 有独立的上下文，执行完成后返回结果。"
        "注意：子 Agent 不能再次使用 delegate_task，最多执行 120 秒。"
    )
    parameters = {
        "task_description": {
            "type": "string",
            "description": "子任务的详细描述，子 Agent 会根据此描述执行任务",
        },
        "agent_name": {
            "type": "string",
            "description": "（可选）子 Agent 的名称，用于标识，如 'searcher_1'",
        },
    }

    async def execute(self, task_description: str, agent_name: str = "") -> ToolResult:
        """创建子 Agent 并等待任务完成"""
        try:
            from app.core.scheduler.worker import WorkerPool, SubAgent, Task
            from app.core.memory.short import ShortTermMemory

            # 检查并发数限制
            pool = _get_global_pool()
            active = sum(
                1 for w in pool._workers.values()
                if w.status.value == "running"
            )
            if active >= MAX_CONCURRENT:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"子 Agent 并发数已达上限 ({MAX_CONCURRENT})，请稍后再试",
                )

            # 生成唯一 agent_id
            agent_id = f"sub_{agent_name or 'worker'}_{str(uuid.uuid4())[:6]}"

            logger.info(f"委派任务给子 Agent [{agent_id}]: {task_description[:80]}...")

            # 创建子 Agent（有受限工具集）
            sub_agent = _SubAgentRestricted(
                agent_id=agent_id,
                description=agent_name or "子任务执行器",
                max_iterations=8,
            )
            pool._workers[agent_id] = sub_agent

            # 创建任务
            task = Task(
                id=str(uuid.uuid4()),
                description=task_description,
                parent_agent="main",
                priority=0,
            )

            # 启动子 Agent（不等待 run()，直接执行任务）
            try:
                result_text = await asyncio.wait_for(
                    sub_agent._execute_task(task),
                    timeout=DELEGATE_TIMEOUT,
                )
            except asyncio.TimeoutError:
                return ToolResult(
                    success=False,
                    output="",
                    error=f"子 Agent [{agent_id}] 执行超时（>{DELEGATE_TIMEOUT}s）",
                )
            finally:
                # 清理子 Agent
                if agent_id in pool._workers:
                    del pool._workers[agent_id]

            logger.info(f"子 Agent [{agent_id}] 完成，结果长度: {len(result_text)}")

            return ToolResult(
                success=True,
                output=f"[子Agent {agent_id} 结果]\n{result_text}",
            )

        except Exception as e:
            logger.error(f"delegate_task 执行失败: {e}")
            return ToolResult(
                success=False,
                output="",
                error=f"委派任务失败: {e}",
            )


class _SubAgentRestricted:
    """
    受限子 Agent，禁止调用 DELEGATE_BLOCKED_TOOLS 中的工具。
    直接继承 AgentCore 逻辑，但在工具注册表中屏蔽被禁工具。
    """

    def __init__(self, agent_id: str, description: str = "", max_iterations: int = 8):
        self.agent_id = agent_id
        self.description = description
        self.max_iterations = max_iterations
        self.status = _StatusHolder()

        from app.core.agent import AgentCore
        from app.core.memory.short import ShortTermMemory

        self._core = AgentCore()
        self._short_memory = ShortTermMemory()

    async def _execute_task(self, task) -> str:
        """执行任务，最多 max_iterations 轮

        C-1 修复：传入 blocked_tools=DELEGATE_BLOCKED_TOOLS，
        子 Agent 将无法调用 delegate_task 和 file_write
        """
        task.status = "running"
        iterations = 0
        last_result = ""

        while iterations < self.max_iterations and task.status == "running":
            # 透传 blocked_tools，防递归和误操作
            result = await self._core.chat(
                task.description,
                self._short_memory,
                blocked_tools=DELEGATE_BLOCKED_TOOLS,
            )
            last_result = result.get("content", "")

            # 如果没有工具调用，认为任务完成
            if not result.get("tool_calls"):
                break

            iterations += 1

        task.status = "completed"
        return last_result


class _StatusHolder:
    """简单的状态对象，让 WorkerPool.list_workers() 不报错"""
    def __init__(self):
        self.value = "running"


# 全局复用 Worker Pool
_global_pool = None


def _get_global_pool():
    global _global_pool
    if _global_pool is None:
        from app.core.scheduler.worker import WorkerPool
        _global_pool = WorkerPool(max_workers=MAX_CONCURRENT)
    return _global_pool
