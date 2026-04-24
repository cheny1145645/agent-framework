"""
MCP 预置 API — 开箱即用的 MCP 工具配置
GET  /api/mcp/presets        — 列出所有预置
POST /api/mcp/presets/{name} — 一键安装预置
"""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger

from app.core.mcp_presets import MCP_PRESETS, get_preset, get_installation_command, MCPPreset
from app.core.mcp_client import mcp_manager, MCPConfig

router = APIRouter(prefix="/mcp", tags=["mcp"])


class PresetInstallRequest(BaseModel):
    """安装预置请求"""
    env: dict[str, str] = {}  # 可选的 env 覆盖


@router.get("/presets")
async def list_presets():
    """列出所有可用的 MCP 工具预置"""
    from app.core.mcp_presets import list_presets
    return {"presets": list_presets()}


@router.post("/presets/{preset_name}")
async def install_preset(preset_name: str, req: PresetInstallRequest = None):
    """
    一键安装 MCP 预置工具。

    示例安装 GitHub:
    POST /api/mcp/presets/github
    Body: {"env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_xxx"}}
    """
    preset = get_preset(preset_name)
    if not preset:
        raise HTTPException(status_code=404, detail=f"预置 '{preset_name}' 不存在")

    # 检查是否已安装
    existing = mcp_manager.list_servers()
    if any(s["name"] == preset.name for s in existing):
        return {"success": False, "message": f"'{preset.display_name}' 已安装"}

    # 构建配置
    env_overrides = req.env if req and req.env else {}
    install_info = get_installation_command(preset, env_overrides)

    # 创建 MCP 配置
    mcp_config = MCPConfig(
        name=install_info["name"],
        command=install_info["command"],
        args=install_info["args"],
        env=install_info["env"],
    )

    # 尝试连接
    try:
        success = await mcp_manager.add_server(preset.name, mcp_config)
        if success:
            # 保存配置
            from app.api.mcp_api import save_servers_config, load_servers_config
            config = load_servers_config()
            config["servers"].append({
                "name": preset.name,
                "command": install_info["command"],
                "args": install_info["args"],
                "env": install_info["env"],
            })
            save_servers_config(config)
            logger.info(f"MCP 预置安装成功: {preset.display_name}")
            return {
                "success": True,
                "message": f"'{preset.display_name}' 安装并连接成功",
                "tools_count": len(mcp_manager.list_tools()),
            }
        else:
            return {
                "success": False,
                "message": f"'{preset.display_name}' 连接失败，请检查配置",
                "install_hint": install_info["install_hint"],
            }
    except Exception as e:
        logger.error(f"MCP 预置安装失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/presets/{preset_name}")
async def get_preset_detail(preset_name: str):
    """获取预置详情"""
    preset = get_preset(preset_name)
    if not preset:
        raise HTTPException(status_code=404, detail=f"预置 '{preset_name}' 不存在")

    install_info = get_installation_command(preset)

    # 检查是否已安装
    existing = mcp_manager.list_servers()
    is_installed = any(s["name"] == preset.name for s in existing)

    return {
        "name": preset.name,
        "display_name": preset.display_name,
        "description": preset.description,
        "requires_api_key": preset.requires_api_key,
        "api_key_hint": preset.api_key_hint,
        "is_installed": is_installed,
        "install_command": install_info["install_hint"],
        "env_fields": list(preset.env.keys()) if preset.env else [],
    }
