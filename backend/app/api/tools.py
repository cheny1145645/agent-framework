from __future__ import annotations

"""工具 API"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.core.tools.registry import tool_registry
from app.core.tools import BaseTool

router = APIRouter(prefix="/tools", tags=["tools"])


class ToolInvokeRequest(BaseModel):
    name: str
    arguments: dict = {}


@router.get("")
async def list_tools(category: Optional[str] = None):
    """
    列出所有可用工具
    - 不带参数：返回所有工具
    - category 参数：返回指定类别的工具
    """
    if category:
        categorized = tool_registry.list_tools_by_category()
        if category not in categorized:
            raise HTTPException(status_code=404, detail=f"类别不存在: {category}")
        return {"category": category, "tools": categorized[category]}

    return {"tools": tool_registry.list_tools()}


@router.get("/categories")
async def list_categories():
    """列出所有工具类别"""
    return {"categories": tool_registry.list_tools_by_category()}


@router.get("/category/{category}")
async def list_tools_by_category(category: str):
    """列出指定类别的工具"""
    categorized = tool_registry.list_tools_by_category()
    if category not in categorized:
        raise HTTPException(status_code=404, detail=f"类别不存在: {category}")
    return {"category": category, "tools": categorized[category]}


@router.post("/invoke")
async def invoke_tool(req: ToolInvokeRequest):
    """手动调用指定工具"""
    tool = tool_registry.get(req.name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"工具不存在: {req.name}")

    result = await tool.run(**req.arguments)
    return {
        "name": req.name,
        "arguments": req.arguments,
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2),
    }
