"""
Agent 模板 API
GET  /api/agents          — 列出所有模板
GET  /api/agents/{name}   — 获取指定模板详情
POST /api/agents          — 创建自定义模板
PUT  /api/agents/{id}     — 更新模板
DELETE /api/agents/{id}   — 删除模板
"""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger

from app.core.agent_templates import template_store, AgentTemplate

router = APIRouter(prefix="/agents", tags=["agents"])


class AgentTemplateCreate(BaseModel):
    """创建模板请求"""
    name: str
    display_name: str
    description: str
    role: str
    system_prompt: str
    blocked_tools: list[str] = []
    allowed_tools: list[str] = []
    max_iterations: int = 8
    temperature: float = 0.7


class AgentTemplateUpdate(BaseModel):
    """更新模板请求"""
    display_name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    blocked_tools: Optional[list[str]] = None
    allowed_tools: Optional[list[str]] = None
    max_iterations: Optional[int] = None
    temperature: Optional[float] = None


@router.get("/")
async def list_agents():
    """列出所有 Agent 模板"""
    return {"agents": template_store.list()}


@router.get("/{name}")
async def get_agent(name: str):
    """获取指定模板详情"""
    template = template_store.get(name)
    if not template:
        raise HTTPException(status_code=404, detail=f"模板 '{name}' 不存在")

    return {
        "id": template.id,
        "name": template.name,
        "display_name": template.display_name,
        "description": template.description,
        "role": template.role,
        "system_prompt": template.system_prompt,
        "blocked_tools": template.blocked_tools,
        "allowed_tools": template.allowed_tools,
        "max_iterations": template.max_iterations,
        "temperature": template.temperature,
        "is_builtin": template.id.startswith("builtin_"),
    }


@router.post("/")
async def create_agent(body: AgentTemplateCreate):
    """创建自定义 Agent 模板"""
    template = AgentTemplate(
        id="",  # 将由 store 自动生成
        name=body.name,
        display_name=body.display_name,
        description=body.description,
        role=body.role,
        system_prompt=body.system_prompt,
        blocked_tools=body.blocked_tools,
        allowed_tools=body.allowed_tools,
        max_iterations=body.max_iterations,
        temperature=body.temperature,
    )

    created = template_store.create(template)
    logger.info(f"创建 Agent 模板: {created.name}")

    return {
        "success": True,
        "id": created.id,
        "name": created.name,
        "message": f"模板 '{created.display_name}' 创建成功",
    }


@router.put("/{template_id}")
async def update_agent(template_id: str, body: AgentTemplateUpdate):
    """更新模板（仅限自定义模板）"""
    updates = body.model_dump(exclude_unset=True)
    updated = template_store.update(template_id, updates)

    if not updated:
        raise HTTPException(status_code=404, detail=f"模板 '{template_id}' 不存在或不可修改")

    return {"success": True, "message": f"模板 '{updated.display_name}' 更新成功"}


@router.delete("/{template_id}")
async def delete_agent(template_id: str):
    """删除模板（仅限自定义模板）"""
    success = template_store.delete(template_id)
    if not success:
        raise HTTPException(status_code=404, detail="内置模板不可删除或模板不存在")

    return {"success": True, "message": "模板删除成功"}
