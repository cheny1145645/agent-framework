from __future__ import annotations

from typing import List
from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # 项目根目录
    PROJECT_ROOT: Path = Path(__file__).parent.parent.parent
    DATA_DIR: Path = PROJECT_ROOT / "data"

    # LLM 配置
    LLM_PROVIDER: str = "ark"          # "ollama" 或 "ark"
    LLM_BASE_URL: str = "https://ark.cn-beijing.volces.com/api/v3"
    LLM_MODEL: str = "deepseek-v3-2-251201"
    LLM_API_KEY: str = "ark-4a141f24-1e95-4d7a-9145-7c40ec208dc7-e90e8"
    LLM_TIMEOUT: int = 120

    # 数据库（绝对路径，避免 aiosqlite 相对路径问题）
    DATABASE_URL: str = f"sqlite+aiosqlite:///{Path(__file__).parent.parent / 'data' / 'omniagent.db'}"

    # 记忆配置
    MAX_CONTEXT_MESSAGES: int = 20
    MAX_CONTEXT_TOKENS: int = 6000  # 约 6000 tokens，预留空间给 system prompt
    CONTEXT_SUMMARY_THRESHOLD: int = 15

    # 工具配置
    ALLOWED_PATHS: List[str] = [
        "E:/agent-framework",
        "E:/workbuddy",
        "D:/gongzuo",
        "D:/000",
        "D:/",
    ]
    BLOCKED_PATHS: List[str] = ["C:/Windows", "C:/Program Files", "C:/Program Files (x86)"]
    BASH_TIMEOUT: int = 30

    # 安全
    SECRET_KEY: str = "dev-secret-change-in-production"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
settings.DATA_DIR.mkdir(exist_ok=True)
