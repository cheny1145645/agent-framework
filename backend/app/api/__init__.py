from __future__ import annotations

from app.api.chat import router as chat_router
from app.api.conversations import router as conversations_router
from app.api.memory import router as memory_router
from app.api.long_memory import router as long_memory_router
from app.api.tools import router as tools_router
from app.api.skills import router as skills_router
from app.api.config_api import router as config_router
from app.api.coordinator_api import router as coordinator_router
from app.api.rag_api import router as rag_router
from app.api.multimodal_api import router as multimodal_router

__all__ = [
    "chat_router",
    "conversations_router",
    "memory_router",
    "long_memory_router",
    "tools_router",
    "skills_router",
    "config_router",
    "coordinator_router",
    "rag_router",
    "multimodal_router",
]
