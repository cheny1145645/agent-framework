from __future__ import annotations

"""Skill API"""

import json
import re
from pathlib import Path
from fastapi import APIRouter, HTTPException
from loguru import logger
from app.schemas import SkillCreate, SkillResponse
from app.core.memory.mid import MidTermMemory
from app.config import settings

router = APIRouter(prefix="/skills", tags=["skills"])
_mid = MidTermMemory()

SKILLS_DIR = settings.PROJECT_ROOT / "skills"


def parse_skill_file(content: str) -> dict:
    """解析 Skill Markdown 文件，提取 frontmatter + 内容"""
    frontmatter = {}
    body = content

    fm_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if fm_match:
        fm_text = fm_match.group(1)
        body = content[fm_match.end() :].strip()
        for line in fm_text.split("\n"):
            if ":" in line:
                key, val = line.split(":", 1)
                val = val.strip().strip('"').strip("'")
                if val.startswith("[") and val.endswith("]"):
                    val = [v.strip().strip('"').strip("'") for v in val[1:-1].split(",")]
                frontmatter[key.strip()] = val

    return {**frontmatter, "content": body}


@router.get("")
async def list_skills():
    """列出所有已注册的 Skill"""
    skills = await _mid.get_all_skills()
    return [
        SkillResponse(
            id=s.id,
            name=s.name,
            title=s.title,
            triggers=s.triggers or [],
            version=s.version,
            content=s.content,
            run_count=s.run_count,
            success_count=s.success_count,
            efficiency=round(s.success_count / s.run_count, 2) if s.run_count > 0 else 0.0,
            created_at=s.created_at,
            updated_at=s.updated_at,
        )
        for s in skills
    ]


@router.post("")
async def create_skill(body: SkillCreate):
    """创建新 Skill"""
    skill = await _mid.save_skill(
        name=body.name,
        title=body.title,
        triggers=body.triggers,
        content=body.content,
    )
    return SkillResponse(
        id=skill.id,
        name=skill.name,
        title=skill.title,
        triggers=skill.triggers,
        version=skill.version,
        content=skill.content,
        run_count=skill.run_count,
        success_count=skill.success_count,
        efficiency=0.0,
        created_at=skill.created_at,
        updated_at=skill.updated_at,
    )


@router.post("/load-directory")
async def load_skills_directory():
    """从 skills/ 目录批量导入 .md Skill 文件"""
    if not SKILLS_DIR.exists():
        return {"loaded": 0, "message": "skills 目录不存在"}

    # 获取已存在的 skill 名称列表，避免重复导入
    existing_skills = await _mid.get_all_skills()
    existing_names = {s.name for s in existing_skills}

    loaded = 0
    skipped = 0
    for md_file in SKILLS_DIR.rglob("*.md"):
        try:
            content = md_file.read_text(encoding="utf-8")
            parsed = parse_skill_file(content)
            
            # 生成 name：对中文和英文都适用
            # 注意：re 已在文件顶部导入
            title = parsed.get("title", "")
            if title:
                # 将标题转为合法的 name（中文保留，英文转小写+下划线）
                name = re.sub(r'[^a-zA-Z0-9\u4e00-\u9fff_-]', '_', title)
                name = re.sub(r'_+', '_', name).strip('_').lower()
            else:
                name = md_file.stem.lower()
            
            # 跳过已存在的 skill
            if name in existing_names:
                skipped += 1
                continue
            
            await _mid.save_skill(
                name=name,
                title=parsed.get("title", md_file.stem),
                triggers=parsed.get("triggers", []),
                content=parsed.get("content", content),
                version=parsed.get("version", "1.0.0"),
            )
            loaded += 1
            existing_names.add(name)  # 更新已有名单，支持同批次内去重
        except Exception as e:
            logger.warning(f"加载 Skill 失败 {md_file}: {e}")

    return {"loaded": loaded, "skipped": skipped}


@router.get("/{skill_id}")
async def get_skill(skill_id: int):
    skills = await _mid.get_all_skills()
    skill = next((s for s in skills if s.id == skill_id), None)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill 不存在")
    return SkillResponse(
        id=skill.id,
        name=skill.name,
        title=skill.title,
        triggers=skill.triggers or [],
        version=skill.version,
        content=skill.content,
        run_count=skill.run_count,
        success_count=skill.success_count,
        efficiency=round(skill.success_count / skill.run_count, 2) if skill.run_count > 0 else 0.0,
        created_at=skill.created_at,
        updated_at=skill.updated_at,
    )


@router.delete("/{skill_id}")
async def delete_skill(skill_id: int):
    """删除指定 Skill"""
    skills = await _mid.get_all_skills()
    skill = next((s for s in skills if s.id == skill_id), None)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill 不存在")
    await _mid.delete_skill(skill_id)
    return {"success": True, "id": skill_id}
