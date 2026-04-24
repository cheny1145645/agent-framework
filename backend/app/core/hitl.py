"""
HitL Hook：Human-in-the-Loop 权限路由
参考 Claude Code 的权限委托链设计。

核心原则：
- 权限永远终止于人类
- 危险操作挂起，等待确认后再执行
- 不管子 Agent 嵌套多少层，危险操作都路由到 Leader/用户终端

设计：
- HitlHook 在 PRE_TOOL_USE 中拦截危险工具
- HitlManager 管理挂起的确认请求
- 支持 SSE/WebSocket 推送确认请求到前端
"""

from __future__ import annotations

import uuid
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Callable, Awaitable
from loguru import logger

from app.core.hooks import BaseHook, HookEvent, HookContext, hook_system


# ============================================================================
# 危险操作分类
# ============================================================================

class RiskLevel(Enum):
    """风险等级"""
    SAFE = "safe"           # 安全，直接执行
    WARNING = "warning"     # 警告，需要提示
    DANGER = "danger"       # 高危，必须人工确认


RISK_CLASSIFICATION: dict[str, RiskLevel] = {
    "bash": RiskLevel.DANGER,
    "file_write": RiskLevel.WARNING,
    "delegate_task": RiskLevel.WARNING,
    "ask_user": RiskLevel.DANGER,
}


# ============================================================================
# 确认请求结构
# ============================================================================

@dataclass
class ConfirmationRequest:
    """
    挂起的确认请求。
    """
    id: str                        # 唯一请求 ID
    tool_name: str                 # 工具名称
    tool_args: dict               # 工具参数
    risk_level: RiskLevel         # 风险等级
    agent_id: str                 # 发起请求的 Agent ID
    reason: str                   # 为什么要这个操作
    created_at: str               # 创建时间
    timeout_seconds: float = 120.0  # 超时时间
    status: str = "pending"       # pending / approved / denied / timeout
    approved_args: Optional[dict] = None  # 审批时可能修改的参数

    def is_expired(self) -> bool:
        """是否已超时"""
        try:
            created = datetime.fromisoformat(self.created_at)
            elapsed = (datetime.now() - created).total_seconds()
            return elapsed > self.timeout_seconds
        except Exception:
            return True


# ============================================================================
# HitlManager
# ============================================================================

class HitlManager:
    """
    Human-in-the-Loop 管理器。
    管理所有挂起的确认请求，支持 SSE/WebSocket 推送。
    """

    def __init__(self):
        self._pending: dict[str, ConfirmationRequest] = {}
        self._callbacks: dict[
            str, Callable[[ConfirmationRequest], Awaitable[None]]
        ] = {}  # 请求 ID → 回调
        self._locks: dict[str, asyncio.Event] = {}  # 请求 ID → 等待事件

    def create_request(
        self,
        tool_name: str,
        tool_args: dict,
        agent_id: str,
        reason: str = "",
        risk_level: RiskLevel = RiskLevel.WARNING,
        timeout: float = 120.0,
    ) -> ConfirmationRequest:
        """创建确认请求（挂起操作）"""
        req_id = f"hitl_{uuid.uuid4().hex[:12]}"
        req = ConfirmationRequest(
            id=req_id,
            tool_name=tool_name,
            tool_args=tool_args,
            risk_level=risk_level,
            agent_id=agent_id,
            reason=reason,
            created_at=datetime.now().isoformat(),
            timeout_seconds=timeout,
        )
        self._pending[req_id] = req
        self._locks[req_id] = asyncio.Event()

        # 触发通知（给前端 SSE）
        self._notify_callbacks(req)

        logger.info(
            f"HitL 请求挂起 [{req_id}]: {tool_name} "
            f"(agent={agent_id}, risk={risk_level.value})"
        )
        return req

    def approve(self, request_id: str, approved_args: Optional[dict] = None) -> bool:
        """
        批准请求（由用户/Leader 调用）。

        Args:
            request_id: 请求 ID
            approved_args: 批准时可能修改的参数（如修改 bash 命令）

        Returns:
            True 成功，False 请求不存在
        """
        req = self._pending.get(request_id)
        if not req:
            return False

        req.status = "approved"
        req.approved_args = approved_args or req.tool_args

        # 唤醒等待中的协程
        if request_id in self._locks:
            self._locks[request_id].set()

        logger.info(f"HitL 请求批准 [{request_id}]")
        return True

    def deny(self, request_id: str) -> bool:
        """拒绝请求"""
        req = self._pending.get(request_id)
        if not req:
            return False

        req.status = "denied"
        if request_id in self._locks:
            self._locks[request_id].set()

        logger.info(f"HitL 请求拒绝 [{request_id}]")
        return True

    async def wait_approval(self, request_id: str) -> ConfirmationRequest:
        """
        异步等待用户确认（用于 Agent 执行流程中的挂起）。

        Returns:
            确认请求（含最终状态）
        """
        req = self._pending.get(request_id)
        if not req:
            raise ValueError(f"确认请求不存在: {request_id}")

        # 等待事件触发（approve/deny/timeout）
        event = self._locks.get(request_id)
        if event:
            try:
                await asyncio.wait_for(
                    event.wait(),
                    timeout=req.timeout_seconds
                )
            except asyncio.TimeoutError:
                req.status = "timeout"

        return req

    def get_pending(self) -> list[ConfirmationRequest]:
        """获取所有挂起的请求"""
        return [
            req for req in self._pending.values()
            if req.status == "pending" and not req.is_expired()
        ]

    def get_request(self, request_id: str) -> Optional[ConfirmationRequest]:
        """获取指定请求"""
        return self._pending.get(request_id)

    def register_callback(
        self,
        callback: Callable[[ConfirmationRequest], Awaitable[None]]
    ) -> str:
        """注册通知回调（用于 SSE/WebSocket 推送）"""
        cb_id = f"cb_{uuid.uuid4().hex[:8]}"
        self._callbacks[cb_id] = callback
        return cb_id

    def unregister_callback(self, cb_id: str) -> None:
        """注销回调"""
        self._callbacks.pop(cb_id, None)

    def _notify_callbacks(self, req: ConfirmationRequest) -> None:
        """触发所有通知回调（异步，不阻塞）"""
        for cb in list(self._callbacks.values()):
            try:
                if asyncio.iscoroutinefunction(cb):
                    asyncio.create_task(cb(req))
                else:
                    cb(req)
            except Exception as e:
                logger.warning(f"HitL 回调执行失败: {e}")

    def cleanup_expired(self) -> int:
        """清理过期的请求"""
        expired = [
            rid for rid, req in self._pending.items()
            if req.status == "pending" and req.is_expired()
        ]
        for rid in expired:
            req = self._pending[rid]
            req.status = "timeout"
            if rid in self._locks:
                self._locks[rid].set()
        return len(expired)


# ============================================================================
# HitlHook
# ============================================================================

class HitlHook(BaseHook):
    """
    Human-in-the-Loop 安全 Hook。
    在 PRE_TOOL_USE 事件中拦截危险操作，挂起等待人工确认。
    """

    def __init__(self, hitl_manager: Optional[HitlManager] = None):
        super().__init__(
            id="builtin_hitl",
            name="builtin_hitl",
            event=HookEvent.PRE_TOOL_USE,
            priority=150,  # 比 builtin_security 的 100 更高，最后一道门
            description="Human-in-the-Loop 权限路由",
        )
        self.manager = hitl_manager or hitl_manager_instance

    def _classify_risk(self, tool_name: str, tool_args: dict) -> RiskLevel:
        """分类风险等级"""
        base = RISK_CLASSIFICATION.get(tool_name, RiskLevel.SAFE)

        # 额外检查：写文件路径安全性
        if tool_name == "file_write":
            path = tool_args.get("path", "")
            dangerous_prefixes = ["/etc", "/usr", "/var", "C:\\Windows", "C:\\Program Files"]
            if any(path.startswith(p) for p in dangerous_prefixes):
                return RiskLevel.DANGER
            # 超过一定大小时也提示
            content = tool_args.get("content", "")
            if len(content) > 100_000:  # 超过 100KB
                return RiskLevel.DANGER

        # bash 命令检查
        if tool_name == "bash":
            cmd = tool_args.get("command", "")
            dangerous = ["rm -rf /", "dd if=", ":(){:|:&};:", "mkfs", "> /dev/sd"]
            if any(cmd.startswith(d) for d in dangerous):
                return RiskLevel.DANGER

        return base

    def _build_reason(self, tool_name: str, tool_args: dict) -> str:
        """生成危险说明"""
        reasons = {
            "bash": f"执行系统命令：{tool_args.get('command', '')[:100]}",
            "file_write": f"写入文件：{tool_args.get('path', '')}",
            "delegate_task": f"委派子 Agent：{tool_args.get('task_description', '')[:80]}...",
            "ask_user": f"向用户提问：{tool_args.get('question', '')[:80]}...",
        }
        return reasons.get(tool_name, f"调用工具 {tool_name}")

    async def _should_suspend(
        self,
        tool_name: str,
        tool_args: dict,
        agent_id: str,
    ) -> tuple[bool, Optional[ConfirmationRequest]]:
        """
        判断是否需要挂起。

        Returns:
            (是否挂起, 确认请求对象)
        """
        risk = self._classify_risk(tool_name, tool_args)

        if risk == RiskLevel.SAFE:
            return False, None

        # 挂起并创建确认请求
        req = self.manager.create_request(
            tool_name=tool_name,
            tool_args=tool_args,
            agent_id=agent_id,
            reason=self._build_reason(tool_name, tool_args),
            risk_level=risk,
        )
        return True, req

    async def handle(self, ctx: HookContext) -> HookContext:
        """
        PRE_TOOL_USE 钩子：检查是否需要 HitL 确认。

        逻辑：
        1. 分类风险等级
        2. 高危/警告级别 → 挂起，Agent 等待确认
        3. 确认前 skip=True，Agent 不执行
        4. 用户批准后，Agent 继续（参数可能已被修改）
        """
        tool_name = ctx.tool_name
        tool_args = ctx.tool_args or {}

        # 检查是否跳过（由 HitlManager 等待批准）
        hitl_pending_id = ctx.tool_args.get("_hitl_request_id") if ctx.tool_args else None
        if hitl_pending_id:
            # 已经有请求 ID，检查状态
            req = self.manager.get_request(hitl_pending_id)
            if req and req.status == "approved":
                # 用户批准：用批准后的参数
                ctx.modified_args = req.approved_args
                ctx.skip = False
                logger.info(f"HitL 批准 [{hitl_pending_id}]，继续执行")
            elif req and req.status == "denied":
                ctx.skip = True
                ctx.error = f"用户拒绝了 {tool_name} 操作"
                logger.warning(f"HitL 拒绝 [{hitl_pending_id}]")
            elif req and req.status == "timeout":
                ctx.skip = True
                ctx.error = f"HitL 确认超时（>{req.timeout_seconds}s）"
            return ctx

        # 第一次检查：判断是否需要挂起
        should_suspend, req = await self._should_suspend(
            tool_name, tool_args, ctx.agent_id
        )

        if should_suspend and req:
            # 挂起：跳过工具执行，将请求 ID 注入参数
            ctx.skip = True
            # 修改参数，注入 _hitl_request_id
            # 这样下一轮 PRE_TOOL_USE 可以查到状态
            ctx.modified_args = {
                **tool_args,
                "_hitl_request_id": req.id,
            }
            logger.info(f"HitL 挂起 [{req.id}]，等待人工确认")

        return ctx


# ============================================================================
# 全局实例
# ============================================================================

hitl_manager_instance = HitlManager()
hitl_hook_instance = HitlHook()


def register_hitl():
    """注册 HitL Hook 到全局 Hook 系统"""
    hook_system.register(
        hitl_hook_instance.id,
        hitl_hook_instance.name,
        hitl_hook_instance.event,
        hitl_hook_instance.handle,
        priority=hitl_hook_instance.priority,
        description=hitl_hook_instance.description,
    )
    logger.info("HitL Hook 已注册")
