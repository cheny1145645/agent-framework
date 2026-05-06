from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Optional, Union
from datetime import datetime


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[Union[int, str]] = None  # 支持整数或字符串
    stream: bool = True


class ToolCallInfo(BaseModel):
    name: str
    arguments: dict
    result: Optional[str] = None
    success: bool = True
    duration_ms: float = 0


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    tool_calls: list[ToolCallInfo] = []
    model: Optional[str] = None
    latency_ms: Optional[float] = None
    created_at: datetime


class ConversationCreate(BaseModel):
    title: Optional[str] = None


class ConversationResponse(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class SkillCreate(BaseModel):
    name: str
    title: str
    triggers: list[str] = []
    content: str = ""


class SkillResponse(BaseModel):
    id: int
    name: str
    title: str
    triggers: list[str]
    version: str
    content: str
    run_count: int
    success_count: int
    efficiency: float = 0.0
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    name: str
    description: Optional[str] = None
    schedule_type: str = "once"
    schedule_rule: Optional[str] = None
    scheduled_at: Optional[datetime] = None


class TaskResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    status: str
    schedule_type: Optional[str]
    schedule_rule: Optional[str]
    scheduled_at: Optional[datetime]
    last_run: Optional[datetime]
    next_run: Optional[datetime]
    result: Optional[str]
    created_at: datetime
