"""
调度器 API
定时任务 + 子 Agent 管理
"""

import asyncio
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from loguru import logger

from app.core.scheduler.cron import task_scheduler, ScheduledTask
from app.core.scheduler.worker import worker_pool
from app.core.scheduler.bus import message_bus, MessageType

router = APIRouter(prefix="/scheduler", tags=["scheduler"])


# ============= 定时任务 API =============

class CronTaskCreate(BaseModel):
    """创建 Cron 任务"""
    name: str
    description: str = ""
    cron_expr: str  # "30 8 * * *" = 每天 8:30
    action_type: str = "agent_chat"
    action_config: dict = {}


class IntervalTaskCreate(BaseModel):
    """创建间隔任务"""
    name: str
    description: str = ""
    interval_seconds: int
    action_type: str = "agent_chat"
    action_config: dict = {}


class OnceTaskCreate(BaseModel):
    """创建一次性任务"""
    name: str
    description: str = ""
    run_at: datetime
    action_type: str = "agent_chat"
    action_config: dict = {}


@router.get("/tasks")
async def list_tasks():
    """列出所有定时任务"""
    return {"tasks": task_scheduler.list_tasks()}


@router.post("/tasks/cron")
async def create_cron_task(body: CronTaskCreate):
    """创建 Cron 任务"""
    try:
        import uuid
        task_id = str(uuid.uuid4())[:8]
        task = task_scheduler.add_cron_task(
            task_id=task_id,
            name=body.name,
            cron_expr=body.cron_expr,
            action_type=body.action_type,
            action_config=body.action_config,
            description=body.description,
        )
        return {"success": True, "task_id": task.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/tasks/interval")
async def create_interval_task(body: IntervalTaskCreate):
    """创建间隔任务"""
    try:
        import uuid
        task_id = str(uuid.uuid4())[:8]
        task = task_scheduler.add_interval_task(
            task_id=task_id,
            name=body.name,
            interval_seconds=body.interval_seconds,
            action_type=body.action_type,
            action_config=body.action_config,
            description=body.description,
        )
        return {"success": True, "task_id": task.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/tasks/once")
async def create_once_task(body: OnceTaskCreate):
    """创建一次性任务"""
    try:
        import uuid
        task_id = str(uuid.uuid4())[:8]
        task = task_scheduler.add_once_task(
            task_id=task_id,
            name=body.name,
            run_at=body.run_at,
            action_type=body.action_type,
            action_config=body.action_config,
            description=body.description,
        )
        return {"success": True, "task_id": task.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """删除定时任务"""
    task_scheduler.remove_task(task_id)
    return {"success": True}


@router.post("/tasks/{task_id}/run")
async def run_task_now(task_id: str):
    """立即触发任务（不等待定时器）"""
    task_scheduler.run_now(task_id)
    return {"success": True, "task_id": task_id}


@router.post("/tasks/{task_id}/pause")
async def pause_task(task_id: str):
    """暂停任务"""
    task_scheduler.pause_task(task_id)
    return {"success": True}


@router.post("/tasks/{task_id}/resume")
async def resume_task(task_id: str):
    """恢复任务"""
    task_scheduler.resume_task(task_id)
    return {"success": True}


# ============= 子 Agent API =============

class SpawnAgentRequest(BaseModel):
    description: str = ""
    model: str = None


class AssignTaskRequest(BaseModel):
    worker_id: str
    description: str
    priority: int = 0


@router.get("/agents")
async def list_agents():
    """列出所有子 Agent"""
    return {"workers": worker_pool.list_workers()}


@router.post("/agents")
async def spawn_agent(body: SpawnAgentRequest):
    """创建新的子 Agent"""
    try:
        agent_id = await worker_pool.spawn(
            description=body.description,
            model=body.model,
        )
        return {"success": True, "agent_id": agent_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/agents/tasks")
async def assign_task(body: AssignTaskRequest):
    """分配任务给子 Agent"""
    try:
        import uuid
        task = await worker_pool.assign_task(
            worker_id=body.worker_id,
            description=body.description,
            parent_agent="main",  # TODO: 动态获取
            priority=body.priority,
        )
        return {"success": True, "task_id": task.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/agents/tasks/{task_id}")
async def get_task_status(task_id: str):
    """获取任务状态"""
    task = worker_pool.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {
        "id": task.id,
        "status": task.status,
        "result": task.result,
        "error": task.error,
        "created_at": task.created_at,
        "started_at": task.started_at,
        "completed_at": task.completed_at,
    }


# ============= 消息总线 API =============

@router.get("/messages")
async def get_messages(limit: int = 100):
    """获取消息历史"""
    return {"messages": [
        {
            "id": m.id,
            "type": m.msg_type.value,
            "sender": m.sender,
            "receiver": m.receiver,
            "timestamp": m.timestamp,
        }
        for m in message_bus.get_history(limit=limit)
    ]}


def start_scheduler():
    """启动调度器（应用启动时调用）"""
    try:
        task_scheduler.start()
        logger.info("任务调度器已启动")
    except Exception as e:
        logger.warning(f"任务调度器启动失败: {e}")


def stop_scheduler():
    """停止调度器（应用关闭时调用）"""
    try:
        task_scheduler.shutdown()
        asyncio.run(worker_pool.shutdown())
        logger.info("调度器已关闭")
    except Exception as e:
        logger.warning(f"调度器关闭失败: {e}")
