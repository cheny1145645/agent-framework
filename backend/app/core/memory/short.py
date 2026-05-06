from __future__ import annotations

"""
短期记忆：在内存中维护当前会话上下文
自动压缩超长会话，提取摘要保留核心信息
"""

import re
from dataclasses import dataclass, field
from typing import Optional
from app.config import settings


def estimate_tokens(text: str) -> int:
    """估算 token 数量（中英文混合）"""
    # 中文字符约 2 tokens，英文约 0.25 tokens（1 char ≈ 0.25 tokens）
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    other_chars = len(text) - chinese_chars
    return chinese_chars * 2 + other_chars // 4


@dataclass
class Message:
    role: str  # user / assistant / system
    content: str
    tool_calls: list[dict] = field(default_factory=list)
    model: Optional[str] = None
    latency_ms: Optional[float] = None


class ShortTermMemory:
    """短期记忆：在内存中维护会话消息列表"""

    def __init__(self, max_messages: int = None):
        self.max_messages = max_messages or settings.MAX_CONTEXT_MESSAGES
        self.messages: list[Message] = []
        self.system_prompt = (
            "你是一个智能助手 OmniAgent，专注于帮助用户完成任务。\n"
            "【重要】当前运行环境：Windows (PowerShell)\n"
            "【重要】当前工作目录：C:/Users/27567/WorkBuddy/20260423122035\n"
            "你有以下内置工具可用：\n"
            "  - file_read: 读取文件内容\n"
            "  - bash_command: 执行 Shell 命令（Windows PowerShell）\n"
            "  - web_search: 搜索网页获取信息\n"
            "  - web_fetch: 抓取网页内容\n"
            "【Windows 常用命令】：\n"
            "  - 列出桌面文件：dir $env:USERPROFILE\\Desktop\n"
            "  - 列出下载文件：dir $env:USERPROFILE\\Downloads\n"
            "请根据用户需求选择合适的工具完成任务。"
        )

    def add_user(self, content: str) -> None:
        self.messages.append(Message(role="user", content=content))

    def add_assistant(
        self, content: str, tool_calls: list[dict] = None, model: str = None, latency_ms: float = None
    ) -> None:
        self.messages.append(
            Message(
                role="assistant",
                content=content,
                tool_calls=tool_calls or [],
                model=model,
                latency_ms=latency_ms,
            )
        )

    def add_system(self, content: str) -> None:
        self.messages.append(Message(role="system", content=content))

    def get_context(self, max_tokens: int = None) -> list[dict]:
        """获取当前上下文，格式兼容 OpenAI chat API，自动截断超长内容"""
        if not self.messages:
            return []

        max_tokens = max_tokens or settings.MAX_CONTEXT_TOKENS
        system_token_count = estimate_tokens(self.system_prompt)
        available_tokens = max_tokens - system_token_count

        ctx = []
        used_tokens = 0

        for m in self.messages:
            token_count = estimate_tokens(m.content)

            if used_tokens + token_count > available_tokens:
                # 截断内容，保留前 1/3
                truncated_len = len(m.content) // 3
                truncated = m.content[:truncated_len] + f"\n[...截断，原始长度 {len(m.content)} 字符]"
                ctx.append({"role": m.role, "content": truncated})
                used_tokens += estimate_tokens(truncated)
            else:
                ctx.append({"role": m.role, "content": m.content})
                used_tokens += token_count

        return ctx

    def get_messages(self) -> list[Message]:
        return self.messages

    def count(self) -> int:
        return len(self.messages)

    def should_compress(self) -> bool:
        return len(self.messages) >= self.max_messages

    def compress(self) -> str:
        """压缩历史消息，返回摘要"""
        if not self.messages:
            return ""
        # 简单策略：保留首尾消息，中间压缩成摘要
        if len(self.messages) <= 4:
            return ""  # 不需要压缩

        user_msgs = [m.content for m in self.messages if m.role == "user"]

        if user_msgs:
            topic_preview = "、".join(user_msgs[:3])
            summary = f"[早期对话摘要] 共 {len(user_msgs)} 轮对话，用户问了关于 {topic_preview} 等问题。"
        else:
            summary = f"[早期对话摘要] 共 {len(self.messages)} 轮对话。"
        # 保留最近 N 条消息
        keep = 4
        self.messages = self.messages[-keep:]
        self.messages.insert(0, Message(role="system", content=summary))
        return summary

    def clear(self) -> None:
        self.messages.clear()

    def to_dict(self) -> dict:
        return {
            "message_count": len(self.messages),
            "max_messages": self.max_messages,
            "should_compress": self.should_compress(),
            "messages": [
                {
                    "role": m.role,
                    "content": m.content[:100] + "..." if len(m.content) > 100 else m.content,
                    "tool_calls_count": len(m.tool_calls),
                }
                for m in self.messages[-5:]  # 只显示最近5条
            ],
        }
