"""
文档生成工具 - PPT/Word/Excel
支持生成专业的商业文档、研究报告、数据表格
"""
from __future__ import annotations

import os
import json
import asyncio
from pathlib import Path
from typing import Optional, Any
from app.core.tools import BaseTool, ToolResult
from app.config import settings


class PPTGenerateTool(BaseTool):
    """PPT/演示文稿生成工具"""

    name = "ppt_generate"
    description = "生成 PowerPoint 演示文稿。支持自定义主题、布局、图表、内容。可用于商业提案、培训课件、学术报告、工作汇报等场景。"
    parameters = {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "演示文稿标题"
            },
            "subtitle": {
                "type": "string",
                "description": "副标题/主题说明"
            },
            "slides": {
                "type": "array",
                "description": "幻灯片内容数组，每项包含 title 和 content",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "content": {"type": "string"},
                        "layout": {"type": "string", "description": "布局类型: title_only, two_content, image_left"}
                    }
                }
            },
            "theme": {
                "type": "string",
                "description": "主题风格：corporate(企业蓝), academic(学术), creative(创意), minimal(简约)",
                "default": "corporate"
            },
            "output_path": {
                "type": "string",
                "description": "输出文件路径，如不指定则生成到 workspace"
            }
        },
        "required": ["title", "slides"]
    }

    async def execute(
        self,
        title: str,
        slides: list,
        subtitle: Optional[str] = None,
        theme: str = "corporate",
        output_path: Optional[str] = None
    ) -> ToolResult:
        try:
            # 生成文件路径
            if output_path:
                file_path = Path(output_path)
            else:
                workspace = Path(os.getcwd())
                filename = f"{title[:20]}_{len(slides)}slides.pptx"
                filename = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)
                file_path = workspace / "generated-docs" / filename

            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 生成 PPT
            generated_path = await self._generate_pptx(
                title=title,
                subtitle=subtitle,
                slides=slides,
                theme=theme,
                output_path=str(file_path)
            )

            return ToolResult(
                success=True,
                output=f"[PPT 生成成功]\n\n文件: {generated_path}\n标题: {title}\n幻灯片数: {len(slides)}\n主题: {theme}\n\n已生成的幻灯片:\n" + "\n".join([f"{i+1}. {s.get('title', '无标题')}" for i, s in enumerate(slides)])
            )

        except Exception as e:
            return ToolResult(success=False, output="", error=f"PPT 生成失败: {str(e)}")

    async def _generate_pptx(
        self,
        title: str,
        subtitle: Optional[str],
        slides: list,
        theme: str,
        output_path: str
    ) -> str:
        """使用 pptxgenjs 生成 PPT"""
        try:
            # 检查 Node.js 环境
            import subprocess
            result = subprocess.run(['node', '--version'], capture_output=True, text=True)
            if result.returncode != 0:
                raise RuntimeError("Node.js 未安装")

            # 创建生成脚本
            script_content = self._build_pptx_script(title, subtitle, slides, theme, output_path)
            script_path = Path(output_path).parent / "_temp_ppt_gen.mjs"
            script_path.write_text(script_content, encoding='utf-8')

            # 执行生成
            proc = await asyncio.create_subprocess_exec(
                'node', str(script_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await proc.communicate()

            # 清理临时脚本
            script_path.unlink(missing_ok=True)

            if proc.returncode != 0:
                raise RuntimeError(stderr.decode() if stderr else "生成失败")

            return output_path

        except Exception as e:
            raise RuntimeError(f"PPT 生成错误: {str(e)}")

    def _build_pptx_script(self, title: str, subtitle: Optional[str], slides: list, theme: str, output_path: str) -> str:
        """构建 pptxgenjs 脚本（所有用户输入使用 json.dumps 转义防注入）"""
        # 主题配色
        themes = {
            "corporate": {"primary": "2563EB", "secondary": "3B82F6", "accent": "60A5FA"},
            "academic": {"primary": "1E3A5F", "secondary": "2D5A87", "accent": "4A90D9"},
            "creative": {"primary": "7C3AED", "secondary": "8B5CF6", "accent": "A78BFA"},
            "minimal": {"primary": "374151", "secondary": "6B7280", "accent": "9CA3AF"}
        }
        colors = themes.get(theme, themes["corporate"])

        # 构建幻灯片数据
        slides_data = []
        for i, slide in enumerate(slides):
            slides_data.append({
                "title": slide.get("title", ""),
                "content": slide.get("content", ""),
                "layout": slide.get("layout", "two_content")
            })

        # 安全转义：所有用户输入必须用 json.dumps 转义，防止 JS 注入
        safe_title = json.dumps(title)
        safe_subtitle = json.dumps(subtitle) if subtitle else None
        safe_output_path = json.dumps(output_path)

        # 构建 JS 脚本（用户输入通过 json.dumps 注入，无注入风险）
        script_parts = [
            "import { Presentation } from 'pptxgenjs';",
            "import { writeFile } from 'fs/promises';",
            "",
            "const pres = new Presentation();",
            f"const theme = {json.dumps(colors)};",
            f"const slidesData = {json.dumps(slides_data)};",
            "",
            "// 设置主题色",
            "pres.layout = 'LAYOUT_16x9';",
            f"pres.title = {safe_title};",
            "pres.author = 'OmniAgent';",
            "",
            "// 标题页",
            "const titleSlide = pres.addSlide();",
            f"titleSlide.addText({safe_title}, {{",
            "    x: 0.5, y: 2.0, w: 9, h: 1.5,",
            "    fontSize: 44, bold: true, color: theme.primary, align: 'center'",
            "}});"
        ]

        if subtitle:
            script_parts.append(
                f"titleSlide.addText({safe_subtitle}, {{"
                "    x: 0.5, y: 3.5, w: 9, h: 0.8,"
                "    fontSize: 24, color: theme.secondary, align: 'center'"
                "}});"
            )

        script_parts.extend([
            "",
            "// 内容页",
            "for (const slideData of slidesData) {",
            "    const slide = pres.addSlide();",
            "    slide.background = { fill: 'FFFFFF' };",
            "",
            "    // 标题栏",
            "    slide.addShape(pres.ShapeType.rect, {",
            "        x: 0, y: 0, w: 10, h: 0.9,",
            "        fill: { color: theme.primary }",
            "    });",
            "",
            "    slide.addText(slideData.title, {",
            "        x: 0.5, y: 0.2, w: 9, h: 0.5,",
            "        fontSize: 24, bold: true, color: 'FFFFFF'",
            "    });",
            "",
            "    // 内容",
            "    if (slideData.content) {",
            "        slide.addText(slideData.content, {",
            "            x: 0.5, y: 1.2, w: 9, h: 4,",
            "            fontSize: 16, color: '374151', valign: 'top'",
            "        });",
            "    }",
            "}",
            "",
            f"await writeFile({safe_output_path}, await pres.write({{ blobType: 'nodebuffer' }}));",
            f"console.log('PPT generated:', {safe_output_path});"
        ])

        return "\n".join(script_parts)


class WordGenerateTool(BaseTool):
    """Word 文档生成工具"""

    name = "word_generate"
    description = "生成 Word 文档（.docx）。支持标题层级、段落、表格、列表等格式。可用于报告、合同、简历、论文等场景。"
    parameters = {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "文档标题"
            },
            "content": {
                "type": "string",
                "description": "文档正文内容，支持 Markdown 格式（## 标题、**加粗**、- 列表等）"
            },
            "author": {
                "type": "string",
                "description": "作者姓名"
            },
            "output_path": {
                "type": "string",
                "description": "输出文件路径"
            }
        },
        "required": ["title", "content"]
    }

    async def execute(
        self,
        title: str,
        content: str,
        author: Optional[str] = None,
        output_path: Optional[str] = None
    ) -> ToolResult:
        try:
            if output_path:
                file_path = Path(output_path)
            else:
                workspace = Path(os.getcwd())
                filename = f"{title[:20]}.docx"
                filename = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)
                file_path = workspace / "generated-docs" / filename

            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 生成 Word 文档
            generated_path = await self._generate_docx(
                title=title,
                content=content,
                author=author,
                output_path=str(file_path)
            )

            return ToolResult(
                success=True,
                output=f"[Word 文档生成成功]\n\n文件: {generated_path}\n标题: {title}\n作者: {author or '未指定'}\n\n文档已生成，可以直接下载使用。"
            )

        except Exception as e:
            return ToolResult(success=False, output="", error=f"Word 文档生成失败: {str(e)}")

    async def _generate_docx(
        self,
        title: str,
        content: str,
        author: Optional[str],
        output_path: str
    ) -> str:
        """使用 python-docx 生成 Word 文档"""
        try:
            from docx import Document
            from docx.shared import Pt, RGBColor
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            import re

            doc = Document()
            doc.core_properties.title = title
            if author:
                doc.core_properties.author = author

            # 处理 Markdown 内容
            lines = content.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    continue

                # 标题处理
                if line.startswith('### '):
                    p = doc.add_heading(line[4:], level=3)
                elif line.startswith('## '):
                    p = doc.add_heading(line[3:], level=2)
                elif line.startswith('# '):
                    p = doc.add_heading(line[2:], level=1)
                # 列表处理
                elif line.startswith('- ') or line.startswith('* '):
                    p = doc.add_paragraph(line[2:], style='List Bullet')
                # 普通段落
                else:
                    # 处理加粗 **text**
                    parts = re.split(r'\*\*(.*?)\*\*', line)
                    p = doc.add_paragraph()
                    for i, part in enumerate(parts):
                        run = p.add_run(part)
                        if i % 2 == 1:  # 奇数部分是被 ** 包裹的
                            run.bold = True

            doc.save(output_path)
            return output_path

        except ImportError as e:
            raise RuntimeError(f"python-docx 库未安装，请运行: pip install python-docx. 原始错误: {str(e)}")
        except Exception as e:
            raise RuntimeError(f"Word 生成错误: {str(e)}")


class ExcelGenerateTool(BaseTool):
    """Excel 表格生成工具"""

    name = "excel_generate"
    description = "生成 Excel 电子表格（.xlsx）。支持多工作表、数据格式化、公式、图表。可用于数据报表、财务报表、统计表等场景。"
    parameters = {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "工作表/文件标题"
            },
            "headers": {
                "type": "array",
                "description": "表头数组，如 ['姓名', '年龄', '部门']"
            },
            "rows": {
                "type": "array",
                "description": "数据行数组，每行是一个数组"
            },
            "sheet_name": {
                "type": "string",
                "description": "工作表名称",
                "default": "Sheet1"
            },
            "output_path": {
                "type": "string",
                "description": "输出文件路径"
            }
        },
        "required": ["title", "headers", "rows"]
    }

    async def execute(
        self,
        title: str,
        headers: list,
        rows: list,
        sheet_name: str = "Sheet1",
        output_path: Optional[str] = None
    ) -> ToolResult:
        try:
            if output_path:
                file_path = Path(output_path)
            else:
                workspace = Path(os.getcwd())
                filename = f"{title[:20]}.xlsx"
                filename = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)
                file_path = workspace / "generated-docs" / filename

            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 生成 Excel
            generated_path = await self._generate_xlsx(
                title=title,
                headers=headers,
                rows=rows,
                sheet_name=sheet_name,
                output_path=str(file_path)
            )

            row_count = len(rows)
            return ToolResult(
                success=True,
                output=f"[Excel 表格生成成功]\n\n文件: {generated_path}\n标题: {title}\n工作表: {sheet_name}\n数据行数: {row_count}\n\n列结构:\n" + "\n".join([f"- {h}" for h in headers])
            )

        except Exception as e:
            return ToolResult(success=False, output="", error=f"Excel 表格生成失败: {str(e)}")

    async def _generate_xlsx(
        self,
        title: str,
        headers: list,
        rows: list,
        sheet_name: str,
        output_path: str
    ) -> str:
        """使用 openpyxl 生成 Excel"""
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill

            wb = Workbook()
            ws = wb.active
            ws.title = sheet_name

            # 标题行
            header_fill = PatternFill(start_color="2563EB", end_color="2563EB", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF")

            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col, value=header)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center")

            # 数据行
            for row_idx, row_data in enumerate(rows, 2):
                for col_idx, value in enumerate(row_data, 1):
                    ws.cell(row=row_idx, column=col_idx, value=value)

            # 自动调整列宽
            for col in ws.columns:
                max_length = 0
                col_letter = col[0].column_letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except Exception:
                        pass
                ws.column_dimensions[col_letter].width = min(max_length + 2, 50)

            wb.save(output_path)
            return output_path

        except ImportError as e:
            raise RuntimeError(f"openpyxl 库未安装，请运行: pip install openpyxl. 原始错误: {str(e)}")
        except Exception as e:
            raise RuntimeError(f"Excel 生成错误: {str(e)}")
