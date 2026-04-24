"""
子 Agent 执行器
支持独立 Agent 并行执行
"""

import asyncio
import uuid
from typing import Optional, AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from loguru import logger

from app.core.agent import AgentCore
from app.core.memory.short import ShortTermMemory
from app.core.scheduler.bus import MessageBus, Message, MessageType, message_bus


class WorkerStatus(Enum):
    """Worker 状态"""
    IDLE = "idle"
    RUNNING = "running"
    WAITING = "waiting"  # 等待消息
    STOPPED = "stopped"


@dataclass
class Task:
    """子 Agent 任务"""
    id: str
    description: str
    parent_agent: str
    priority: int = 0
    status: str = "pending"
    result: Optional[str] = None
    error: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    started_at: str = None
    completed_at: str = None


class SubAgent:
    """
    子 Agent

    特点：
    - 独立上下文，不污染主 Agent
    - 通过消息总线通信
    - 可用不同模型（节省成本）
    """

    def __init__(
        self,
        agent_id: str,
        description: str = "",
        model: str = None,
        max_iterations: int = 10
    ):
        self.agent_id = agent_id
        self.description = description
        self.model = model
        self.max_iterations = max_iterations

        self._core = AgentCore()
        self._short_memory = ShortTermMemory()
        self._status = WorkerStatus.IDLE
        self._current_task: Optional[Task] = None
        self._running = False
        self._task_queue: asyncio.Queue = asyncio.Queue()

        # 注册到消息总线
        message_bus.create_queue(agent_id)
        message_bus.subscribe(agent_id, self._on_message)

    async def _on_message(self, message: Message):
        """处理收到的消息"""
        if message.msg_type == MessageType.TASK:
            await self._task_queue.put((message, message.content))
        elif message.msg_type == MessageType.CANCEL:
            if self._current_task and self._current_task.id == message.content.get("task_id"):
                self._current_task.status = "cancelled"
                self._running = False
                logger.info(f"Agent {self.agent_id} 收到取消指令")

    async def assign_task(self, task: Task):
        """分配任务"""
        self._current_task = task
        await self._task_queue.put((None, {"task": task}))

    async def run(self) -> Task:
        """运行 Agent 主循环"""
        self._running = True
        self._status = WorkerStatus.RUNNING

        logger.info(f"SubAgent {self.agent_id} 启动")

        while self._running:
            try:
                # 等待任务
                context, data = await asyncio.wait_for(
                    self._task_queue.get(),
                    timeout=30.0
                )

                task: Task = data.get("task")
                if task:
                    self._current_task = task
                    task.status = "running"
                    task.started_at = datetime.now().isoformat()

                    # 执行任务
                    try:
                        result = await self._execute_task(task)
                        task.result = result
                        task.status = "completed"
                    except Exception as e:
                        task.error = str(e)
                        task.status = "failed"
                        logger.error(f"SubAgent {self.agent_id} 任务失败: {e}")

                    task.completed_at = datetime.now().isoformat()

                    # 发送结果给父 Agent
                    result_msg = Message(
                        id=str(uuid.uuid4()),
                        msg_type=MessageType.RESULT,
                        sender=self.agent_id,
                        receiver=task.parent_agent,
                        content={
                            "task_id": task.id,
                            "status": task.status,
                            "result": task.result,
                            "error": task.error,
                        },
                        correlation_id=task.id,
                    )
                    await message_bus.publish(result_msg)

            except asyncio.TimeoutError:
                # 空闲时发送心跳
                if self._status == WorkerStatus.RUNNING:
                    self._status = WorkerStatus.IDLE
            except Exception as e:
                logger.error(f"SubAgent {self.agent_id} 错误: {e}")
                self._running = False

        self._status = WorkerStatus.STOPPED
        logger.info(f"SubAgent {self.agent_id} 停止")
        return self._current_task

    async def _execute_task(self, task: Task) -> str:
        """执行任务"""
        iterations = 0
        last_result = ""

        while iterations < self.max_iterations and task.status == "running":
            # 发送进度更新
            progress_msg = Message(
                id=str(uuid.uuid4()),
                msg_type=MessageType.PROGRESS,
                sender=self.agent_id,
                receiver=task.parent_agent,
                content={
                    "task_id": task.id,
                    "iteration": iterations + 1,
                    "message": f"执行中... ({iterations + 1}/{self.max_iterations})",
                },
            )
            await message_bus.publish(progress_msg)

            # 执行一步（blocked_tools=DELEGATE_BLOCKED_TOOLS 防止递归调用 delegate_task）
            from app.core.tools.delegate_tool import DELEGATE_BLOCKED_TOOLS
            result = await self._core.chat(task.description, self._short_memory, blocked_tools=DELEGATE_BLOCKED_TOOLS)

            if result.get("tool_calls"):
                # 有工具调用，追加到记忆
                last_result = result.get("content", "")
            else:
                # 无工具调用，任务完成
                break

            iterations += 1

        return last_result or result.get("content", "")

    def stop(self):
        """停止 Agent"""
        self._running = False

    @property
    def status(self) -> WorkerStatus:
        return self._status

    @property
    def current_task(self) -> Optional[Task]:
        return self._current_task


class WorkerPool:
    """
    Worker 池
    管理多个子 Agent
    """

    def __init__(self, max_workers: int = 5):
        self.max_workers = max_workers
        self._workers: dict[str, SubAgent] = {}
        self._tasks: dict[str, Task] = {}

    async def spawn(self, description: str = "", model: str = None) -> str:
        """创建新的子 Agent"""
        if len(self._workers) >= self.max_workers:
            raise RuntimeError(f"Worker 池已满 (最多 {self.max_workers})")

        agent_id = f"worker_{len(self._workers) + 1}"
        worker = SubAgent(agent_id, description, model)

        self._workers[agent_id] = worker
        asyncio.create_task(worker.run())

        logger.info(f"创建 SubAgent: {agent_id}")
        return agent_id

    async def assign_task(
        self,
        worker_id: str,
        description: str,
        parent_agent: str,
        priority: int = 0
    ) -> Task:
        """分配任务给 Worker"""
        if worker_id not in self._workers:
            raise ValueError(f"Worker 不存在: {worker_id}")

        task = Task(
            id=str(uuid.uuid4()),
            description=description,
            parent_agent=parent_agent,
            priority=priority,
        )
        self._tasks[task.id] = task

        await self._workers[worker_id].assign_task(task)
        return task

    def get_worker(self, worker_id: str) -> Optional[SubAgent]:
        """获取 Worker"""
        return self._workers.get(worker_id)

    def list_workers(self) -> list[dict]:
        """列出所有 Worker"""
        return [
            {
                "id": wid,
                "status": w.status.value,
                "description": w.description,
                "current_task": w.current_task.id if w.current_task else None,
            }
            for wid, w in self._workers.items()
        ]

    def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务状态"""
        return self._tasks.get(task_id)

    async def shutdown(self):
        """关闭所有 Worker"""
        for worker in self._workers.values():
            worker.stop()
        await asyncio.sleep(0.5)
        self._workers.clear()


# 全局 Worker 池
worker_pool = WorkerPool()
