"""
Skill 触发匹配器
基于关键词匹配 + 相似度计算
"""

import re
from typing import Optional
from dataclasses import dataclass
from loguru import logger

from app.core.skill.parser import SkillMetadata


@dataclass
class SkillMatch:
    """Skill 匹配结果"""
    skill_name: str
    skill_title: str  # 即 description
    trigger: str  # 匹配的触发词
    score: float  # 匹配得分


class SkillMatcher:
    """
    Skill 触发匹配器
    策略：关键词精确匹配 > 模糊匹配 > 向量相似度（可选）
    """

    # 匹配阈值（优化以支持更多匹配场景）
    EXACT_THRESHOLD = 0.9
    FUZZY_THRESHOLD = 0.15  # 进一步降低以支持中文短词匹配

    # 停用词列表（类常量，避免每次 match() 重新创建）
    _STOP_WORDS: frozenset[str] = frozenset({
        "the", "a", "an", "is", "are", "was", "were", "be", "been",
        "to", "of", "in", "on", "at", "for", "with", "this", "that",
        "when", "what", "which", "who", "how", "should", "could",
        "would", "may", "might", "must", "need", "want", "use",
        "and", "or", "but", "if", "then", "else", "from", "into",
        "about", "can", "you", "your", "it", "its", "do", "does",
        "i", "me", "my", "we", "our", "they", "them", "their",
        "for", "not", "all", "any", "only", "just", "also", "more",
    })

    def __init__(self):
        self._skills: dict[str, SkillMetadata] = {}
        self._trigger_index: dict[str, str] = {}  # trigger -> skill_name

    def register(self, name: str, metadata: SkillMetadata, content: str = ""):
        """注册 Skill"""
        self._skills[name] = metadata
        self._skills[name].content = content  # 附加内容

        # 建立触发词索引
        for trigger in metadata.triggers:
            trigger_lower = trigger.lower()
            # 精确匹配索引
            self._trigger_index[trigger_lower] = name

            # 关键词索引（单个词）
            words = trigger_lower.split()
            for word in words:
                if len(word) >= 2:
                    key = f"_word:{word}"
                    if key not in self._trigger_index:
                        self._trigger_index[key] = name

    def unregister(self, name: str):
        """取消注册 Skill"""
        if name in self._skills:
            del self._skills[name]

    def match(self, user_input: str) -> list[SkillMatch]:
        """
        匹配用户输入，返回匹配的 Skill 列表（按加权得分排序）

        匹配算法：
        1. 精确匹配触发词 (triggers)
        2. 模糊匹配（包含关系）
        3. 从 description 中匹配（fallback，无 triggers 时）
        """
        user_input_lower = user_input.lower()
        matches: list[SkillMatch] = []

        for name, skill in self._skills.items():
            # 获取匹配源：优先 triggers，否则 fallback 到 description
            match_sources = skill.triggers if skill.triggers else []

            if not match_sources and skill.description:
                # 从 description 中提取关键词作为 fallback triggers
                # 注意：re 已在文件顶部导入
                desc_words = re.findall(r'[\w]+', skill.description.lower())
                match_sources = [
                    w for w in desc_words
                    if len(w) > 3 and w not in self._STOP_WORDS
                ]
                # 去重并限制数量
                match_sources = list(dict.fromkeys(match_sources))[:15]

            if not match_sources:
                continue

            best_trigger = ""
            best_score = 0.0

            for trigger in match_sources:
                trigger_lower = trigger.lower()

                # 精确匹配
                if trigger_lower == user_input_lower:
                    best_score = 1.0
                    best_trigger = trigger
                    break

                # 包含匹配
                if trigger_lower in user_input_lower:
                    score = len(trigger_lower) / len(user_input_lower)
                    if score > best_score:
                        best_score = score
                        best_trigger = trigger

                # 反向包含（用户输入包含触发词）
                if user_input_lower in trigger_lower:
                    score = len(user_input_lower) / len(trigger_lower) * 0.8
                    if score > best_score:
                        best_score = score
                        best_trigger = trigger

                # 关键词匹配
                trigger_words = set(trigger_lower.split())
                input_words = set(user_input_lower.split())
                common = trigger_words & input_words
                if common and len(trigger_words) <= 5:
                    score = len(common) / len(trigger_words) * 0.6
                    if score > best_score:
                        best_score = score
                        best_trigger = trigger

            # 添加匹配结果
            if best_score >= self.FUZZY_THRESHOLD:
                matches.append(SkillMatch(
                    skill_name=name,
                    skill_title=skill.description,  # 使用 description 作为 title
                    trigger=best_trigger,
                    score=best_score,
                ))

        # 按得分排序
        matches.sort(key=lambda x: x.score, reverse=True)
        return matches[:5]  # 最多返回 Top 5

    def get_skill(self, name: str) -> Optional[SkillMetadata]:
        """获取 Skill 元数据"""
        return self._skills.get(name)

    def get_skill_content(self, name: str) -> str:
        """获取 Skill 内容"""
        skill = self._skills.get(name)
        if skill and hasattr(skill, 'content'):
            return skill.content
        return ""

    def list_skills(self) -> list[dict]:
        """列出所有 Skill"""
        return [
            {
                "name": name,
                "description": skill.description,
                "triggers": skill.triggers,
                "version": skill.version,
                "tags": skill.tags,
            }
            for name, skill in self._skills.items()
        ]

    def get_context_for_skill(self, name: str, user_input: str) -> str:
        """为 Skill 生成注入上下文的提示"""
        skill = self._skills.get(name)
        if not skill:
            return ""

        content = getattr(skill, 'content', '') or ""

        # 生成指导提示
        hints = [
            f"[Skill: {skill.name}]",
            f"描述: {skill.description}",
            f"触发词: {', '.join(skill.triggers[:3]) if skill.triggers else '无'}",
            "",
        ]

        if content:
            # 提取核心经验部分
            if "# 核心经验" in content:
                idx = content.find("# 核心经验")
                # 提取到下一个标题为止，最多500字符
                remaining = content[idx + 7:]
                next_header = remaining.find("\n#")
                if next_header > 0 and next_header < 500:
                    content_part = remaining[:next_header].strip()
                else:
                    content_part = remaining[:500].strip()
                hints.append("## 核心经验")
                hints.append(content_part)
            else:
                hints.append(content[:500])

        return "\n".join(hints)


# 全局单例
skill_matcher = SkillMatcher()
