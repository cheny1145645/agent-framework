from __future__ import annotations

"""
文件读取工具（带路径安全检查）
禁止读取系统目录和配置目录
"""

import asyncio
import os
from pathlib import Path
from app.core.tools import BaseTool, ToolResult
from app.config import settings


class FileReadTool(BaseTool):
    name = "file_read"
    description = "读取指定路径的文件内容。只能读取允许的目录，禁止读取系统目录。"
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "文件路径（绝对路径或相对于项目根目录的路径）",
            },
            "encoding": {
                "type": "string",
                "description": "文件编码，默认 utf-8",
                "default": "utf-8",
            },
            "limit": {
                "type": "integer",
                "description": "最多读取行数，默认全部",
            },
        },
        "required": ["path"],
    }

    def _is_safe_path(self, path_str: str) -> bool:
        try:
            # normpath 规范化 .. 路径，resolve() 解析符号链接和绝对路径
            p = Path(os.path.normpath(path_str)).resolve()
            p_allow = {Path(os.path.normpath(a)).resolve() for a in settings.ALLOWED_PATHS}
            p_block = {Path(os.path.normpath(b)).resolve() for b in settings.BLOCKED_PATHS}

            for blocked in p_block:
                if p.is_relative_to(blocked):
                    return False
            for allowed in p_allow:
                if p.is_relative_to(allowed):
                    return True
            return False
        except Exception:
            return False

    async def execute(self, path: str, encoding: str = "utf-8", limit: int = None) -> ToolResult:
        if not self._is_safe_path(path):
            return ToolResult(success=False, output="", error=f"路径不安全或不在允许目录内: {path}")

        try:
            file_path = Path(path)
            if not file_path.exists():
                return ToolResult(success=False, output="", error=f"文件不存在: {path}")
            if not file_path.is_file():
                return ToolResult(success=False, output="", error=f"不是文件: {path}")

            size = file_path.stat().st_size
            if size > 5 * 1024 * 1024:  # 5MB 上限
                return ToolResult(
                    success=False, output="", error=f"文件太大 ({size / 1024 / 1024:.1f}MB)，超过 5MB 限制"
                )

            # 用 to_thread 避免阻塞事件循环
            def _read():
                with open(file_path, "r", encoding=encoding, errors="replace") as f:
                    if limit:
                        return "".join(f.readline() for _ in range(limit))
                    return f.read()

            content = await asyncio.to_thread(_read)
            return ToolResult(success=True, output=f"[文件: {path}]\n{content}")

        except UnicodeDecodeError as e:
            return ToolResult(success=False, output="", error=f"文件编码错误 ({encoding}): {e}")
        except Exception as e:
            return ToolResult(success=False, output="", error=f"读取失败: {e}")


class FileWriteTool(BaseTool):
    name = "file_write"
    description = "写入内容到指定文件。如果文件存在则覆盖。"
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "目标文件路径"},
            "content": {"type": "string", "description": "要写入的内容"},
            "encoding": {"type": "string", "description": "编码，默认 utf-8"},
        },
        "required": ["path", "content"],
    }

    def _is_safe_path(self, path_str: str) -> bool:
        try:
            p = Path(os.path.normpath(path_str)).resolve()
            p_allow = {Path(os.path.normpath(a)).resolve() for a in settings.ALLOWED_PATHS}
            p_block = {Path(os.path.normpath(b)).resolve() for b in settings.BLOCKED_PATHS}

            for blocked in p_block:
                if p.is_relative_to(blocked):
                    return False
            for allowed in p_allow:
                if p.is_relative_to(allowed):
                    return True
            return False
        except Exception:
            return False

    async def execute(self, path: str, content: str, encoding: str = "utf-8") -> ToolResult:
        if not self._is_safe_path(path):
            return ToolResult(success=False, output="", error=f"路径不安全: {path}")

        try:
            file_path = Path(path)
            file_path.parent.mkdir(parents=True, exist_ok=True)

            def _write():
                with open(file_path, "w", encoding=encoding) as f:
                    f.write(content)

            await asyncio.to_thread(_write)
            return ToolResult(success=True, output=f"写入成功: {path} ({len(content)} 字符)")
        except Exception as e:
            return ToolResult(success=False, output="", error=f"写入失败: {e}")
