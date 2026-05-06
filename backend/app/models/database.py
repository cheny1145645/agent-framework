from __future__ import annotations

from sqlalchemy import Column, Integer, String, Text, Float, DateTime, JSON, Boolean
from sqlalchemy.ext.asyncio import AsyncAttrs, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from datetime import datetime, timezone


def _utcnow() -> datetime:
    """返回 UTC 时区的当前时间，替代已弃用的 datetime.utcnow()"""
    return datetime.now(timezone.utc)

from app.config import settings


class Base(AsyncAttrs, DeclarativeBase):
    pass


class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True)
    title = Column(String(255), default="新对话")
    # P0: 添加 sessionKey 字段，前端需要用它标识会话
    session_key = Column(String(64), unique=True, default=None)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer)
    role = Column(String(20))  # user / assistant / system
    content = Column(Text)
    tool_calls = Column(JSON, default=None)
    model = Column(String(100), default=None)
    latency_ms = Column(Float, default=None)
    created_at = Column(DateTime, default=_utcnow)


class ToolCall(Base):
    __tablename__ = "tool_calls"
    id = Column(Integer, primary_key=True)
    message_id = Column(Integer)
    tool_name = Column(String(100))
    arguments = Column(JSON)
    result = Column(Text)
    success = Column(Boolean, default=True)
    duration_ms = Column(Float)
    created_at = Column(DateTime, default=_utcnow)


class Skill(Base):
    __tablename__ = "skills"
    id = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True)
    title = Column(String(255))
    triggers = Column(JSON, default=list)
    version = Column(String(20), default="1.0.0")
    content = Column(Text)
    run_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class Task(Base):
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True)
    name = Column(String(255))
    description = Column(Text)
    status = Column(String(20), default="pending")  # pending / running / done / failed
    schedule_type = Column(String(20), default=None)  # once / recurring / cron
    schedule_rule = Column(String(255), default=None)  # RRULE string or cron expression
    scheduled_at = Column(DateTime, default=None)
    last_run = Column(DateTime, default=None)
    next_run = Column(DateTime, default=None)
    result = Column(Text, default=None)
    created_at = Column(DateTime, default=_utcnow)


# 数据库初始化
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,  # 使用前检查连接有效性
    pool_size=5,
    max_overflow=10,
)
async_session = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
