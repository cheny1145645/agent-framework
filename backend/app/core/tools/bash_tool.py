from __future__ import annotations

"""
Shell 命令执行工具
Windows PowerShell / CMD，支持超时控制

使用同步 subprocess.run（参考 hermes-agent 的方案）
避免 asyncio.create_subprocess_exec 在 Windows + 特定事件循环下的 NotImplementedError
"""

import asyncio
import os
import shutil
import subprocess
import concurrent.futures
from loguru import logger
from app.core.tools import BaseTool, ToolResult
from app.config import settings

# 复用全局线程池（避免重复创建）
_bash_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4)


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

    # 危险命令黑名单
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
        """检查命令是否危险"""
        import re
        cmd_lower = command.lower().strip()
        for pattern, label, reason in self.BLOCKED_PATTERNS:
            if re.search(pattern, cmd_lower, re.IGNORECASE):
                return True, f"危险命令 [{label}]: {reason}"
        return False, ""

    def _execute_sync(self, command: str, cwd: str, shell: str, timeout: int):
        """
        同步执行命令（在子线程中运行，不阻塞事件循环）
        返回 ToolResult 或抛出异常
        """
        try:
            if shell == "powershell":
                args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command]
            elif shell == "cmd":
                args = ["cmd", "/c", command]
            else:
                args = ["bash", "-c", command]

            logger.info(f"[bash_command] shell={shell}, cmd={command[:80]}")
            result = subprocess.run(
                args,
                cwd=cwd,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )

            stdout_text = result.stdout.strip()
            stderr_text = result.stderr.strip()
            logger.info(f"[bash_command] rc={result.returncode}, stdout_len={len(stdout_text)}, stderr_len={len(stderr_text)}")

            if result.returncode == 0:
                output = stdout_text if stdout_text else "(命令执行成功，无输出)"
                return ToolResult(success=True, output=output)
            else:
                error_msg = stderr_text if stderr_text else "(命令执行失败)"
                return ToolResult(success=False, output=stdout_text, error=error_msg)

        except subprocess.TimeoutExpired:
            logger.error(f"[bash_command] 命令执行超时（{timeout}秒）")
            return ToolResult(success=False, output="", error=f"命令执行超时（{timeout}秒）", duration_ms=timeout * 1000)
        except FileNotFoundError:
            logger.error(f"[bash_command] Shell '{shell}' 未找到")
            return ToolResult(success=False, output="", error=f"Shell '{shell}' 未找到")
        except Exception as e:
            import traceback
            logger.error(f"[bash_command] 执行异常: {e}\n{traceback.format_exc()}")
            return ToolResult(success=False, output="", error=f"执行异常: {e}")

    async def execute(self, command: str, cwd: str = None, timeout: int = None) -> ToolResult:
        timeout = timeout or settings.BASH_TIMEOUT

        # 危险命令检查
        is_dangerous, reason = self._check_dangerous(command)
        if is_dangerous:
            return ToolResult(success=False, output="", error=reason)

        # 自动检测可用 Shell
        shell = None
        for candidate in ["powershell", "cmd", "bash"]:
            if shutil.which(candidate):
                shell = candidate
                break
        if not shell:
            return ToolResult(success=False, output="", error="未找到可用 Shell（powershell/cmd/bash 均不在 PATH）")

        cwd = cwd or os.getcwd()

        # 在线程池中执行（参考 hermes-agent，避免 asyncio subprocess 在 Windows 上的兼容性问题）
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            _bash_pool,
            lambda: self._execute_sync(command, cwd, shell, timeout)
        )
