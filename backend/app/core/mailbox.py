"""
Mailbox：文件邮箱通信机制
参考 Claude Code 的文件邮箱设计。

设计原理：
- Worker → Leader 的结果汇报用 JSON 文件而非内存队列
- 文件锁保证原子性（多进程安全）
- 天然持久化（进程崩溃不丢消息）
- 可调试（直接用编辑器查看）

消息格式：
  {
    "from": "agent_name",
    "text": "...",
    "timestamp": "ISO8601",
    "read": false,
    "summary": "5-10字摘要（用于 Coordinator 跟踪进度）"
  }
"""

from __future__ import annotations

import json
import os
import time
import asyncio
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime
from loguru import logger


# ============================================================================
# 邮件消息结构
# ============================================================================

@dataclass
class MailMessage:
    """邮件消息结构，对标 Claude Code 的 TeammateMessage"""
    from_agent: str           # 发送者
    text: str                 # 正文
    summary: str = ""         # 5-10 字摘要（用于 Coordinator 跟踪进度）
    read: bool = False        # 是否已读
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: dict = field(default_factory=dict)  # 扩展字段

    def to_dict(self) -> dict:
        return asdict(self)


# ============================================================================
# 文件锁（跨平台兼容）
# ============================================================================

class FileLock:
    """
    简单文件锁，基于 flock 思想（Linux/macOS）。
    Windows 上使用重试退避策略模拟锁行为。
    """

    def __init__(self, path: str, timeout: float = 5.0):
        self.lock_path = f"{path}.lock"
        self.timeout = timeout
        self._acquired = False

    def acquire(self) -> bool:
        """尝试获取锁"""
        start = time.monotonic()
        while time.monotonic() - start < self.timeout:
            try:
                if os.name != "nt":
                    os.mkdir(self.lock_path)
                    self._acquired = True
                    return True
                else:
                    if not os.path.exists(self.lock_path):
                        with open(self.lock_path, "w") as f:
                            f.write("")
                        self._acquired = True
                        return True
            except FileExistsError:
                pass
            except OSError:
                pass
            import random
            time.sleep(random.uniform(0.005, 0.1))
        return False

    def release(self) -> None:
        """释放锁"""
        if self._acquired:
            try:
                if os.name != "nt":
                    os.rmdir(self.lock_path)
                else:
                    if os.path.exists(self.lock_path):
                        os.remove(self.lock_path)
            except Exception:
                pass
            self._acquired = False

    def __enter__(self):
        if not self.acquire():
            raise TimeoutError(f"获取文件锁失败: {self.lock_path}")
        return self

    def __exit__(self, *args):
        self.release()


# ============================================================================
# Mailbox 类
# ============================================================================

class Mailbox:
    """
    文件邮箱：对标 Claude Code 的 ~/.claude/teams/{team}/inboxes/{agent}.json

    设计决策：
    - 不依赖 Redis/MQ，零额外服务依赖
    - JSON 文件持久化，可直接调试
    - 文件锁保证原子性
    - 降级策略：无法写入时打印警告，不阻塞主流程
    """

    def __init__(self, base_dir: Optional[str] = None):
        if base_dir is None:
            base_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "data", "mailboxes"
            )
        self.base_dir = Path(base_dir)
        self._lock_timeout = 5.0

    def _mailbox_path(self, team_name: str, agent_name: str) -> Path:
        """获取指定团队和 Agent 的邮箱文件路径"""
        mailbox_dir = self.base_dir / team_name / "inboxes"
        mailbox_dir.mkdir(parents=True, exist_ok=True)
        return mailbox_dir / f"{agent_name}.json"

    def _read_mailbox(self, path: Path) -> list[dict]:
        """读取邮箱文件"""
        if not path.exists():
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []

    def _write_mailbox(self, path: Path, messages: list[dict]) -> None:
        """写入邮箱文件（原子操作：先写临时文件再 rename）"""
        tmp_path = path.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(messages, f, ensure_ascii=False, indent=2)
        if os.name == "nt":
            if path.exists():
                try:
                    os.remove(path)
                except PermissionError:
                    pass
        os.replace(tmp_path, path)

    def write_message(
        self,
        team_name: str,
        to_agent: str,
        message: MailMessage,
    ) -> bool:
        """
        发送消息到指定 Agent 的邮箱。

        Returns:
            True 表示成功，False 表示失败（降级：不阻塞主流程）
        """
        path = self._mailbox_path(team_name, to_agent)
        lock = FileLock(str(path), timeout=self._lock_timeout)

        try:
            with lock:
                messages = self._read_mailbox(path)
                messages.append(message.to_dict())
                self._write_mailbox(path, messages)
                return True
        except TimeoutError:
            logger.warning(f"Mailbox 锁超时，消息未发送: {team_name}/{to_agent}")
            return False
        except Exception as e:
            logger.warning(f"Mailbox 写入失败: {e}")
            return False

    def read_messages(
        self,
        team_name: str,
        agent_name: str,
        unread_only: bool = False,
    ) -> list[MailMessage]:
        """读取 Agent 的邮箱消息"""
        path = self._mailbox_path(team_name, agent_name)
        lock = FileLock(str(path), timeout=self._lock_timeout)

        try:
            with lock:
                raw = self._read_mailbox(path)
                messages = []
                for m in raw:
                    if unread_only and m.get("read", False):
                        continue
                    messages.append(MailMessage(
                        from_agent=m.get("from", ""),
                        text=m.get("text", ""),
                        summary=m.get("summary", ""),
                        read=m.get("read", False),
                        timestamp=m.get("timestamp", ""),
                        metadata=m.get("metadata", {}),
                    ))
                return messages
        except Exception as e:
            logger.warning(f"Mailbox 读取失败: {e}")
            return []

    def mark_read(
        self,
        team_name: str,
        agent_name: str,
        from_agent: str = "",
    ) -> int:
        """标记消息为已读"""
        path = self._mailbox_path(team_name, agent_name)
        lock = FileLock(str(path), timeout=self._lock_timeout)

        try:
            with lock:
                messages = self._read_mailbox(path)
                count = 0
                for m in messages:
                    if not m.get("read", False):
                        if not from_agent or m.get("from", "") == from_agent:
                            m["read"] = True
                            count += 1
                if count > 0:
                    self._write_mailbox(path, messages)
                return count
        except Exception as e:
            logger.warning(f"Mailbox 标记已读失败: {e}")
            return 0

    def clear_mailbox(self, team_name: str, agent_name: str) -> None:
        """清空指定 Agent 的邮箱"""
        path = self._mailbox_path(team_name, agent_name)
        if path.exists():
            try:
                os.remove(path)
            except Exception:
                pass

    def broadcast(
        self,
        team_name: str,
        agents: list[str],
        message: MailMessage,
    ) -> int:
        """广播消息给所有 Agent"""
        success = 0
        for agent in agents:
            if self.write_message(team_name, agent, message):
                success += 1
        return success


# ============================================================================
# 全局邮箱实例
# ============================================================================

_default_mailbox: Optional[Mailbox] = None


def get_mailbox(base_dir: Optional[str] = None) -> Mailbox:
    """获取全局邮箱实例（延迟初始化）"""
    global _default_mailbox
    if _default_mailbox is None:
        _default_mailbox = Mailbox(base_dir=base_dir)
    return _default_mailbox
