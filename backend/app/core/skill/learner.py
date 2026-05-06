"""
Skill 自动提炼器
从成功任务中提取经验，生成 Skill
"""

import re
import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
from loguru import logger

from app.core.skill.parser import SkillMetadata
from app.core.skill.matcher import skill_matcher
from app.core.memory.mid import MidTermMemory


@dataclass
class TaskRecord:
    """任务执行记录"""
    user_input: str
    tool_calls: list[dict]  # [{name, arguments, output, success}]
    final_response: str
    quality_score: float  # 0-1 质量评分
    timestamp: str


class SkillLearner:
    """
    Skill 自动提炼器

    触发条件：
    1. 任务完成质量高（quality > 0.95）
    2. 至少 3 次工具调用（避免简单任务频繁生成 Skill）
    """

    # 质量阈值（提高门槛，避免每个任务都生成 Skill）
    MIN_QUALITY_THRESHOLD = 0.95
    # 最少工具调用次数（至少 3 次工具调用才值得提炼）
    MIN_TOOL_CALLS = 3

    def __init__(self):
        self._mid = MidTermMemory()
        self._pending_tasks: list[TaskRecord] = []
        self._save_lock = asyncio.Lock()

    def record_task(self, user_input: str, tool_calls: list[dict], final_response: str, quality_score: float = 0.9):
        """记录任务执行结果"""
        record = TaskRecord(
            user_input=user_input,
            tool_calls=tool_calls,
            final_response=final_response,
            quality_score=quality_score,
            timestamp=datetime.now().isoformat(),
        )
        self._pending_tasks.append(record)
        logger.debug(f"记录任务: {user_input[:50]}..., 质量: {quality_score:.2f}")

    def check_and_create_skill(self) -> Optional[str]:
        """检查是否应该创建 Skill"""
        if not self._pending_tasks:
            return None

        best_task = max(self._pending_tasks, key=lambda x: x.quality_score)

        if best_task.quality_score < self.MIN_QUALITY_THRESHOLD:
            self._pending_tasks.clear()
            return None

        if len(best_task.tool_calls) < self.MIN_TOOL_CALLS:
            self._pending_tasks.clear()
            return None

        skill_name = self._generate_skill(best_task)
        self._pending_tasks.clear()
        return skill_name

    def _generate_skill(self, task: TaskRecord) -> str:
        """从任务生成 Skill"""
        triggers = self._extract_triggers(task.user_input)
        skill_name = self._generate_name(task.user_input, task.tool_calls)
        core_content = self._generate_core_content(task)

        metadata = SkillMetadata(
            name=skill_name,
            description=skill_name.replace("_", " ").title(),
            triggers=triggers,
            version="1.0.0",
            author="OmniAgent-Auto",
            created=datetime.now().strftime("%Y-%m-%d"),
            updated=datetime.now().strftime("%Y-%m-%d"),
            tags=self._generate_tags(task),
        )

        self._save_skill(metadata, core_content)
        skill_matcher.register(skill_name, metadata, core_content)

        logger.info(f"自动生成 Skill: {skill_name}")
        return skill_name

    def _extract_triggers(self, user_input: str) -> list[str]:
        """从用户输入提取触发词"""
        triggers = [user_input]
        keywords = self._extract_keywords(user_input)
        triggers.extend(keywords[:5])
        return triggers[:10]

    def _extract_keywords(self, text: str) -> list[str]:
        """提取关键词"""
        keywords = []
        chinese_pattern = r'[\u4e00-\u9fa5]{2,6}'
        chinese_words = re.findall(chinese_pattern, text)
        keywords.extend(chinese_words)
        english_pattern = r'[a-zA-Z]{3,15}'
        english_words = re.findall(english_pattern, text)
        keywords.extend([w.lower() for w in english_words])
        seen = set()
        result = []
        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower not in seen and len(kw_lower) >= 2:
                seen.add(kw_lower)
                result.append(kw_lower)
        return result

    def _generate_name(self, user_input: str, tool_calls: list[dict]) -> str:
        """生成 Skill 名称"""
        tool_names = [tc["name"] for tc in tool_calls]
        primary_tool = tool_names[0] if tool_names else "general"
        keywords = self._extract_keywords(user_input)
        primary_kw = keywords[0] if keywords else "task"
        name = f"{primary_tool}_{primary_kw}"
        name = re.sub(r'[^a-z0-9_]', '_', name.lower())
        name = re.sub(r'_+', '_', name).strip('_')
        return name[:50]

    def _generate_core_content(self, task: TaskRecord) -> str:
        """生成核心内容"""
        lines = [
            f"基于任务「{task.user_input[:50]}」提炼的经验。",
            "",
            "## 执行流程",
        ]
        for i, tc in enumerate(task.tool_calls, 1):
            tool_name = tc.get("name", "unknown")
            args = tc.get("arguments", {})
            success = tc.get("success", False)
            lines.append(f"{i}. **{tool_name}** {'成功' if success else '失败'}")
            if args:
                args_str = json.dumps(args, ensure_ascii=False, indent=2)
                lines.append(f"   参数: {args_str[:200]}")
            if success and tc.get("output"):
                output_preview = tc["output"][:300] if tc["output"] else ""
                lines.append(f"   结果: {output_preview}")
        if task.final_response:
            lines.append("")
            lines.append("## 最终回复")
            lines.append(task.final_response[:500])
        return "\n".join(lines)

    def _generate_tags(self, task: TaskRecord) -> list[str]:
        """生成标签"""
        tags = set()
        for tc in task.tool_calls:
            tool_name = tc.get("name", "")
            if "file" in tool_name:
                tags.add("file")
            if "web" in tool_name or "search" in tool_name:
                tags.add("search")
            if "bash" in tool_name or "command" in tool_name:
                tags.add("command")
        input_lower = task.user_input.lower()
        if any(kw in input_lower for kw in ["搜索", "查询", "查"]):
            tags.add("search")
        if any(kw in input_lower for kw in ["读", "文件", "打开"]):
            tags.add("file")
        if any(kw in input_lower for kw in ["写", "创建", "新建"]):
            tags.add("create")
        return list(tags)[:10]

    def _save_skill(self, metadata: SkillMetadata, core_content: str):
        """保存 Skill 到数据库（启动后台任务）"""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._save_skill_async(metadata, core_content))
        except RuntimeError:
            asyncio.create_task(self._save_skill_async(metadata, core_content))

    async def _save_skill_async(self, metadata: SkillMetadata, core_content: str):
        """异步保存 Skill（带锁防止并发锁库）"""
        if self._save_lock.locked():
            logger.debug(f"Skill 保存被跳过（数据库忙）: {metadata.name}")
            return
        async with self._save_lock:
            try:
                await self._mid.save_skill(
                    name=metadata.name,
                    description=metadata.description,
                    triggers=metadata.triggers,
                    content=core_content,
                    version=metadata.version,
                )
                logger.info(f"Skill 已保存到数据库: {metadata.name}")
            except Exception as e:
                logger.error(f"保存 Skill 失败: {e}")


skill_learner = SkillLearner()
