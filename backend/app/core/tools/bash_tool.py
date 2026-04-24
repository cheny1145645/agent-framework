from __future__ import annotations

"""
Shell 命令执行工具
Windows PowerShell / CMD，支持超时控制
"""

import asyncio
import os
from app.core.tools import BaseTool, ToolResult
from app.config import settings


class BashTool(BaseTool):
    name = "bash_command"
    description = "在系统终端执行 Shell 命令（Windows PowerShell）。仅用于执行必要的管理和开发任务。"
    parameters = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "要执行的完整命令",
            },
            "cwd": {
                "type": "string",
                "description": "工作目录，默认当前目录",
            },
            "timeout": {
                "type": "integer",
                "description": "超时秒数，默认 30",
                "default": 30,
            },
        },
        "required": ["command"],
    }

    # 危险命令黑名单（正则 + 命令名双重检查）
    BLOCKED_PATTERNS = [
        (r"^\s*rm\s+-rf\s+/\s*$", "rm -rf /", "递归删除根目录"),
        (r"^\s*rmdir\s+/s\s+/q", "rmdir /s /q", "强制删除目录树"),
        (r"^\s*format\s+", "format", "格式化驱动器"),
        (r"^\s*del\s+/s\s+/q", "del /s /q", "强制递归删除文件"),
        (r"Invoke-Expression|iex\s", "Invoke-Expression/iex", "动态代码执行"),
        (r"curl\s+\|\s*bash", "curl | bash", "管道执行远程脚本"),
        (r"wget\s+\|\s*bash", "wget | bash", "管道执行远程脚本"),
        (r"chmod\s+-r\s+777", "chmod -r 777", "递归设置最高权限"),
        (r"sudo\s+rm", "sudo rm", "提权删除"),
        (r"net\s+user\s+", "net user", "系统用户管理"),
        (r"reg\s+(add|delete)", "reg add/delete", "注册表修改"),
        (r"shutdown", "shutdown", "系统关机"),
        (r"taskkill", "taskkill", "强制终止进程"),
        (r"netstat\s+-ano", "netstat -ano", "网络连接枚举"),
        (r"powershell.*-enc", "PowerShell 编码命令", "编码绕过执行"),
    ]

    def _check_dangerous(self, command: str) -> tuple[bool, str]:
        """检查命令是否危险，返回 (是否危险, 原因)"""
        import re
        cmd_lower = command.lower().strip()
        for pattern, label, reason in self.BLOCKED_PATTERNS:
            if re.search(pattern, cmd_lower, re.IGNORECASE):
                return True, f"危险命令 [{label}]: {reason}"
        return False, ""

    async def execute(self, command: str, cwd: str = None, timeout: int = None) -> ToolResult:
        timeout = timeout or settings.BASH_TIMEOUT

        # 危险命令检查
        is_dangerous, reason = self._check_dangerous(command)
        if is_dangerous:
            return ToolResult(success=False, output="", error=reason)

        # Windows 系统调用
        try:
            process = await asyncio.create_subprocess_exec(
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                command,
                cwd=cwd or os.getcwd(),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                return ToolResult(
                    success=False, output="", error=f"命令执行超时（{timeout}秒）", duration_ms=timeout * 1000
                )

            stdout_text = stdout.decode("utf-8", errors="replace").strip()
            stderr_text = stderr.decode("utf-8", errors="replace").strip()

            if process.returncode == 0:
                output = stdout_text if stdout_text else "(命令执行成功，无输出)"
                return ToolResult(success=True, output=output)
            else:
                output = stderr_text if stderr_text else "(命令执行失败)"
                return ToolResult(success=False, output=stdout_text, error=output)

        except FileNotFoundError:
            return ToolResult(success=False, output="", error="PowerShell 未找到")
        except Exception as e:
            return ToolResult(success=False, output="", error=f"执行异常: {e}")
