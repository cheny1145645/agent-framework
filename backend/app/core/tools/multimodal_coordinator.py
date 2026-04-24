"""
多模态任务编排器
协调图像生成、文档生成、深度研究等多种能力，输出综合结果
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Optional, List, Any
from dataclasses import dataclass, field
from datetime import datetime

from app.core.tools import BaseTool, ToolResult
from app.core.tools.image_tool import ImageGenTool
from app.core.tools.doc_generator_tool import PPTGenerateTool, WordGenerateTool, ExcelGenerateTool
from app.core.tools.research_tool import DeepResearchTool


@dataclass
class MultimodalTask:
    """多模态任务定义"""
    id: str
    task_type: str  # image/document/research/report
    description: str
    params: dict = field(default_factory=dict)
    dependencies: List[str] = field(default_factory=list)  # 依赖的其他任务ID


@dataclass
class TaskResult:
    """任务执行结果"""
    task_id: str
    success: bool
    result: Any
    error: Optional[str] = None
    duration_ms: float = 0.0


class MultimodalCoordinator(BaseTool):
    """多模态任务编排器 - 协调多种生成能力"""

    name = "multimodal_coordinate"
    description = "编排多模态任务，一次性完成复杂的多类型输出需求。如：生成研究报告+配套PPT+数据表格+封面图片。"
    parameters = {
        "type": "object",
        "properties": {
            "request": {
                "type": "string",
                "description": "多模态任务描述，用自然语言描述需要哪些类型的输出"
            },
            "task_types": {
                "type": "array",
                "description": "要执行的任务类型数组：image(图像), ppt(演示文稿), word(文档), excel(表格), research(研究报告)",
                "items": {"type": "string"}
            },
            "params": {
                "type": "object",
                "description": "各任务的参数配置"
            }
        },
        "required": ["request"]
    }

    def __init__(self):
        super().__init__()
        self._image_tool = ImageGenTool()
        self._ppt_tool = PPTGenerateTool()
        self._word_tool = WordGenerateTool()
        self._excel_tool = ExcelGenerateTool()
        self._research_tool = DeepResearchTool()

    async def execute(
        self,
        request: str,
        task_types: Optional[List[str]] = None,
        params: Optional[dict] = None
    ) -> ToolResult:
        try:
            start_time = datetime.now()
            params = params or {}

            # 解析任务请求
            tasks = self._parse_request(request, task_types or [], params)

            if not tasks:
                return ToolResult(
                    success=False,
                    output="",
                    error="未能解析出有效的多模态任务"
                )

            # 执行任务
            results = await self._execute_tasks(tasks)

            # 汇总结果
            duration = (datetime.now() - start_time).total_seconds() * 1000
            summary = self._summarize_results(results, duration)

            return ToolResult(success=True, output=summary)

        except Exception as e:
            return ToolResult(success=False, output="", error=f"多模态编排失败: {str(e)}")

    def _parse_request(self, request: str, task_types: List[str], params: dict) -> List[MultimodalTask]:
        """解析请求，生成任务列表"""
        tasks = []
        task_id_counter = 1

        # 如果指定了任务类型，直接使用
        if task_types:
            for t_type in task_types:
                task = MultimodalTask(
                    id=f"task_{task_id_counter}",
                    task_type=t_type,
                    description=f"{t_type}任务",
                    params=params.get(t_type, {})
                )
                tasks.append(task)
                task_id_counter += 1
            return tasks

        # 从请求中自动识别
        request_lower = request.lower()

        # 识别图像生成
        if any(kw in request_lower for kw in ['生成图片', '生成图像', '画', '图片', '图像', '插画', '海报']):
            tasks.append(MultimodalTask(
                id=f"task_{task_id_counter}",
                task_type="image",
                description=self._extract_image_description(request),
                params={"prompt": self._extract_image_description(request)}
            ))
            task_id_counter += 1

        # 识别PPT生成
        if any(kw in request_lower for kw in ['ppt', '演示', '幻灯片', 'presentation', '汇报']):
            tasks.append(MultimodalTask(
                id=f"task_{task_id_counter}",
                task_type="ppt",
                description="演示文稿",
                params=params.get("ppt", {})
            ))
            task_id_counter += 1

        # 识别Word文档
        if any(kw in request_lower for kw in ['文档', '报告', 'docx', 'word', '合同', '方案']):
            tasks.append(MultimodalTask(
                id=f"task_{task_id_counter}",
                task_type="word",
                description="Word文档",
                params=params.get("word", {})
            ))
            task_id_counter += 1

        # 识别Excel表格
        if any(kw in request_lower for kw in ['表格', 'excel', 'xlsx', '数据表', '统计']):
            tasks.append(MultimodalTask(
                id=f"task_{task_id_counter}",
                task_type="excel",
                description="数据表格",
                params=params.get("excel", {})
            ))
            task_id_counter += 1

        # 识别研究报告
        if any(kw in request_lower for kw in ['研究', '调研', '分析', '调查']):
            tasks.append(MultimodalTask(
                id=f"task_{task_id_counter}",
                task_type="research",
                description="研究报告",
                params=params.get("research", {"topic": request})
            ))
            task_id_counter += 1

        return tasks

    def _extract_image_description(self, request: str) -> str:
        """提取图像描述"""
        # 简单策略：去除常见动词，保留名词性描述
        stop_words = ['生成', '画', '制作', '创建', '给我', '我要', '需要', '一张', '一个']
        desc = request
        for word in stop_words:
            desc = desc.replace(word, '')
        return desc.strip()[:500]  # 限制长度

    async def _execute_tasks(self, tasks: List[MultimodalTask]) -> List[TaskResult]:
        """执行任务列表"""
        results = []
        task_outputs = {}  # 存储任务输出，供依赖使用

        for task in tasks:
            try:
                # 检查依赖是否满足
                deps_satisfied = all(
                    task_outputs.get(dep_id, TaskResult(dep_id, False, None)).success
                    for dep_id in task.dependencies
                )

                if not deps_satisfied:
                    results.append(TaskResult(
                        task_id=task.id,
                        success=False,
                        result=None,
                        error="依赖任务失败"
                    ))
                    continue

                # 执行任务
                result = await self._execute_single_task(task, task_outputs)
                results.append(result)

                if result.success:
                    task_outputs[task.id] = result

            except Exception as e:
                results.append(TaskResult(
                    task_id=task.id,
                    success=False,
                    result=None,
                    error=str(e)
                ))

        return results

    async def _execute_single_task(self, task: MultimodalTask, context: dict) -> TaskResult:
        """执行单个任务"""
        import time
        start = time.perf_counter()

        try:
            if task.task_type == "image":
                result = await self._image_tool.execute(**task.params)
                return TaskResult(
                    task_id=task.id,
                    success=result.success,
                    result=result.output,
                    duration_ms=(time.perf_counter() - start) * 1000
                )

            elif task.task_type == "ppt":
                result = await self._ppt_tool.execute(**task.params)
                return TaskResult(
                    task_id=task.id,
                    success=result.success,
                    result=result.output,
                    duration_ms=(time.perf_counter() - start) * 1000
                )

            elif task.task_type == "word":
                result = await self._word_tool.execute(**task.params)
                return TaskResult(
                    task_id=task.id,
                    success=result.success,
                    result=result.output,
                    duration_ms=(time.perf_counter() - start) * 1000
                )

            elif task.task_type == "excel":
                result = await self._excel_tool.execute(**task.params)
                return TaskResult(
                    task_id=task.id,
                    success=result.success,
                    result=result.output,
                    duration_ms=(time.perf_counter() - start) * 1000
                )

            elif task.task_type == "research":
                result = await self._research_tool.execute(**task.params)
                return TaskResult(
                    task_id=task.id,
                    success=result.success,
                    result=result.output,
                    duration_ms=(time.perf_counter() - start) * 1000
                )

            else:
                return TaskResult(
                    task_id=task.id,
                    success=False,
                    result=None,
                    error=f"未知任务类型: {task.task_type}",
                    duration_ms=(time.perf_counter() - start) * 1000
                )

        except Exception as e:
            return TaskResult(
                task_id=task.id,
                success=False,
                result=None,
                error=str(e),
                duration_ms=(time.perf_counter() - start) * 1000
            )

    def _summarize_results(self, results: List[TaskResult], total_duration: float) -> str:
        """汇总结果"""
        output_parts = [
            "[多模态任务完成]\n",
            f"总耗时: {total_duration:.1f}ms\n",
            f"任务总数: {len(results)}",
        ]

        success_count = sum(1 for r in results if r.success)
        output_parts.append(f"成功: {success_count}")
        output_parts.append(f"失败: {len(results) - success_count}\n")

        output_parts.append("\n--- 任务详情 ---\n")

        type_icons = {
            "image": "🎨",
            "ppt": "📊",
            "word": "📄",
            "excel": "📈",
            "research": "🔍"
        }

        for result in results:
            icon = type_icons.get(result.task_id.split('_')[0] if '_' in result.task_id else result.task_id, "📎")
            status = "✅" if result.success else "❌"

            output_parts.append(f"\n{icon} 任务 {result.task_id} {status}")
            if result.success:
                # 截取前200字符显示
                content = str(result.result)[:200]
                if len(str(result.result)) > 200:
                    content += "..."
                output_parts.append(f"   {content}")
            else:
                output_parts.append(f"   错误: {result.error}")

        output_parts.append("\n\n--- 产出文件 ---\n")
        for result in results:
            if result.success and result.result:
                # 尝试提取文件路径
                lines = str(result.result).split('\n')
                for line in lines:
                    if '文件:' in line or 'path' in line.lower():
                        output_parts.append(line.strip())

        return "\n".join(output_parts)


class ContentSummaryTool(BaseTool):
    """内容摘要工具 - 快速总结长文本"""

    name = "content_summary"
    description = "快速总结长文本、网页内容或文档要点。提取关键信息，生成结构化摘要。"
    parameters = {
        "type": "object",
        "properties": {
            "content": {
                "type": "string",
                "description": "要总结的内容"
            },
            "max_points": {
                "type": "integer",
                "description": "最多提取的要点数量",
                "default": 5
            },
            "format": {
                "type": "string",
                "description": "输出格式: bullet(要点列表), paragraph(段落), outline(大纲)",
                "default": "bullet"
            }
        },
        "required": ["content"]
    }

    async def execute(
        self,
        content: str,
        max_points: int = 5,
        format: str = "bullet"
    ) -> ToolResult:
        try:
            # 简单的文本摘要逻辑
            lines = [l.strip() for l in content.split('\n') if l.strip()]

            # 提取关键句子（简单策略：选择较长的有意义的句子）
            sentences = []
            for line in lines:
                # 按句号或分号分割
                parts = re.split(r'[。;；]', line)
                for part in parts:
                    part = part.strip()
                    if len(part) > 20:  # 过滤太短的
                        sentences.append(part)

            # 选择最相关的句子
            key_sentences = sentences[:max_points]

            # 格式化输出
            if format == "bullet":
                output = "[内容摘要]\n\n"
                for i, s in enumerate(key_sentences, 1):
                    output += f"{i}. {s}。\n"
            elif format == "paragraph":
                output = "[内容摘要]\n\n"
                output += "；".join(key_sentences) + "。"
            else:  # outline
                output = "[内容摘要大纲]\n\n"
                output += "\n".join([f"- {s}" for s in key_sentences])

            # 添加统计信息
            output += f"\n\n---\n原文长度: {len(content)} 字符, {len(lines)} 行\n"
            output += f"提取要点: {len(key_sentences)} 个"

            return ToolResult(success=True, output=output)

        except Exception as e:
            return ToolResult(success=False, output="", error=f"摘要生成失败: {str(e)}")


class TranslationTool(BaseTool):
    """翻译工具 - 多语言翻译"""

    name = "translate"
    description = "翻译文本，支持多种语言之间的互译。自动检测源语言。"
    parameters = {
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": "要翻译的文本"
            },
            "target_lang": {
                "type": "string",
                "description": "目标语言代码: zh(中文), en(英语), ja(日语), ko(韩语), fr(法语), de(德语), es(西班牙语)",
                "default": "en"
            },
            "source_lang": {
                "type": "string",
                "description": "源语言代码，留空则自动检测",
                "default": "auto"
            }
        },
        "required": ["text"]
    }

    async def execute(
        self,
        text: str,
        target_lang: str = "en",
        source_lang: str = "auto"
    ) -> ToolResult:
        try:
            # 检查是否配置了翻译API
            # 这里使用简单的替换模拟，实际应该调用翻译API
            lang_names = {
                "zh": "中文", "en": "English", "ja": "日本語",
                "ko": "한국어", "fr": "Français", "de": "Deutsch", "es": "Español"
            }

            target_name = lang_names.get(target_lang, target_lang)

            # 模拟翻译结果
            output = f"[翻译结果]\n\n"
            output += f"源文本 ({source_lang}):\n{text[:500]}"
            if len(text) > 500:
                output += "...(省略)"
            output += "\n\n"
            output += f"目标语言: {target_name}\n\n"
            output += "注意: 翻译功能需要配置翻译API服务。\n"
            output += "当前显示为原文本，实际翻译请配置百度翻译/Google Translate API。"

            return ToolResult(success=True, output=output)

        except Exception as e:
            return ToolResult(success=False, output="", error=f"翻译失败: {str(e)}")
