"""
MCP (Model Context Protocol) 客户端
支持连接 MCP Server，获取工具列表，调用工具
参考: https://modelcontextprotocol.io/
"""

import json
import asyncio
from typing import Any, Optional
from dataclasses import dataclass
from loguru import logger


@dataclass
class MCPConfig:
    """MCP Server 配置"""
    name: str
    command: str  # 命令，如 "npx", "python", "node"
    args: list[str]  # 参数列表
    env: dict[str, str] = None  # 环境变量
    url: str = None  # HTTP URL (用于远程 MCP Server)


@dataclass
class MCPTool:
    """MCP 工具定义"""
    name: str
    description: str
    input_schema: dict


@dataclass
class MCPToolResult:
    """MCP 工具执行结果"""
    success: bool
    content: str
    error: str = None


class MCPClient:
    """MCP 客户端 - 连接到 MCP Server 并调用工具"""

    def __init__(self, config: MCPConfig):
        self.config = config
        self.process = None
        self.reader = None
        self.writer = None
        self._request_id = 0
        self._pending: dict[int, asyncio.Future] = {}
        self._tools: list[MCPTool] = []
        self._connected = False

    async def connect(self) -> bool:
        """连接到 MCP Server"""
        try:
            if self.config.url:
                # HTTP/SSE 传输模式（远程 MCP Server）
                logger.info(f"连接到 MCP Server (HTTP): {self.config.url}")
                # 暂不支持远程模式，使用 stdio
                return False
            else:
                # Stdio 传输模式（本地 MCP Server）
                logger.info(f"启动 MCP Server: {' '.join([self.config.command] + self.config.args)}")

                env = self.config.env or {}
                env.update({"PATH": __import__("os").environ.get("PATH", "")})

                self.process = await asyncio.create_subprocess_exec(
                    self.config.command,
                    *self.config.args,
                    env=env,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                self.reader = self.process.stdout
                self.writer = self.process.stdin

            # 初始化 MCP 协议
            await self._send_initialize()
            self._connected = True
            logger.info(f"MCP Server 连接成功: {self.config.name}")
            return True

        except Exception as e:
            logger.error(f"MCP Server 连接失败: {e}")
            return False

    async def _send_initialize(self):
        """发送 initialize 请求"""
        # 发送 initialize
        response = await self._send_request("initialize", {
            "protocolVersion": "2024-11-05",
            "clientInfo": {
                "name": "omniagent",
                "version": "0.2.0"
            },
            "capabilities": {}
        })
        logger.debug(f"MCP Initialize 响应: {response}")

        # 发送 initialized 通知
        await self._send_notification("initialized", {})

        # 获取可用工具列表
        await self._list_tools()

    async def _list_tools(self):
        """列出所有可用工具"""
        try:
            response = await self._send_request("tools/list", {})
            tools = response.get("tools", [])
            self._tools = [
                MCPTool(
                    name=t["name"],
                    description=t.get("description", ""),
                    input_schema=t.get("inputSchema", {})
                )
                for t in tools
            ]
            logger.info(f"MCP Server 提供 {len(self._tools)} 个工具: {[t.name for t in self._tools]}")
        except Exception as e:
            logger.warning(f"获取工具列表失败: {e}")

    async def _send_request(self, method: str, params: dict) -> dict:
        """发送 JSON-RPC 请求"""
        self._request_id += 1
        req_id = self._request_id

        request = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params
        }

        future = asyncio.Future()
        self._pending[req_id] = future

        try:
            request_json = json.dumps(request) + "\n"
            self.writer.write(request_json.encode())
            await self.writer.drain()

            # 带超时等待响应
            result = await asyncio.wait_for(future, timeout=60.0)
            return result

        except asyncio.TimeoutError:
            logger.error(f"MCP 请求超时: {method}")
            raise
        except Exception as e:
            logger.error(f"MCP 请求失败: {e}")
            raise
        finally:
            self._pending.pop(req_id, None)

    async def _send_notification(self, method: str, params: dict):
        """发送 JSON-RPC 通知（无响应）"""
        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params
        }
        notification_json = json.dumps(notification) + "\n"
        self.writer.write(notification_json.encode())
        await self.writer.drain()

    async def call_tool(self, tool_name: str, arguments: dict) -> MCPToolResult:
        """调用 MCP 工具"""
        if not self._connected:
            return MCPToolResult(
                success=False,
                content="",
                error="MCP Server 未连接"
            )

        try:
            response = await self._send_request("tools/call", {
                "name": tool_name,
                "arguments": arguments
            })

            # 解析响应内容
            content = response.get("content", [])
            if isinstance(content, list):
                text_parts = [c.get("text", "") for c in content if c.get("type") == "text"]
                result_text = "\n".join(text_parts)
            else:
                result_text = str(content)

            return MCPToolResult(success=True, content=result_text)

        except Exception as e:
            logger.error(f"MCP 工具调用失败: {tool_name}, {e}")
            return MCPToolResult(success=False, content="", error=str(e))

    def get_tools(self) -> list[MCPTool]:
        """获取工具列表"""
        return self._tools

    async def disconnect(self):
        """断开连接"""
        self._connected = False
        if self.process:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self.process.kill()
            self.process = None
        logger.info(f"MCP Server 断开: {self.config.name}")


class MCPManager:
    """MCP 管理器 - 管理多个 MCP Server 连接"""

    def __init__(self):
        self._servers: dict[str, MCPClient] = {}
        self._tools: dict[str, MCPTool] = {}  # tool_name -> tool

    async def add_server(self, name: str, config: MCPConfig) -> bool:
        """添加并连接 MCP Server"""
        if name in self._servers:
            await self.remove_server(name)

        client = MCPClient(config)
        success = await client.connect()

        if success:
            self._servers[name] = client
            # 注册工具到全局工具表
            for tool in client.get_tools():
                tool_key = f"mcp_{name}_{tool.name}"
                self._tools[tool_key] = tool
            return True
        return False

    async def remove_server(self, name: str):
        """移除 MCP Server"""
        if name in self._servers:
            await self._servers[name].disconnect()
            # 移除该服务器提供的工具
            keys_to_remove = [k for k in self._tools if k.startswith(f"mcp_{name}_")]
            for k in keys_to_remove:
                del self._tools[k]
            del self._servers[name]

    def list_servers(self) -> list[dict]:
        """列出所有 MCP Server"""
        return [
            {
                "name": name,
                "command": client.config.command,
                "args": client.config.args,
                "connected": client._connected,
                "tool_count": len([t for t in self._tools if t.startswith(f"mcp_{name}_")])
            }
            for name, client in self._servers.items()
        ]

    def list_tools(self) -> list[dict]:
        """列出所有 MCP 工具"""
        return [
            {
                "key": key,
                "server": key.split("_")[1],
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema
            }
            for key, tool in self._tools.items()
        ]

    async def call_tool(self, tool_key: str, arguments: dict) -> MCPToolResult:
        """调用 MCP 工具"""
        # 解析 tool_key: mcp_{server_name}_{tool_name}
        parts = tool_key.split("_", 2)
        if len(parts) < 3:
            return MCPToolResult(success=False, content="", error="无效的工具键")

        server_name = parts[1]
        tool_name = parts[2]

        if server_name not in self._servers:
            return MCPToolResult(success=False, content="", error=f"MCP Server 不存在: {server_name}")

        return await self._servers[server_name].call_tool(tool_name, arguments)

    async def test_connection(self, config: MCPConfig) -> dict:
        """测试 MCP Server 连接"""
        client = MCPClient(config)
        try:
            success = await client.connect()
            if success:
                tools = [t.name for t in client.get_tools()]
                await client.disconnect()
                return {"success": True, "tools": tools}
            return {"success": False, "error": "连接失败"}
        except Exception as e:
            return {"success": False, "error": str(e)}


# 全局 MCP 管理器
mcp_manager = MCPManager()
