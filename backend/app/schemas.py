from __future__ import annotations

"""
Pydantic Schemas — 请求/响应模型
"""

from datetime import datetime
from typing import Optional, Union
from pydantic import BaseModel


# ======================== Chat ========================

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[Union[int, str]] = None
    stream: bool = False
    use_tools: Optional[bool] = True   # P0-3: 对齐 chat.py 日志引用
    enable_skills: Optional[bool] = False


# ======================== Conversation ========================

class ConversationCreate(BaseModel):
    title: Optional[str] = None


class ConversationResponse(BaseModel):
    id: int
    title: str
    sessionKey: Optional[str] = None  # P0: 前端需要这个字段
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ======================== Skill ========================

class SkillCreate(BaseModel):
    name: str
    title: Optional[str] = ""
    description: Optional[str] = ""
    triggers: Optional[list[str]] = []
    content: str
    version: Optional[str] = "1.0.0"


class SkillResponse(BaseModel):
    id: int
    name: str
    title: Optional[str] = ""
    triggers: Optional[list[str]] = []
    version: Optional[str] = "1.0.0"
    content: Optional[str] = ""
    run_count: Optional[int] = 0
    success_count: Optional[int] = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
