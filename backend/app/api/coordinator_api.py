"""
Coordinator API — 四阶段流水线入口
POST /api/coordinator/run  — 触发 Research→Synthesize→Implement→Verify 流程
GET  /api/coordinator/{task_id}  — 查询任务状态
GET  /api/coordinator/tasks  — 列出活跃任务
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger

from app.core.coordinator import Coordinator, Stage, CoordinatorTask, StageResult

router = APIRouter(prefix="/coordinator", tags=["coordinator"])


class CoordinatorRunRequest(BaseModel):
    """触发四阶段流水线"""
    user_goal: str
    team_name: str = "default_team"
    parent_agent_id: str = "main"


class CoordinatorRunResponse(BaseModel):
    """流水线响应"""
    task_id: str
    status: str
    current_stage: str
    message: str


# 全局 Coordinator 实例
_coord: Optional[Coordinator] = None


def get_coordinator() -> Coordinator:
    global _coord
    if _coord is None:
        _coord = Coordinator()
    return _coord


@router.post("/run", response_model=CoordinatorRunResponse)
async def run_coordinator(req: CoordinatorRunRequest):
    """
    触发四阶段自动编排流水线。

    流程：
    1. Research  — 广泛搜集信息
    2. Synthesize — 分析并制定计划
    3. Implement  — 按计划执行
    4. Verify     — 验证结果

    适用于复杂任务，一次调用自动完成全流程。
    """
    coord = get_coordinator()

    # 创建任务
    task_id = "coord_" + uuid.uuid4().hex[:8]
    logger.info(f"[{task_id}] 启动四阶段流水线: {req.user_goal[:50]}...")

    # 后台执行，不阻塞 HTTP
    async def run_async():
        try:
            task = await coord.run(
                user_goal=req.user_goal,
                team_name=req.team_name,
                parent_agent_id=req.parent_agent_id,
            )
            logger.info(f"[{task.id}] 流水线完成: {task.status}")
            return task
        except Exception as e:
            logger.error(f"[{task_id}] 流水线异常: {e}")
            return None

    # 启动后台任务
    bg_task = asyncio.create_task(run_async())
    # 保存引用防止 GC
    if not hasattr(get_coordinator(), "_bg"):
        get_coordinator()._bg = []
    get_coordinator()._bg.append(bg_task)
    bg_task.add_done_callback(
        lambda t: get_coordinator()._bg.remove(t) if hasattr(get_coordinator(), "_bg") and t in get_coordinator()._bg else None
    )

    return CoordinatorRunResponse(
        task_id=task_id,
        status="running",
        current_stage="research",
        message=f"流水线已启动，Task ID: {task_id}，可查询进度",
    )


@router.get("/tasks")
async def list_tasks():
    """列出所有活跃任务"""
    coord = get_coordinator()
    tasks = coord.list_tasks()
    return {
        "count": len(tasks),
        "tasks": [
            {
                "id": t.id,
                "status": t.status,
                "current_stage": t.current_stage.value if hasattr(t.current_stage, "value") else str(t.current_stage),
                "user_goal": t.user_goal[:80] + "..." if len(t.user_goal) > 80 else t.user_goal,
                "created_at": t.created_at,
            }
            for t in tasks
        ],
    }


@router.get("/{task_id}")
async def get_task(task_id: str):
    """查询指定任务的详细状态和输出"""
    coord = get_coordinator()
    task = coord.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 不存在或已完成")

    stage_results = []
    for sr in task.stage_results:
        stage_results.append({
            "stage": sr.stage.value if hasattr(sr.stage, "value") else str(sr.stage),
            "agent_id": sr.agent_id,
            "success": sr.success,
            "summary": sr.summary,
            "error": sr.error or None,
            "started_at": sr.started_at,
            "completed_at": sr.completed_at,
        })

    return {
        "id": task.id,
        "status": task.status,
        "current_stage": task.current_stage.value if hasattr(task.current_stage, "value") else str(task.current_stage),
        "user_goal": task.user_goal,
        "stage_results": stage_results,
        "final_output": task.final_output[:500] + "..." if len(task.final_output or "") > 500 else task.final_output,
        "created_at": task.created_at,
    }
