from __future__ import annotations

"""
中期记忆：SQLite 持久化
存储对话历史、工具调用记录、用户偏好
"""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import Conversation, Message, ToolCall, Skill, async_session


def _generate_session_key() -> str:
    """生成随机的 sessionKey"""
    return secrets.token_urlsafe(32)[:48]  # 48字符长度


class MidTermMemory:
    """中期记忆：与 SQLite 数据库交互"""

    # --- Conversation ---
    async def create_conversation(self, title: str = None) -> Conversation:
        async with async_session() as db:
            # P0: 生成 sessionKey
            conv = Conversation(
                title=title or "新对话",
                session_key=_generate_session_key()
            )
            db.add(conv)
            await db.commit()
            await db.refresh(conv)
            return conv

    async def get_conversation(self, conv_id: int) -> Optional[Conversation]:
        async with async_session() as db:
            result = await db.execute(select(Conversation).where(Conversation.id == conv_id))
            return result.scalar_one_or_none()

    async def get_conversation_by_session_key(self, session_key: str) -> Optional[Conversation]:
        """通过 session_key（UUID字符串）查找会话"""
        async with async_session() as db:
            result = await db.execute(
                select(Conversation).where(Conversation.session_key == session_key)
            )
            return result.scalar_one_or_none()

    async def list_conversations(self, limit: int = 50) -> list[Conversation]:
        async with async_session() as db:
            result = await db.execute(
                select(Conversation).order_by(Conversation.updated_at.desc()).limit(limit)
            )
            return list(result.scalars().all())

    async def delete_conversation(self, conv_id: int) -> bool:
        """删除对话及其所有消息"""
        async with async_session() as db:
            # 先删除该对话的所有消息
            await db.execute(
                delete(Message).where(Message.conversation_id == conv_id)
            )
            # 再删除对话本身
            result = await db.execute(
                select(Conversation).where(Conversation.id == conv_id)
            )
            conv = result.scalar_one_or_none()
            if conv:
                await db.delete(conv)
                await db.commit()
                return True
            return False

    async def update_conversation_title(self, conv_id: int, title: str) -> None:
        async with async_session() as db:
            result = await db.execute(select(Conversation).where(Conversation.id == conv_id))
            conv = result.scalar_one_or_none()
            if conv:
                conv.title = title
                conv.updated_at = datetime.now(timezone.utc)
                await db.commit()

    # --- Message ---
    async def save_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        tool_calls: list[dict] = None,
        model: str = None,
        latency_ms: float = None,
    ) -> Message:
        async with async_session() as db:
            msg = Message(
                conversation_id=conversation_id,
                role=role,
                content=content,
                tool_calls=tool_calls or [],
                model=model,
                latency_ms=latency_ms,
            )
            db.add(msg)
            # 更新 conversation 时间（同一事务）
            result = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
            conv = result.scalar_one_or_none()
            if conv:
                conv.updated_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(msg)
            return msg

    async def get_conversation_messages(self, conversation_id: int, limit: int = 50) -> list[Message]:
        async with async_session() as db:
            result = await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at.asc())
                .limit(limit)
            )
            return list(result.scalars().all())

    # --- Tool Call ---
    async def save_tool_call(
        self,
        message_id: int,
        tool_name: str,
        arguments: dict,
        result: str,
        success: bool,
        duration_ms: float,
    ) -> ToolCall:
        async with async_session() as db:
            tc = ToolCall(
                message_id=message_id,
                tool_name=tool_name,
                arguments=arguments,
                result=result[:10000],  # 截断超长结果
                success=success,
                duration_ms=duration_ms,
            )
            db.add(tc)
            await db.commit()
            await db.refresh(tc)
            return tc

    # --- Skill ---
    async def save_skill(
        self,
        name: str,
        description: str = "",
        title: str = "",  # 兼容旧接口
        triggers: list[str] = None,
        content: str = "",
        version: str = "1.0.0",
    ) -> Skill:
        if triggers is None:
            triggers = []
        # description 优先，否则用 title
        display_title = description or title
        
        async with async_session() as db:
            result = await db.execute(select(Skill).where(Skill.name == name))
            existing = result.scalar_one_or_none()
            if existing:
                existing.title = display_title
                existing.triggers = triggers
                existing.content = content
                existing.version = version
                existing.updated_at = datetime.now(timezone.utc)
                await db.commit()
                await db.refresh(existing)
                return existing
            else:
                skill = Skill(name=name, title=display_title, triggers=triggers, content=content, version=version)
                db.add(skill)
                await db.commit()
                await db.refresh(skill)
                return skill

    async def get_all_skills(self) -> list[Skill]:
        async with async_session() as db:
            result = await db.execute(select(Skill).order_by(Skill.run_count.desc()))
            return list(result.scalars().all())

    async def increment_skill_stats(self, skill_name: str, success: bool) -> None:
        async with async_session() as db:
            result = await db.execute(select(Skill).where(Skill.name == skill_name))
            skill = result.scalar_one_or_none()
            if skill:
                skill.run_count += 1
                if success:
                    skill.success_count += 1
                await db.commit()

    async def delete_skill(self, skill_id: int) -> None:
        """删除指定 Skill"""
        async with async_session() as db:
            result = await db.execute(select(Skill).where(Skill.id == skill_id))
            skill = result.scalar_one_or_none()
            if skill:
                await db.delete(skill)
                await db.commit()

    # --- Stats ---
    async def get_stats(self) -> dict:
        async with async_session() as db:
            conv_count = await db.scalar(select(func.count(Conversation.id)))
            msg_count = await db.scalar(select(func.count(Message.id)))
            tool_count = await db.scalar(select(func.count(ToolCall.id)))
            skill_count = await db.scalar(select(func.count(Skill.id)))
            return {
                "conversations": conv_count or 0,
                "messages": msg_count or 0,
                "tool_calls": tool_count or 0,
                "skills": skill_count or 0,
            }
