"""
Trace — 轻量级请求追踪工具
用于调试：记录 Agent 每次请求的全流程（LLM调用 → 工具调用 → 响应）
"""
from __future__ import annotations

import time
import uuid
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from pathlib import Path

from app.config import settings


@dataclass
class TraceEvent:
    """追踪事件"""
    id: str
    timestamp: str
    event_type: str  # "llm_call", "tool_call", "tool_result", "error", "done"
    name: str  # 事件名称（如工具名、模型名）
    duration_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    data: dict = field(default_factory=dict)
    error: str = ""


@dataclass
class Trace:
    """完整追踪记录"""
    id: str
    trace_id: str
    created_at: str
    user_message: str
    events: list[TraceEvent] = field(default_factory=list)
    status: str = "running"  # running | done | error
    total_duration_ms: float = 0.0
    total_tokens: int = 0


class TraceCollector:
    """
    轻量级追踪收集器：
    - 内存中记录当前请求的事件流
    - 可导出为 JSON 用于调试
    - 可持久化到文件用于分析
    """

    def __init__(self, max_traces: int = 100):
        self._traces: dict[str, Trace] = {}
        self._max_traces = max_traces

    def start(self, user_message: str, trace_id: Optional[str] = None) -> str:
        """开始一个追踪"""
        if trace_id is None:
            trace_id = "trace_" + uuid.uuid4().hex[:8]

        trace = Trace(
            id=trace_id,
            trace_id=trace_id,
            created_at=datetime.now().isoformat(),
            user_message=user_message[:200],  # 截断保存
        )
        self._traces[trace_id] = trace

        # LRU 淘汰：按创建时间淘汰最老的
        if len(self._traces) > self._max_traces:
            oldest_id = min(self._traces.keys(), key=lambda tid: self._traces[tid].created_at)
            self._traces.pop(oldest_id, None)

        return trace_id

    def event(
        self,
        trace_id: str,
        event_type: str,
        name: str,
        duration_ms: float = 0.0,
        input_tokens: int = 0,
        output_tokens: int = 0,
        data: dict = None,
        error: str = "",
    ) -> None:
        """记录一个事件"""
        if trace_id not in self._traces:
            return

        event = TraceEvent(
            id=uuid.uuid4().hex[:8],
            timestamp=datetime.now().isoformat(),
            event_type=event_type,
            name=name,
            duration_ms=duration_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            data=data or {},
            error=error,
        )
        self._traces[trace_id].events.append(event)

    def llm_call(
        self, trace_id: str, model: str, duration_ms: float, input_tokens: int = 0, output_tokens: int = 0
    ):
        self.event(trace_id, "llm_call", model, duration_ms, input_tokens, output_tokens)

    def tool_call(self, trace_id: str, tool_name: str, args: dict):
        self.event(trace_id, "tool_call", tool_name, data={"args": args})

    def tool_result(self, trace_id: str, tool_name: str, success: bool, duration_ms: float, output: str = ""):
        self.event(
            trace_id,
            "tool_result",
            tool_name,
            duration_ms,
            data={"success": success, "output_length": len(output)},
            error="" if success else output[:100],
        )

    def error(self, trace_id: str, error_msg: str):
        self.event(trace_id, "error", "error", error=error_msg)

    def done(self, trace_id: str, total_duration_ms: float = 0.0):
        """结束追踪"""
        if trace_id in self._traces:
            self._traces[trace_id].status = "done"
            self._traces[trace_id].total_duration_ms = total_duration_ms
            self._traces[trace_id].total_tokens = sum(
                e.input_tokens + e.output_tokens for e in self._traces[trace_id].events
            )

    def get(self, trace_id: str) -> Optional[Trace]:
        """获取追踪记录"""
        return self._traces.get(trace_id)

    def list(self, limit: int = 20) -> list[dict]:
        """列出最近追踪"""
        traces = sorted(self._traces.values(), key=lambda t: t.created_at, reverse=True)[:limit]
        return [
            {
                "id": t.id,
                "status": t.status,
                "user_message": t.user_message[:80] + "..." if len(t.user_message) > 80 else t.user_message,
                "event_count": len(t.events),
                "total_duration_ms": t.total_duration_ms,
                "created_at": t.created_at,
            }
            for t in traces
        ]

    def export(self, trace_id: str) -> Optional[str]:
        """导出追踪为 JSON 字符串"""
        trace = self._traces.get(trace_id)
        if not trace:
            return None
        return json.dumps(
            {
                "id": trace.id,
                "status": trace.status,
                "user_message": trace.user_message,
                "created_at": trace.created_at,
                "total_duration_ms": trace.total_duration_ms,
                "total_tokens": trace.total_tokens,
                "events": [
                    {
                        "timestamp": e.timestamp,
                        "type": e.event_type,
                        "name": e.name,
                        "duration_ms": e.duration_ms,
                        "input_tokens": e.input_tokens,
                        "output_tokens": e.output_tokens,
                        "data": e.data,
                        "error": e.error,
                    }
                    for e in trace.events
                ],
            },
            ensure_ascii=False,
            indent=2,
        )

    def save_to_file(self, trace_id: str, output_dir: Optional[Path] = None) -> Optional[Path]:
        """保存追踪到文件"""
        trace = self._traces.get(trace_id)
        if not trace:
            return None

        if output_dir is None:
            output_dir = settings.PROJECT_ROOT / ".omniagent" / "traces"
        output_dir.mkdir(parents=True, exist_ok=True)

        filepath = output_dir / f"{trace_id}.json"
        content = self.export(trace_id)
        if content:
            filepath.write_text(content, encoding="utf-8")
            return filepath
        return None


# 全局单例
trace_collector = TraceCollector()


def get_trace_id() -> Optional[str]:
    """获取当前上下文的 trace_id（用于跨函数传递）"""
    import contextvars

    return contextvars.copy_context().get("trace_id")


# ---- Trace API ----


def create_trace_api():
    """创建 Trace API 路由（延迟导入避免循环依赖）"""
    from fastapi import APIRouter, HTTPException

    router = APIRouter(prefix="/trace", tags=["trace"])

    @router.get("/")
    async def list_traces(limit: int = 20):
        """列出最近的追踪记录"""
        return {"traces": trace_collector.list(limit=limit)}

    @router.get("/{trace_id}")
    async def get_trace(trace_id: str):
        """获取追踪详情"""
        trace = trace_collector.get(trace_id)
        if not trace:
            raise HTTPException(status_code=404, detail=f"追踪 {trace_id} 不存在")
        return {"trace": trace_collector.export(trace_id)}

    @router.post("/{trace_id}/save")
    async def save_trace(trace_id: str):
        """保存追踪到文件"""
        filepath = trace_collector.save_to_file(trace_id)
        if filepath:
            return {"success": True, "path": str(filepath)}
        raise HTTPException(status_code=404, detail=f"追踪 {trace_id} 不存在")

    return router
