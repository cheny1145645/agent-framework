"""
MCP Server 管理 API
"""
from __future__ import annotations

from typing import Optional, List, Dict
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger

from app.core.mcp_client import MCPManager, MCPConfig, mcp_manager
from app.config import settings

router = APIRouter(prefix="/mcp", tags=["mcp"])


class MCPServerAdd(BaseModel):
    """添加 MCP Server 请求"""
    name: str
    command: str
    args: List[str] = []
    env: Optional[Dict[str, str]] = None


class MCPServerTest(BaseModel):
    """测试 MCP Server 请求"""
    command: str
    args: List[str] = []
    env: Optional[Dict[str, str]] = None


def get_config_path() -> Path:
    """获取 MCP 配置文件路径"""
    config_dir = settings.PROJECT_ROOT / "config"
    config_dir.mkdir(exist_ok=True)
    return config_dir / "mcp_servers.json"


def load_servers_config() -> dict:
    """加载 MCP Server 配置"""
    config_path = get_config_path()
    if config_path.exists():
        import json
        try:
            return json.loads(config_path.read_text(encoding="utf-8"))
        except Exception:
            return {"servers": []}
    return {"servers": []}


def save_servers_config(config: dict):
    """保存 MCP Server 配置"""
    config_path = get_config_path()
    import json
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


@router.get("/servers")
async def list_servers():
    """列出所有配置的 MCP Server"""
    return {
        "servers": mcp_manager.list_servers(),
        "config": load_servers_config()["servers"]
    }


@router.post("/servers")
async def add_server(body: MCPServerAdd):
    """添加并连接 MCP Server"""
    # 检查名称是否已存在
    config = load_servers_config()
    for s in config["servers"]:
        if s["name"] == body.name:
            raise HTTPException(status_code=400, detail=f"MCP Server '{body.name}' 已存在")

    # 创建配置
    mcp_config = MCPConfig(
        name=body.name,
        command=body.command,
        args=body.args,
        env=body.env
    )

    # 尝试连接
    success = await mcp_manager.add_server(body.name, mcp_config)

    if success:
        # 保存配置到文件
        config["servers"].append({
            "name": body.name,
            "command": body.command,
            "args": body.args,
            "env": body.env
        })
        save_servers_config(config)
        return {"success": True, "message": f"MCP Server '{body.name}' 添加并连接成功"}
    else:
        raise HTTPException(status_code=500, detail="MCP Server 连接失败，请检查命令和参数")


class MCPServerUpdate(BaseModel):
    """更新 MCP Server 请求"""
    command: Optional[str] = None
    args: Optional[List[str]] = None
    env: Optional[Dict[str, str]] = None


@router.patch("/servers/{name}")
async def update_server(name: str, body: MCPServerUpdate):
    """更新 MCP Server 配置（重启连接生效）"""
    config = load_servers_config()
    server = None
    for s in config["servers"]:
        if s["name"] == name:
            server = s
            break
    if not server:
        raise HTTPException(status_code=404, detail=f"MCP Server '{name}' 不存在")

    # 更新配置字段
    if body.command is not None:
        server["command"] = body.command
    if body.args is not None:
        server["args"] = body.args
    if body.env is not None:
        server["env"] = body.env

    save_servers_config(config)

    # 断开旧连接，重新连接
    await mcp_manager.remove_server(name)
    mcp_config = MCPConfig(
        name=name,
        command=server["command"],
        args=server.get("args", []),
        env=server.get("env")
    )
    success = await mcp_manager.add_server(name, mcp_config)

    if success:
        return {"success": True, "message": f"MCP Server '{name}' 更新并重连成功"}
    else:
        return {"success": True, "message": f"MCP Server '{name}' 更新成功但重连失败，请检查配置"}


@router.delete("/servers/{name}")
async def remove_server(name: str):
    """移除 MCP Server"""
    await mcp_manager.remove_server(name)

    # 从配置文件删除
    config = load_servers_config()
    config["servers"] = [s for s in config["servers"] if s["name"] != name]
    save_servers_config(config)

    return {"success": True, "message": f"MCP Server '{name}' 已移除"}


@router.post("/servers/test")
async def test_server(body: MCPServerTest):
    """测试 MCP Server 连接"""
    mcp_config = MCPConfig(
        name="test",
        command=body.command,
        args=body.args,
        env=body.env
    )
    return await mcp_manager.test_connection(mcp_config)


@router.get("/tools")
async def list_tools():
    """列出所有 MCP 工具"""
    return {"tools": mcp_manager.list_tools()}


async def load_saved_servers():
    """启动时加载已保存的 MCP Server"""
    config = load_servers_config()
    for server_config in config["servers"]:
        try:
            mcp_config = MCPConfig(
                name=server_config["name"],
                command=server_config["command"],
                args=server_config.get("args", []),
                env=server_config.get("env")
            )
            await mcp_manager.add_server(server_config["name"], mcp_config)
            logger.info(f"已加载 MCP Server: {server_config['name']}")
        except Exception as e:
            logger.warning(f"加载 MCP Server 失败: {server_config['name']}, {e}")
