"""
MCP 工具预置配置 — 开箱即用的 MCP Server 模板
使用 npx @modelcontextprotocol/server-... 格式
"""
from __future__ import annotations

from typing import Optional
from dataclasses import dataclass


@dataclass
class MCPPreset:
    """MCP 工具预置模板"""
    name: str
    display_name: str
    description: str
    command: str
    args: list[str]
    env: dict[str, str]
    requires_api_key: bool = False
    api_key_hint: str = ""


# ===============================
# 预置工具列表
# ===============================

MCP_PRESETS: list[MCPPreset] = [
    # ---- 文件系统（官方） ----
    MCPPreset(
        name="filesystem",
        display_name="文件系统",
        description="读取、写入、搜索本地文件。支持路径安全和权限控制。",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-filesystem", "."],
        env={},
    ),

    # ---- GitHub ----
    MCPPreset(
        name="github",
        display_name="GitHub",
        description="操作 GitHub 仓库：创建 Issue、PR、评论、搜索代码等。",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-github"],
        env={"GITHUB_PERSONAL_ACCESS_TOKEN": ""},
        requires_api_key=True,
        api_key_hint="需要 GitHub Personal Access Token",
    ),

    # ---- Slack ----
    MCPPreset(
        name="slack",
        display_name="Slack",
        description="发送消息、读取频道、搜索历史等。",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-slack"],
        env={"SLACK_BOT_TOKEN": "", "SLACK_TEAM_ID": ""},
        requires_api_key=True,
        api_key_hint="需要 Slack Bot Token",
    ),

    # ---- Puppeteer（浏览器自动化） ----
    MCPPreset(
        name="puppeteer",
        display_name="浏览器自动化",
        description="控制浏览器：截图、填表、抓取动态页面。",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-puppeteer"],
        env={},
    ),

    # ---- Brave Search ----
    MCPPreset(
        name="brave-search",
        display_name="Brave 搜索",
        description="网页搜索，返回标题和摘要（需 Brave API Key）。",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-brave-search"],
        env={"BRAVE_API_KEY": ""},
        requires_api_key=True,
        api_key_hint="需要 Brave Search API Key",
    ),

    # ---- SQLite ----
    MCPPreset(
        name="sqlite",
        display_name="SQLite 数据库",
        description="执行 SQL 查询、管理 SQLite 数据库。",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-sqlite", "./data.db"],
        env={},
    ),

    # ---- AWS SDK（无认证示例） ----
    MCPPreset(
        name="aws-cli",
        display_name="AWS CLI",
        description="S3 操作、EC2 查询等（需配置 AWS 凭证）。",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-aws-cli"],
        env={"AWS_ACCESS_KEY_ID": "", "AWS_SECRET_ACCESS_KEY": "", "AWS_DEFAULT_REGION": "us-east-1"},
        requires_api_key=True,
        api_key_hint="需要 AWS Access Key",
    ),
]


def get_preset(name: str) -> Optional[MCPPreset]:
    """获取指定名称的预置"""
    for preset in MCP_PRESETS:
        if preset.name == name:
            return preset
    return None


def list_presets() -> list[dict]:
    """列出所有预置（不含敏感配置）"""
    return [
        {
            "name": p.name,
            "display_name": p.display_name,
            "description": p.description,
            "requires_api_key": p.requires_api_key,
            "api_key_hint": p.api_key_hint,
        }
        for p in MCP_PRESETS
    ]


def get_installation_command(preset: MCPPreset, env_overrides: dict = None) -> dict:
    """生成安装命令和配置"""
    env = {**preset.env}
    if env_overrides:
        env.update(env_overrides)

    return {
        "name": preset.name,
        "command": preset.command,
        "args": preset.args,
        "env": env,
        "install_hint": f"运行: npx -y @modelcontextprotocol/server-{preset.name}",
    }
