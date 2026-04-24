from __future__ import annotations

"""
工具基类 + 内置工具集
所有工具统一 BaseTool 接口：name / description / execute()
"""

from abc import ABC, abstractmethod
from typing import Any, Optional
import asyncio
import time
from dataclasses import dataclass


@dataclass
class ToolResult:
    success: bool
    output: str
    error: Optional[str] = None
    duration_ms: float = 0.0


class BaseTool(ABC):
    """工具基类"""

    name: str = ""
    description: str = ""
    parameters: dict = {}  # JSON Schema for parameters

    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        raise NotImplementedError

    async def run(self, **kwargs) -> ToolResult:
        start = time.perf_counter()
        try:
            result = await self.execute(**kwargs)
            result.duration_ms = (time.perf_counter() - start) * 1000
            return result
        except Exception as e:
            return ToolResult(
                success=False, output="", error=str(e), duration_ms=(time.perf_counter() - start) * 1000
            )
