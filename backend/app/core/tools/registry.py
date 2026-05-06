"""
工具注册表：统一管理所有内置工具
"""
from __future__ import annotations

from typing import Optional

from app.core.tools import BaseTool
from app.core.tools.file_tool import FileReadTool, FileWriteTool
from app.core.tools.bash_tool import BashTool
from app.core.tools.mcp_search import MCPSearchTool
from app.core.tools.web_tool import WebFetchTool, WebSearchTool
from app.core.tools.delegate_tool import DelegateTaskTool
# 新增：图像生成
from app.core.tools.image_tool import ImageGenTool, ImageVariateTool
# 新增：文档生成
from app.core.tools.doc_generator_tool import PPTGenerateTool, WordGenerateTool, ExcelGenerateTool
# 新增：批量文件操作
from app.core.tools.file_batch_tool import (
    FileSearchTool, FileBatchReadTool, FileBatchWriteTool,
    FileRenameTool, FileStatsTool
)
# 新增：深度研究
from app.core.tools.research_tool import DeepResearchTool, WebCompareTool, FactCheckTool
# 新增：多模态编排
from app.core.tools.multimodal_coordinator import (
    MultimodalCoordinator, ContentSummaryTool, TranslationTool
)


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, BaseTool] = {}
        self._register_builtins()

    def _register_builtins(self):
        """注册内置工具"""
        # 基础工具
        builtins = [
            FileReadTool(),
            FileWriteTool(),
            BashTool(),
            MCPSearchTool(),
            WebSearchTool(),
            WebFetchTool(),
            DelegateTaskTool(),
        ]

        # 图像生成工具
        image_tools = [
            ImageGenTool(),
            ImageVariateTool(),
        ]

        # 文档生成工具
        doc_tools = [
            PPTGenerateTool(),
            WordGenerateTool(),
            ExcelGenerateTool(),
        ]

        # 批量文件工具
        file_batch_tools = [
            FileSearchTool(),
            FileBatchReadTool(),
            FileBatchWriteTool(),
            FileRenameTool(),
            FileStatsTool(),
        ]

        # 深度研究工具
        research_tools = [
            DeepResearchTool(),
            WebCompareTool(),
            FactCheckTool(),
        ]

        # 多模态编排工具
        multimodal_tools = [
            MultimodalCoordinator(),
            ContentSummaryTool(),
            TranslationTool(),
        ]

        # 注册所有工具
        all_tools = (
            builtins +
            image_tools +
            doc_tools +
            file_batch_tools +
            research_tools +
            multimodal_tools
        )

        for tool in all_tools:
            self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)

    def list_tools(self) -> list[dict]:
        return [
            {"name": t.name, "description": t.description, "parameters": t.parameters}
            for t in self._tools.values()
        ]

    def list_tools_by_category(self) -> dict:
        """按类别列出工具"""
        categories = {
            "基础工具": ["file_read", "file_write", "bash_command"],
            "搜索工具": ["web_search", "web_fetch", "mcp_search"],
            "Agent协作": ["delegate_task"],
            "图像生成": ["image_generate", "image_variate"],
            "文档生成": ["ppt_generate", "word_generate", "excel_generate"],
            "文件操作": ["file_search", "file_batch_read", "file_batch_write", "file_batch_rename", "file_stats"],
            "深度研究": ["deep_research", "web_compare", "fact_check"],
            "多模态编排": ["multimodal_coordinate", "content_summary", "translate"],
        }

        result = {}
        for category, tool_names in categories.items():
            result[category] = [
                {"name": t.name, "description": t.description}
                for name in tool_names
                if (t := self._tools.get(name))
            ]
        return result

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool


# 全局单例
tool_registry = ToolRegistry()
