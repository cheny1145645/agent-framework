"""
定时任务调度器
支持 RRULE 规则和一次性任务
"""

import asyncio
from datetime import datetime, timedelta
from typing import Optional, Callable, Union
from dataclasses import dataclass, field
from loguru import logger

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.date import DateTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.executors.pool import ThreadPoolExecutor
    APSCHEDULER_AVAILABLE = True
except ImportError:
    APSCHEDULER_AVAILABLE = False
    logger.warning("APScheduler 未安装，定时任务功能不可用")


@dataclass
class ScheduledTask:
    """定时任务定义"""
    id: str
    name: str
    description: str = ""
    task_type: str = "recurring"  # "recurring" | "once" | "interval"
    # RRULE 或 Cron 表达式
    rrule: str = None
    cron_expr: str = None
    # 间隔（秒）
    interval_seconds: int = None
    # 一次性任务触发时间
    run_at: datetime = None
    # 任务配置
    action_type: str = "agent_chat"  # "agent_chat" | "webhook" | "function"
    action_config: dict = field(default_factory=dict)
    # 状态
    enabled: bool = True
    last_run: datetime = None
    next_run: datetime = None
    run_count: int = 0
    created_at: datetime = field(default_factory=datetime.now)


class TaskScheduler:
    """
    定时任务调度器

    支持：
    - Cron 表达式（分 时 日 月 周）
    - iCalendar RRULE
    - 间隔执行
    - 一次性任务
    """

    def __init__(self):
        if not APSCHEDULER_AVAILABLE:
            logger.warning("APScheduler 不可用")
            self._scheduler = None
            return

        # 配置线程池：默认10个线程不够用
        executors = {
            "default": ThreadPoolExecutor(50),
        }
        job_defaults = {
            "coalesce": False,
            "max_instances": 3,
        }
        self._scheduler = AsyncIOScheduler(
            timezone="Asia/Shanghai",
            executors=executors,
            job_defaults=job_defaults,
        )
        self._tasks: dict[str, ScheduledTask] = {}
        self._job_map: dict[str, str] = {}  # job_id -> task_id
        self._running = False

    def add_cron_task(
        self,
        task_id: str,
        name: str,
        cron_expr: str,
        action_type: str,
        action_config: dict,
        description: str = ""
    ) -> ScheduledTask:
        """
        添加 Cron 任务

        cron_expr: "30 8 * * *" = 每天 8:30
                   "0 */6 * * *" = 每 6 小时
        """
        if not APSCHEDULER_AVAILABLE:
            raise RuntimeError("APScheduler 不可用")

        task = ScheduledTask(
            id=task_id,
            name=name,
            description=description,
            task_type="recurring",
            cron_expr=cron_expr,
            action_type=action_type,
            action_config=action_config,
        )
        self._tasks[task_id] = task

        # 解析 cron 表达式
        parts = cron_expr.split()
        if len(parts) >= 5:
            trigger = CronTrigger(
                minute=parts[0],
                hour=parts[1],
                day=parts[2],
                month=parts[3],
                day_of_week=parts[4],
            )
            job = self._scheduler.add_job(
                self._execute_task,
                trigger,
                args=[task_id],
                id=task_id,
                replace_existing=True,
            )
            self._job_map[job.id] = task_id
            task.next_run = getattr(job, "next_run_time", None)
            logger.info(f"添加 Cron 任务: {name} ({cron_expr})")

        return task

    def add_interval_task(
        self,
        task_id: str,
        name: str,
        interval_seconds: int,
        action_type: str,
        action_config: dict,
        description: str = ""
    ) -> ScheduledTask:
        """添加间隔任务"""
        if not APSCHEDULER_AVAILABLE:
            raise RuntimeError("APScheduler 不可用")

        task = ScheduledTask(
            id=task_id,
            name=name,
            description=description,
            task_type="interval",
            interval_seconds=interval_seconds,
            action_type=action_type,
            action_config=action_config,
        )
        self._tasks[task_id] = task

        trigger = IntervalTrigger(seconds=interval_seconds)
        job = self._scheduler.add_job(
            self._execute_task,
            trigger,
            args=[task_id],
            id=task_id,
            replace_existing=True,
        )
        self._job_map[job.id] = task_id
        task.next_run = getattr(job, "next_run_time", None)
        logger.info(f"添加间隔任务: {name} (每 {interval_seconds} 秒)")

        return task

    def add_once_task(
        self,
        task_id: str,
        name: str,
        run_at: datetime,
        action_type: str,
        action_config: dict,
        description: str = ""
    ) -> ScheduledTask:
        """添加一次性任务"""
        if not APSCHEDULER_AVAILABLE:
            raise RuntimeError("APScheduler 不可用")

        task = ScheduledTask(
            id=task_id,
            name=name,
            description=description,
            task_type="once",
            run_at=run_at,
            action_type=action_type,
            action_config=action_config,
        )
        self._tasks[task_id] = task

        trigger = DateTrigger(run_date=run_at)
        job = self._scheduler.add_job(
            self._execute_task,
            trigger,
            args=[task_id],
            id=task_id,
            replace_existing=True,
        )
        self._job_map[job.id] = task_id
        task.next_run = run_at
        logger.info(f"添加一次性任务: {name} (运行于 {run_at})")

        return task

    async def _execute_task(self, task_id: str):
        """执行定时任务"""
        task = self._tasks.get(task_id)
        if not task:
            return

        if not task.enabled:
            logger.debug(f"任务已禁用: {task.name}")
            return

        logger.info(f"执行定时任务: {task.name}")
        task.last_run = datetime.now()
        task.run_count += 1

        try:
            if task.action_type == "agent_chat":
                # Agent 聊天任务
                from app.core.agent import AgentCore
                from app.core.memory.short import ShortTermMemory

                core = AgentCore()
                memory = ShortTermMemory()
                message = task.action_config.get("message", "定时任务执行")

                result = await core.chat(message, memory)
                logger.info(f"定时任务完成: {task.name}, 结果: {result.get('content', '')[:100]}")

            elif task.action_type == "webhook":
                # Webhook 任务
                import httpx
                url = task.action_config.get("url")
                method = task.action_config.get("method", "POST")
                async with httpx.AsyncClient() as client:
                    if method == "POST":
                        resp = await client.post(url, timeout=10)
                    else:
                        resp = await client.get(url, timeout=10)
                    logger.info(f"Webhook 请求完成: {url}, 状态: {resp.status_code}")

            elif task.action_type == "function":
                # 自定义函数任务
                func_name = task.action_config.get("function")
                # TODO: 支持动态函数调用
                logger.warning(f"自定义函数任务暂不支持: {func_name}")

        except Exception as e:
            logger.error(f"定时任务执行失败: {task.name}, {e}")

    def run_now(self, task_id: str):
        """立即执行任务（手动触发）"""
        task = self._tasks.get(task_id)
        if not task:
            raise ValueError(f"任务不存在: {task_id}")
        if not self._scheduler:
            raise RuntimeError("APScheduler 不可用")
        # 使用 run_job 立即触发（异步执行）
        self._scheduler.run_job(task_id)
        logger.info(f"手动触发任务: {task.name} ({task_id})")

    def remove_task(self, task_id: str):
        """移除任务"""
        if task_id in self._tasks:
            if self._scheduler:
                self._scheduler.remove_job(task_id)
            # 清理 _job_map
            self._job_map = {k: v for k, v in self._job_map.items() if v != task_id}
            del self._tasks[task_id]
            logger.info(f"移除定时任务: {task_id}")

    def pause_task(self, task_id: str):
        """暂停任务"""
        if task_id in self._tasks:
            self._tasks[task_id].enabled = False
            if self._scheduler:
                self._scheduler.pause_job(task_id)
            logger.info(f"暂停定时任务: {task_id}")

    def resume_task(self, task_id: str):
        """恢复任务"""
        if task_id in self._tasks:
            self._tasks[task_id].enabled = True
            if self._scheduler:
                self._scheduler.resume_job(task_id)
            logger.info(f"恢复定时任务: {task_id}")

    def get_task(self, task_id: str) -> Optional[ScheduledTask]:
        """获取任务"""
        return self._tasks.get(task_id)

    def list_tasks(self) -> list[dict]:
        """列出所有任务"""
        return [
            {
                "id": t.id,
                "name": t.name,
                "description": t.description,
                "type": t.task_type,
                "enabled": t.enabled,
                "last_run": t.last_run.isoformat() if t.last_run else None,
                "next_run": t.next_run.isoformat() if t.next_run else None,
                "run_count": t.run_count,
            }
            for t in self._tasks.values()
        ]

    def start(self):
        """启动调度器"""
        if self._scheduler and not self._running:
            self._scheduler.start()
            self._running = True
            logger.info("任务调度器已启动")

    def shutdown(self):
        """关闭调度器"""
        if self._scheduler and self._running:
            self._scheduler.shutdown()
            self._running = False
            logger.info("任务调度器已关闭")


# 全局调度器
task_scheduler = TaskScheduler()
