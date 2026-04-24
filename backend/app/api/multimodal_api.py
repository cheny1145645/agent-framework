"""
多模态能力 API
提供图像生成、文档生成、深度研究等能力的专用接口
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List

from app.core.tools.image_tool import ImageGenTool
from app.core.tools.doc_generator_tool import PPTGenerateTool, WordGenerateTool, ExcelGenerateTool
from app.core.tools.research_tool import DeepResearchTool, WebCompareTool, FactCheckTool
from app.core.tools.multimodal_coordinator import MultimodalCoordinator, ContentSummaryTool

router = APIRouter(prefix="/multimodal", tags=["multimodal"])

# ============ 工具单例（避免每次请求创建新实例） ============
_tool_instances = {}


def _get_tool_instance(tool_class):
    """获取工具实例（单例模式）"""
    tool_name = tool_class.__name__
    if tool_name not in _tool_instances:
        _tool_instances[tool_name] = tool_class()
    return _tool_instances[tool_name]


# ============ 图像生成 ============

class ImageGenRequest(BaseModel):
    prompt: str
    size: str = "1024x1024"
    style: str = "vivid"
    n: int = 1
    output_dir: Optional[str] = None


@router.post("/image/generate")
async def generate_image(req: ImageGenRequest):
    """生成图像"""
    tool = _get_tool_instance(ImageGenTool)
    result = await tool.execute(
        prompt=req.prompt,
        size=req.size,
        style=req.style,
        n=req.n,
        output_dir=req.output_dir
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


# ============ 文档生成 ============

class PPTRequest(BaseModel):
    title: str
    subtitle: Optional[str] = None
    slides: List[dict]
    theme: str = "corporate"
    output_path: Optional[str] = None


@router.post("/document/ppt")
async def generate_ppt(req: PPTRequest):
    """生成 PowerPoint 演示文稿"""
    tool = _get_tool_instance(PPTGenerateTool)
    result = await tool.execute(
        title=req.title,
        subtitle=req.subtitle,
        slides=req.slides,
        theme=req.theme,
        output_path=req.output_path
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


class WordRequest(BaseModel):
    title: str
    content: str
    author: Optional[str] = None
    output_path: Optional[str] = None


@router.post("/document/word")
async def generate_word(req: WordRequest):
    """生成 Word 文档"""
    tool = _get_tool_instance(WordGenerateTool)
    result = await tool.execute(
        title=req.title,
        content=req.content,
        author=req.author,
        output_path=req.output_path
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


class ExcelRequest(BaseModel):
    title: str
    headers: List[str]
    rows: List[list]
    sheet_name: str = "Sheet1"
    output_path: Optional[str] = None


@router.post("/document/excel")
async def generate_excel(req: ExcelRequest):
    """生成 Excel 表格"""
    tool = _get_tool_instance(ExcelGenerateTool)
    result = await tool.execute(
        title=req.title,
        headers=req.headers,
        rows=req.rows,
        sheet_name=req.sheet_name,
        output_path=req.output_path
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


# ============ 深度研究 ============

class ResearchRequest(BaseModel):
    topic: str
    depth: str = "medium"
    angles: Optional[List[str]] = None
    output_format: str = "report"
    save_to_file: Optional[str] = None


@router.post("/research/deep")
async def deep_research(req: ResearchRequest):
    """执行深度研究，生成调研报告"""
    tool = _get_tool_instance(DeepResearchTool)
    result = await tool.execute(
        topic=req.topic,
        depth=req.depth,
        angles=req.angles,
        output_format=req.output_format,
        save_to_file=req.save_to_file
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


class CompareRequest(BaseModel):
    subjects: List[str]
    criteria: List[str]
    output_format: str = "both"


@router.post("/research/compare")
async def compare_analysis(req: CompareRequest):
    """对比分析"""
    tool = _get_tool_instance(WebCompareTool)
    result = await tool.execute(
        subjects=req.subjects,
        criteria=req.criteria,
        output_format=req.output_format
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


class FactCheckRequest(BaseModel):
    statement: str
    search_count: int = 5


@router.post("/research/fact-check")
async def fact_check(req: FactCheckRequest):
    """事实核查"""
    tool = _get_tool_instance(FactCheckTool)
    result = await tool.execute(
        statement=req.statement,
        search_count=req.search_count
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


# ============ 多模态编排 ============

class MultimodalRequest(BaseModel):
    request: str
    task_types: Optional[List[str]] = None
    params: Optional[dict] = None


@router.post("/coordinate")
async def coordinate_multimodal(req: MultimodalRequest):
    """多模态任务编排"""
    tool = _get_tool_instance(MultimodalCoordinator)
    result = await tool.execute(
        request=req.request,
        task_types=req.task_types,
        params=req.params
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


class SummaryRequest(BaseModel):
    content: str
    max_points: int = 5
    format: str = "bullet"


@router.post("/summary")
async def summarize_content(req: SummaryRequest):
    """内容摘要"""
    tool = _get_tool_instance(ContentSummaryTool)
    result = await tool.execute(
        content=req.content,
        max_points=req.max_points,
        format=req.format
    )
    return {
        "success": result.success,
        "output": result.output,
        "error": result.error,
        "duration_ms": round(result.duration_ms, 2)
    }


# ============ 能力概览 ============

@router.get("/capabilities")
async def list_capabilities():
    """列出所有多模态能力"""
    return {
        "capabilities": {
            "image_generation": {
                "name": "图像生成",
                "endpoint": "/multimodal/image/generate",
                "description": "根据文本描述生成图像"
            },
            "ppt_generation": {
                "name": "PPT生成",
                "endpoint": "/multimodal/document/ppt",
                "description": "生成 PowerPoint 演示文稿"
            },
            "word_generation": {
                "name": "Word文档",
                "endpoint": "/multimodal/document/word",
                "description": "生成 Word 文档"
            },
            "excel_generation": {
                "name": "Excel表格",
                "endpoint": "/multimodal/document/excel",
                "description": "生成 Excel 电子表格"
            },
            "deep_research": {
                "name": "深度研究",
                "endpoint": "/multimodal/research/deep",
                "description": "生成结构化调研报告"
            },
            "comparison": {
                "name": "对比分析",
                "endpoint": "/multimodal/research/compare",
                "description": "对比分析多个主题"
            },
            "fact_check": {
                "name": "事实核查",
                "endpoint": "/multimodal/research/fact-check",
                "description": "核查信息准确性"
            },
            "multimodal_coordinate": {
                "name": "多模态编排",
                "endpoint": "/multimodal/coordinate",
                "description": "一次性完成多种类型的输出"
            },
            "content_summary": {
                "name": "内容摘要",
                "endpoint": "/multimodal/summary",
                "description": "快速总结长文本"
            }
        }
    }
