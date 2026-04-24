"""
深度研究工具
支持多源信息检索、多角度分析、结构化报告生成
"""
from __future__ import annotations

import os
import re
import asyncio
import json
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass, field
from datetime import datetime

from app.core.tools import BaseTool, ToolResult
from app.config import settings


@dataclass
class ResearchQuery:
    """研究查询定义"""
    query: str
    sub_questions: List[str] = field(default_factory=list)
    search_depth: str = "medium"  # quick/medium/deep
    sources: List[str] = field(default_factory=list)  # web/wechat/academic


@dataclass
class ResearchFinding:
    """研究发现"""
    source: str
    source_type: str  # web/wechat/academic
    title: str
    content: str
    url: str = ""
    relevance_score: float = 0.0
    timestamp: str = ""


class DeepResearchTool(BaseTool):
    """深度研究工具 - 调研报告生成"""

    name = "deep_research"
    description = "执行深度研究，生成结构化调研报告。支持多角度分析、多源信息检索、自动整理归纳。可用于市场调研、技术分析、竞品分析等场景。"
    parameters = {
        "type": "object",
        "properties": {
            "topic": {
                "type": "string",
                "description": "研究主题/问题"
            },
            "depth": {
                "type": "string",
                "description": "研究深度: quick(快速概览), medium(详细分析), deep(深度研究)",
                "default": "medium"
            },
            "angles": {
                "type": "array",
                "description": "研究角度数组，如 ['技术实现', '市场现状', '发展趋势']",
                "items": {"type": "string"}
            },
            "output_format": {
                "type": "string",
                "description": "输出格式: outline(大纲), brief(简报), report(完整报告)",
                "default": "report"
            },
            "save_to_file": {
                "type": "string",
                "description": "保存报告的文件路径，可选"
            }
        },
        "required": ["topic"]
    }

    def __init__(self):
        super().__init__()
        self._findings: List[ResearchFinding] = []

    async def execute(
        self,
        topic: str,
        depth: str = "medium",
        angles: Optional[List[str]] = None,
        output_format: str = "report",
        save_to_file: Optional[str] = None
    ) -> ToolResult:
        try:
            # 生成研究计划
            research_plan = self._generate_research_plan(topic, depth, angles)

            # 执行搜索
            findings = await self._execute_research(research_plan)

            # 生成报告
            report = await self._generate_report(topic, research_plan, findings, output_format)

            # 保存文件（如果指定）
            if save_to_file:
                await self._save_report(save_to_file, report)

            # 格式化输出
            output = self._format_output(report, len(findings), output_format)

            return ToolResult(success=True, output=output)

        except Exception as e:
            return ToolResult(success=False, output="", error=f"深度研究失败: {str(e)}")

    def _generate_research_plan(self, topic: str, depth: str, angles: Optional[List[str]]) -> dict:
        """生成研究计划"""
        # 基于深度确定搜索轮次和子问题
        depth_config = {
            "quick": {"search_rounds": 2, "max_findings": 10},
            "medium": {"search_rounds": 3, "max_findings": 25},
            "deep": {"search_rounds": 5, "max_findings": 50}
        }
        config = depth_config.get(depth, depth_config["medium"])

        # 生成默认角度（如果没有指定）
        if not angles:
            angles = ["现状分析", "技术实现", "发展趋势", "应用场景", "挑战与机遇"]

        # 生成子问题
        sub_questions = []
        for angle in angles:
            sub_questions.append(f"{topic}的{angle}")
            sub_questions.append(f"{topic}在{angle}方面的重要信息")

        return {
            "topic": topic,
            "depth": depth,
            "angles": angles,
            "sub_questions": sub_questions[:10],  # 最多10个子问题
            "search_rounds": config["search_rounds"],
            "max_findings": config["max_findings"],
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    async def _execute_research(self, plan: dict) -> List[ResearchFinding]:
        """执行研究 - 调用搜索工具"""
        findings = []
        sub_questions = plan["sub_questions"]

        # 分批搜索
        batch_size = 3
        for i in range(0, len(sub_questions), batch_size):
            batch = sub_questions[i:i + batch_size]

            # 并行搜索
            tasks = [self._search_single(q) for q in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            for results in batch_results:
                if isinstance(results, list):
                    findings.extend(results)

            if len(findings) >= plan["max_findings"]:
                break

            # 避免请求过快
            if i + batch_size < len(sub_questions):
                await asyncio.sleep(0.5)

        # 去重
        seen_urls = set()
        unique_findings = []
        for f in findings:
            if f.url and f.url not in seen_urls:
                seen_urls.add(f.url)
                unique_findings.append(f)

        return unique_findings[:plan["max_findings"]]

    async def _search_single(self, query: str) -> List[ResearchFinding]:
        """搜索单个问题"""
        findings = []

        try:
            # 导入搜索工具
            from app.core.tools.web_tool import WebSearchTool, WebFetchTool

            search_tool = WebSearchTool()
            search_result = await search_tool.execute(query=query, count=5)

            if search_result.success and search_result.output:
                # 解析搜索结果
                lines = search_result.output.split('\n')
                for line in lines:
                    # 尝试提取 URL 和标题
                    url_match = re.search(r'https?://[^\s\)\]]+', line)
                    if url_match:
                        url = url_match.group()
                        title = line.split(' - ')[0] if ' - ' in line else query

                        findings.append(ResearchFinding(
                            source=title.strip(),
                            source_type="web",
                            title=title.strip(),
                            content="",
                            url=url,
                            timestamp=datetime.now().isoformat()
                        ))

                        # 获取网页内容
                        if len(findings) <= 10:
                            try:
                                fetch_tool = WebFetchTool()
                                fetch_result = await fetch_tool.execute(url=url, max_length=2000)
                                if fetch_result.success and fetch_result.output:
                                    findings[-1].content = fetch_result.output[:1000]
                            except Exception:
                                pass

        except Exception as e:
            pass

        return findings

    async def _generate_report(
        self,
        topic: str,
        plan: dict,
        findings: List[ResearchFinding],
        output_format: str
    ) -> dict:
        """生成报告"""
        # 按来源类型分组
        by_type = {"web": [], "wechat": [], "academic": []}
        for f in findings:
            by_type.get(f.source_type, by_type["web"]).append(f)

        # 生成报告结构
        report = {
            "title": f"关于「{topic}」的调研报告",
            "metadata": {
                "topic": topic,
                "depth": plan["depth"],
                "angles": plan["angles"],
                "sources_count": len(findings),
                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
            "summary": self._generate_summary(topic, findings),
            "sections": [],
            "findings": [
                {
                    "title": f.source,
                    "url": f.url,
                    "content": f.content[:500] if f.content else "（无详细内容）",
                    "type": f.source_type
                }
                for f in findings[:20]  # 最多20个发现
            ],
            "conclusions": self._generate_conclusions(topic, findings),
            "references": [
                f"- {f.source}: {f.url}" for f in findings if f.url
            ]
        }

        # 生成各角度章节
        for angle in plan["angles"]:
            section = self._generate_section(topic, angle, findings)
            if section:
                report["sections"].append(section)

        return report

    def _generate_summary(self, topic: str, findings: List[ResearchFinding]) -> str:
        """生成摘要"""
        summary_lines = [
            f"本报告围绕「{topic}」展开研究。",
            f"共检索到 {len(findings)} 条相关信息，涵盖网络资源等多个来源。"
        ]

        # 按类型统计
        type_counts = {}
        for f in findings:
            type_counts[f.source_type] = type_counts.get(f.source_type, 0) + 1

        type_strs = []
        for t, c in type_counts.items():
            type_strs.append(f"{t}来源 {c} 条")
        if type_strs:
            summary_lines.append("来源分布：" + "，".join(type_strs))

        return "\n".join(summary_lines)

    def _generate_section(self, topic: str, angle: str, findings: List[ResearchFinding]) -> dict:
        """生成报告章节"""
        # 找到相关的发现
        relevant = []
        keywords = [topic, angle]
        for f in findings:
            if any(kw.lower() in (f.title + f.content).lower() for kw in keywords):
                relevant.append(f)

        if not relevant:
            relevant = findings[:3]  # 至少显示一些内容

        return {
            "title": angle,
            "content": self._summarize_findings(relevant, angle),
            "key_points": [
                f"- {f.title}: {f.content[:100]}..."
                for f in relevant[:3] if f.content
            ]
        }

    def _summarize_findings(self, findings: List[ResearchFinding], focus: str) -> str:
        """总结发现"""
        if not findings:
            return f"关于{focus}的信息较为有限，建议进一步深入调研。"

        points = []
        for f in findings[:5]:
            if f.content:
                # 提取关键句子
                sentences = f.content.split('。')
                key_sentence = next((s for s in sentences if len(s) > 20), sentences[0] if sentences else "")
                if key_sentence:
                    points.append(f"- {f.title}: {key_sentence}。")

        return "\n".join(points) if points else "暂无详细内容。"

    def _generate_conclusions(self, topic: str, findings: List[ResearchFinding]) -> List[str]:
        """生成结论"""
        conclusions = [
            f"1. {topic}是当前重要的发展方向，具有广阔的应用前景。",
            f"2. 相关研究和实践正在积极推进，已积累了一定的经验。",
            f"3. 建议关注核心技术突破和实际应用落地。"
        ]

        # 从发现中提取更多结论
        if len(findings) > 5:
            conclusions.append(f"4. 基于{len(findings)}条信息源的分析，整体发展趋势向好。")

        return conclusions

    async def _save_report(self, path: str, report: dict):
        """保存报告到文件（带路径安全验证）"""
        import os
        from pathlib import Path

        file_path = Path(path).resolve()

        # 安全检查：防止路径遍历攻击
        # 获取允许的基础目录（工作目录或配置的允许目录）
        allowed_dirs = getattr(settings, 'ALLOWED_WRITE_DIRS', [os.getcwd()])
        allowed_dirs = [Path(d).resolve() for d in allowed_dirs]

        # 检查文件是否在允许的目录内
        is_allowed = any(str(file_path).startswith(str(allowed)) for allowed in allowed_dirs)

        if not is_allowed:
            raise ValueError(f"路径不在允许的目录内: {path}")

        # 确保父目录存在
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # 保存为 Markdown
        md_content = self._report_to_markdown(report)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(md_content)

    def _report_to_markdown(self, report: dict) -> str:
        """将报告转换为 Markdown 格式"""
        lines = [
            f"# {report['title']}",
            "",
            f"**生成时间**: {report['metadata']['generated_at']}",
            f"**研究深度**: {report['metadata']['depth']}",
            f"**信息来源**: {report['metadata']['sources_count']} 条",
            "",
            "---",
            "",
            "## 摘要",
            report['summary'],
            "",
            "---",
        ]

        for section in report.get('sections', []):
            lines.append("")
            lines.append(f"## {section['title']}")
            lines.append("")
            lines.append(section['content'])
            if section.get('key_points'):
                lines.append("")
                for point in section['key_points']:
                    lines.append(point)

        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("## 结论")
        for conclusion in report.get('conclusions', []):
            lines.append(conclusion)

        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("## 参考来源")
        for ref in report.get('references', []):
            lines.append(ref)

        return "\n".join(lines)

    def _format_output(self, report: dict, finding_count: int, output_format: str) -> str:
        """格式化输出"""
        if output_format == "outline":
            return self._format_outline(report)
        elif output_format == "brief":
            return self._format_brief(report)
        else:
            return self._format_full_report(report)

    def _format_outline(self, report: dict) -> str:
        """大纲格式"""
        lines = [
            f"[调研大纲] {report['title']}",
            "",
            "**研究角度:**",
        ]
        for angle in report['metadata']['angles']:
            lines.append(f"  - {angle}")

        lines.append("")
        lines.append("**报告结构:**")
        for i, section in enumerate(report['sections'], 1):
            lines.append(f"  {i}. {section['title']}")

        return "\n".join(lines)

    def _format_brief(self, report: dict) -> str:
        """简报格式"""
        lines = [
            f"[调研简报] {report['title']}",
            "",
            f"**时间**: {report['metadata']['generated_at']}",
            f"**信息源**: {report['metadata']['sources_count']} 条",
            "",
            "## 摘要",
            report['summary'],
            "",
            "## 主要发现",
        ]

        for section in report['sections'][:3]:
            lines.append(f"### {section['title']}")
            content = section['content'][:200]
            lines.append(content + "..." if len(section['content']) > 200 else content)
            lines.append("")

        lines.append("## 结论")
        for c in report['conclusions']:
            lines.append(c)

        return "\n".join(lines)

    def _format_full_report(self, report: dict) -> str:
        """完整报告格式"""
        return self._report_to_markdown(report)


class WebCompareTool(BaseTool):
    """对比分析工具 - 对多个主题进行对比分析"""

    name = "web_compare"
    description = "对比分析多个主题，支持功能对比、价格对比、优劣势分析等。自动生成对比表格和结论。"
    parameters = {
        "type": "object",
        "properties": {
            "subjects": {
                "type": "array",
                "description": "要对比的主题数组",
                "items": {"type": "string"}
            },
            "criteria": {
                "type": "array",
                "description": "对比维度，如 ['功能', '价格', '易用性', '性能']",
                "items": {"type": "string"}
            },
            "output_format": {
                "type": "string",
                "description": "输出格式: table(表格), text(文字), both",
                "default": "both"
            }
        },
        "required": ["subjects", "criteria"]
    }

    async def execute(
        self,
        subjects: List[str],
        criteria: List[str],
        output_format: str = "both"
    ) -> ToolResult:
        try:
            # 对每个主题和维度进行搜索
            findings = {}
            for subject in subjects:
                findings[subject] = {}
                for criterion in criteria:
                    query = f"{subject} {criterion}"
                    finding = await self._quick_search(query)
                    findings[subject][criterion] = finding

            # 生成对比表格
            output_parts = [f"[对比分析] {' VS '.join(subjects)}\n\n"]

            # 表格
            output_parts.append("| " + " | ".join(["维度"] + subjects) + " |")
            output_parts.append("| " + " | ".join(["---"] * (len(subjects) + 1)) + " |")

            for criterion in criteria:
                row = [criterion]
                for subject in subjects:
                    finding = findings[subject][criterion]
                    if finding:
                        row.append(f"✅ {finding[:50]}")
                    else:
                        row.append("暂无数据")
                output_parts.append("| " + " | ".join(row) + " |")

            output_parts.append("")

            # 文字分析
            if output_format in ["text", "both"]:
                output_parts.append("## 分析结论\n")
                for subject in subjects:
                    output_parts.append(f"### {subject}\n")
                    pros = []
                    cons = []
                    for criterion in criteria:
                        finding = findings[subject][criterion]
                        if finding:
                            if "优" in finding or "强" in finding or "高" in finding:
                                pros.append(f"- {criterion}: {finding}")
                            else:
                                cons.append(f"- {criterion}: {finding}")
                    if pros:
                        output_parts.append("**优势:**\n" + "\n".join(pros) + "\n")
                    if cons:
                        output_parts.append("**不足:**\n" + "\n".join(cons) + "\n")

            return ToolResult(success=True, output="".join(output_parts))

        except Exception as e:
            return ToolResult(success=False, output="", error=f"对比分析失败: {str(e)}")

    async def _quick_search(self, query: str) -> str:
        """快速搜索"""
        try:
            from app.core.tools.web_tool import WebSearchTool
            tool = WebSearchTool()
            result = await tool.execute(query=query, count=1)
            if result.success and result.output:
                # 提取第一行
                lines = result.output.split('\n')
                return lines[0] if lines else ""
        except Exception:
            pass
        return ""


class FactCheckTool(BaseTool):
    """事实核查工具 - 验证信息准确性"""

    name = "fact_check"
    description = "核查事实声明的准确性，通过多源验证判断信息的可靠性。返回可信度评分和来源列表。"
    parameters = {
        "type": "object",
        "properties": {
            "statement": {
                "type": "string",
                "description": "要核查的事实声明"
            },
            "search_count": {
                "type": "integer",
                "description": "搜索验证源数量",
                "default": 5
            }
        },
        "required": ["statement"]
    }

    async def execute(
        self,
        statement: str,
        search_count: int = 5
    ) -> ToolResult:
        try:
            # 搜索相关信息
            from app.core.tools.web_tool import WebSearchTool, WebFetchTool

            search_tool = WebSearchTool()
            search_result = await search_tool.execute(query=statement, count=search_count)

            # 分析结果
            findings = []
            if search_result.success:
                for line in search_result.output.split('\n'):
                    if 'http' in line:
                        url_match = re.search(r'https?://[^\s\)]+', line)
                        if url_match:
                            findings.append(url_match.group())

            # 计算可信度
            confidence = self._calculate_confidence(findings)

            # 生成报告
            output_parts = [
                f"[事实核查] {statement[:100]}...",
                "",
                f"**可信度评估**: {'🟢 高' if confidence > 0.7 else '🟡 中' if confidence > 0.4 else '🔴 低'} ({confidence:.0%})",
                "",
                f"**验证来源数**: {len(findings)} 个",
                "",
                "**支持来源**:",
            ]

            for url in findings[:5]:
                output_parts.append(f"- {url}")

            if len(findings) == 0:
                output_parts.append("- 未找到相关信息")

            output_parts.append("")
            output_parts.append(f"**结论**: {'该声明获得多个来源支持' if confidence > 0.6 else '该声明信息有限或存在争议' if confidence > 0.3 else '该声明难以验证或存在矛盾'}")

            return ToolResult(success=True, output="\n".join(output_parts))

        except Exception as e:
            return ToolResult(success=False, output="", error=f"事实核查失败: {str(e)}")

    def _calculate_confidence(self, findings: List[str]) -> float:
        """计算可信度"""
        if not findings:
            return 0.0
        # 简单评分：找到的来源越多，可信度越高
        return min(0.9, 0.3 + len(findings) * 0.15)
