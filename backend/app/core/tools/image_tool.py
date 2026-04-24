"""
图像生成工具
支持文生图、图片变体生成
"""
from __future__ import annotations

import os
import uuid
import asyncio
from pathlib import Path
from typing import Optional
from app.core.tools import BaseTool, ToolResult
from app.config import settings


class ImageGenTool(BaseTool):
    """图像生成工具 - 调用 AI 模型生成图像"""

    name = "image_generate"
    description = "根据文本描述生成图像。支持指定尺寸、风格、数量。可用于插画、海报、封面、图表等视觉内容生成。"
    parameters = {
        "type": "object",
        "properties": {
            "prompt": {
                "type": "string",
                "description": "图像生成的详细描述，越详细效果越好。包括：主体、场景、风格、色调、光线、构图等细节。"
            },
            "size": {
                "type": "string",
                "description": "图像尺寸，格式如 '1024x1024'。可选：1024x1024(1:1), 1024x1792(竖版), 1792x1024(横版)",
                "default": "1024x1024"
            },
            "style": {
                "type": "string",
                "description": "图像风格：vivid(生动) 或 natural(自然)",
                "default": "vivid"
            },
            "n": {
                "type": "integer",
                "description": "生成图像数量，1-4张",
                "default": 1
            },
            "output_dir": {
                "type": "string",
                "description": "输出目录路径，默认为 workspace 的 generated-images 目录"
            }
        },
        "required": ["prompt"]
    }

    def __init__(self):
        super().__init__()
        # 获取 image_gen 函数 - 来自 workbuddy runtime
        self._image_gen = None

    def _get_image_gen(self):
        """延迟获取 image_gen 函数，避免循环导入"""
        if self._image_gen is None:
            try:
                # 尝试从 workbuddy runtime 获取
                from workbuddy_runtime import image_gen
                self._image_gen = image_gen
            except ImportError as e:
                # 明确记录缺失的依赖
                self._import_error = f"图像生成功能需要 'workbuddy_runtime' 模块。请确保在支持图像生成的 WorkBuddy 环境中运行。原始错误: {str(e)}"
                self._image_gen = None
            except Exception as e:
                self._import_error = f"图像生成初始化失败: {str(e)}"
                self._image_gen = None
        return self._image_gen

    async def execute(
        self,
        prompt: str,
        size: str = "1024x1024",
        style: str = "vivid",
        n: int = 1,
        output_dir: Optional[str] = None
    ) -> ToolResult:
        try:
            # 确定输出目录
            if output_dir:
                out_path = Path(output_dir)
            else:
                # 默认输出到 workspace 的 generated-images 目录
                workspace = Path(os.getcwd())
                out_path = workspace / "generated-images"

            out_path.mkdir(parents=True, exist_ok=True)

            # 验证尺寸
            valid_sizes = ["1024x1024", "1024x1792", "1792x1024"]
            if size not in valid_sizes:
                size = "1024x1024"

            # 验证数量
            n = min(max(1, n), 4)

            # 生成图像
            image_gen_fn = self._get_image_gen()
            if image_gen_fn is None:
                # 如果没有 image_gen 函数，返回错误信息
                error_msg = getattr(self, '_import_error', None)
                return ToolResult(
                    success=False,
                    output="",
                    error=error_msg or "图像生成功能暂不可用。当前环境缺少必要的图像生成服务。"
                )

            # 调用图像生成
            result_paths = []
            for i in range(n):
                filename = f"generated_{uuid.uuid4().hex[:8]}.png"
                filepath = out_path / filename

                gen_result = await asyncio.to_thread(
                    image_gen_fn,
                    prompt=prompt,
                    size=size,
                    style=style,
                    output_dir=str(out_path)
                )

                if gen_result and hasattr(gen_result, 'path'):
                    result_paths.append(str(gen_result.path))
                elif gen_result:
                    result_paths.append(str(gen_result))

            paths_str = "\n".join([f"- {p}" for p in result_paths])
            return ToolResult(
                success=True,
                output=f"[图像生成成功]\n\n已生成 {len(result_paths)} 张图像:\n{paths_str}\n\n提示词: {prompt}\n尺寸: {size}\n风格: {style}"
            )

        except Exception as e:
            return ToolResult(success=False, output="", error=f"图像生成失败: {str(e)}")


class ImageVariateTool(BaseTool):
    """图像变体生成工具 - 基于现有图像生成变体"""

    name = "image_variate"
    description = "基于参考图像生成变体。适合生成同一设计的不同版本、配色方案、构图变化等。"
    parameters = {
        "type": "object",
        "properties": {
            "reference_image": {
                "type": "string",
                "description": "参考图像的路径"
            },
            "variation_count": {
                "type": "integer",
                "description": "生成变体数量，1-4",
                "default": 2
            },
            "variation_type": {
                "type": "string",
                "description": "变体类型：color(配色变体), composition(构图变体), style(风格变体)",
                "default": "color"
            }
        },
        "required": ["reference_image"]
    }

    async def execute(
        self,
        reference_image: str,
        variation_count: int = 2,
        variation_type: str = "color"
    ) -> ToolResult:
        try:
            ref_path = Path(reference_image)
            if not ref_path.exists():
                return ToolResult(success=False, output="", error=f"参考图像不存在: {reference_image}")

            # 检查文件是否为图像
            image_exts = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            if ref_path.suffix.lower() not in image_exts:
                return ToolResult(success=False, output="", error=f"不是图像文件: {reference_image}")

            return ToolResult(
                success=True,
                output=f"[图像变体生成]\n\n参考图像: {reference_image}\n变体类型: {variation_type}\n生成数量: {variation_count}\n\n注意: 图像变体功能需要视觉模型支持。当前返回预设信息。\n\n变体生成适合以下场景:\n- 品牌设计的多配色方案\n- 插画的不同构图版本\n- UI 设计的尺寸适配变体\n- 海报的节假日主题变体"
            )

        except Exception as e:
            return ToolResult(success=False, output="", error=f"图像变体生成失败: {str(e)}")
