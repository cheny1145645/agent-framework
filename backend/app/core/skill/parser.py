"""
Skill 解析器
解析 TOML frontmatter + Markdown 内容
"""

from __future__ import annotations

import re
import yaml
from pathlib import Path
from typing import Optional, Union
from dataclasses import dataclass
from loguru import logger


@dataclass
class SkillMetadata:
    """Skill 元数据（简化版，参考 WorkBuddy 风格）"""
    # 必填字段
    name: str
    description: str  # 描述/用途
    # 触发词（简化自 triggers）
    triggers: list[str] = None
    # 可选字段
    version: str = "1.0.0"
    author: str = "OmniAgent"
    created: str = ""
    updated: str = ""
    tags: list[str] = None
    # 兼容旧格式的别名
    title: str = ""  # alias for description
    # 附加内容（非持久化）
    content: str = ""

    def __post_init__(self):
        # 处理 None 默认值
        if self.triggers is None:
            self.triggers = []
        if self.tags is None:
            self.tags = []
        # title 作为 description 的别名
        if not self.description and self.title:
            self.description = self.title
        if self.title and not self.description:
            self.description = self.title

    def to_frontmatter(self) -> str:
        """转换为 YAML frontmatter 格式"""
        lines = [
            "---",
            f'name: "{self.name}"',
            f'description: "{self.description}"',
            f'version: "{self.version}"',
            f'author: "{self.author}"',
        ]
        if self.created:
            lines.append(f'created: "{self.created}"')
        if self.updated:
            lines.append(f'updated: "{self.updated}"')
        if self.triggers:
            lines.append(f'triggers: [{", ".join(f"{t!r}" for t in self.triggers)}]')
        if self.tags:
            lines.append(f'tags: [{", ".join(f"{t!r}" for t in self.tags)}]')
        lines.append("---")
        return "\n".join(lines)


class SkillParser:
    """Skill 文件解析器"""

    FRONTMATTER_PATTERN = re.compile(r"^---\n(.*?)\n---", re.DOTALL)

    @classmethod
    def parse_file(cls, file_path: Union[Path, str]) -> Optional[dict]:
        """解析 Skill Markdown 文件"""
        path = Path(file_path)
        if not path.exists():
            logger.warning(f"Skill 文件不存在: {path}")
            return None

        try:
            content = path.read_text(encoding="utf-8")
            return cls.parse_content(content)
        except Exception as e:
            logger.error(f"解析 Skill 文件失败: {path}, {e}")
            return None

    @classmethod
    def parse_content(cls, content: str) -> dict:
        """
        解析 Skill Markdown 内容
        返回: {metadata: SkillMetadata, content: str, sections: dict}
        """
        metadata = {}
        body = content

        # 解析 frontmatter
        match = cls.FRONTMATTER_PATTERN.match(content)
        if match:
            fm_text = match.group(1)
            body = content[match.end():].strip()

            # 解析 YAML frontmatter
            try:
                metadata = yaml.safe_load(fm_text) or {}
            except yaml.YAMLError as e:
                logger.warning(f"Frontmatter YAML 解析失败: {e}，尝试简单解析")
                metadata = cls._parse_simple_fm(fm_text)

        # 提取章节
        sections = cls._extract_sections(body)

        # 构建 SkillMetadata（简化版）
        # 兼容旧格式的 title 字段
        description = metadata.get("description") or metadata.get("title") or ""
        skill_meta = SkillMetadata(
            name=metadata.get("name", ""),
            description=description,
            triggers=metadata.get("triggers", []),
            version=metadata.get("version", "1.0.0"),
            author=metadata.get("author", "OmniAgent"),
            created=metadata.get("created", ""),
            updated=metadata.get("updated", ""),
            tags=metadata.get("tags", []),
        )

        return {
            "metadata": skill_meta,
            "content": body,
            "sections": sections,
            "raw_metadata": metadata,
        }

    @classmethod
    def _parse_simple_fm(cls, fm_text: str) -> dict:
        """简单 frontmatter 解析（处理非标准 YAML）"""
        result = {}
        for line in fm_text.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" in line:
                key, val = line.split(":", 1)
                key = key.strip()
                val = val.strip()

                # 去掉引号
                val = val.strip('"\'')
                # 处理数组
                if val.startswith("[") and val.endswith("]"):
                    inner = val[1:-1]
                    if inner:
                        result[key] = [v.strip().strip('"\'') for v in inner.split(",")]
                    else:
                        result[key] = []
                else:
                    # 尝试转换为数字
                    if val.replace(".", "").replace("-", "").isdigit():
                        result[key] = float(val) if "." in val else int(val)
                    else:
                        result[key] = val
        return result

    @classmethod
    def _extract_sections(cls, body: str) -> dict:
        """提取 Markdown 章节"""
        sections = {}
        current_section = "header"
        current_lines = []

        for line in body.split("\n"):
            # 检测 Markdown 二级标题
            if line.startswith("## "):
                # 保存上一个章节
                if current_lines:
                    sections[current_section] = "\n".join(current_lines).strip()
                current_section = line[3:].strip().lower()
                current_lines = []
            else:
                current_lines.append(line)

        # 保存最后一个章节
        if current_lines:
            sections[current_section] = "\n".join(current_lines).strip()

        return sections

    @classmethod
    def create_skill_file(cls, metadata: SkillMetadata, core_content: str, output_path: Path):
        """创建 Skill 文件"""
        lines = [
            metadata.to_frontmatter(),
            "",
            "# Overview",
            "",
            metadata.description,
            "",
            "# 核心经验",
            "",
            core_content,
        ]

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        logger.info(f"创建 Skill 文件: {output_path}")
        return output_path
