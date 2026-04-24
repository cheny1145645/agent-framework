"""
消息总线
支持子 Agent 之间的异步消息传递
"""

import asyncio
from typing import Callable, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from loguru import logger


class MessageType(Enum):
    """消息类型"""
    TASK = "task"           # 任务分配
    RESULT = "result"       # 结果返回
    PROGRESS = "progress"    # 进度更新
    ERROR = "error"         # 错误信息
    CANCEL = "cancel"       # 取消任务
    HEARTBEAT = "heartbeat" # 心跳


@dataclass
class Message:
    """消息结构"""
    id: str
    msg_type: MessageType
    sender: str
    receiver: str  # "*" 表示广播
    content: dict
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    correlation_id: str = ""  # 关联消息 ID（用于请求-响应配对）


class MessageBus:
    """
    消息总线
    支持发布-订阅模式的消息传递
    """

    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = {}  # topic -> [callbacks]
        self._queues: dict[str, asyncio.Queue] = {}  # agent_id -> message queue
        self._messages: list[Message] = []  # 消息历史
        self._max_history = 1000

    def subscribe(self, agent_id: str, callback: Callable[[Message], None]):
        """订阅消息"""
        if agent_id not in self._subscribers:
            self._subscribers[agent_id] = []
        self._subscribers[agent_id].append(callback)
        logger.debug(f"Agent {agent_id} 订阅消息")

    def unsubscribe(self, agent_id: str):
        """取消订阅"""
        if agent_id in self._subscribers:
            del self._subscribers[agent_id]
            logger.debug(f"Agent {agent_id} 取消订阅")

    async def publish(self, message: Message):
        """发布消息"""
        self._messages.append(message)
        if len(self._messages) > self._max_history:
            self._messages = self._messages[-self._max_history:]

        # 广播给订阅者
        if message.receiver == "*":
            for agent_id, callbacks in self._subscribers.items():
                for callback in callbacks:
                    try:
                        if asyncio.iscoroutinefunction(callback):
                            await callback(message)
                        else:
                            callback(message)
                    except Exception as e:
                        logger.error(f"消息回调错误: {e}")
        else:
            # 单播
            if message.receiver in self._subscribers:
                for callback in self._subscribers[message.receiver]:
                    try:
                        if asyncio.iscoroutinefunction(callback):
                            await callback(message)
                        else:
                            callback(message)
                    except Exception as e:
                        logger.error(f"消息回调错误: {e}")

    def create_queue(self, agent_id: str) -> asyncio.Queue:
        """为 Agent 创建专用队列"""
        if agent_id not in self._queues:
            self._queues[agent_id] = asyncio.Queue()
        return self._queues[agent_id]

    def get_queue(self, agent_id: str) -> Optional[asyncio.Queue]:
        """获取 Agent 的队列"""
        return self._queues.get(agent_id)

    async def send_to_queue(self, agent_id: str, message: Message, timeout: float = 60.0):
        """发送消息到 Agent 队列"""
        queue = self.get_queue(agent_id)
        if queue:
            try:
                await asyncio.wait_for(queue.put(message), timeout=timeout)
            except asyncio.TimeoutError:
                logger.error(f"消息队列超时: {agent_id}")
        else:
            logger.warning(f"Agent 队列不存在: {agent_id}")

    async def receive_from_queue(self, agent_id: str, timeout: float = 60.0) -> Optional[Message]:
        """从 Agent 队列接收消息"""
        queue = self.get_queue(agent_id)
        if queue:
            try:
                return await asyncio.wait_for(queue.get(), timeout=timeout)
            except asyncio.TimeoutError:
                return None
        return None

    def get_history(self, agent_id: str = None, limit: int = 100) -> list[Message]:
        """获取消息历史"""
        if agent_id:
            return [m for m in self._messages[-limit:]
                    if m.sender == agent_id or m.receiver == agent_id or m.receiver == "*"][-limit:]
        return self._messages[-limit:]

    def clear_history(self):
        """清空消息历史"""
        self._messages.clear()


# 全局消息总线
message_bus = MessageBus()
