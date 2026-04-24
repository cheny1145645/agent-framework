"""测试简化后的 Skill 系统"""
from app.core.skill.parser import SkillMetadata, SkillParser

# 测试简化后的 SkillMetadata
meta = SkillMetadata(
    name='test_skill',
    description='Test skill description',
    triggers=['test', '测试'],
    tags=['demo']
)
print('SkillMetadata 创建成功')
print(f'  - name: {meta.name}')
print(f'  - description: {meta.description}')
print(f'  - triggers: {meta.triggers}')
print(f'  - frontmatter:\n{meta.to_frontmatter()}')

# 测试解析旧格式（兼容）
old_content = '''---
title: "Old Format"
name: "old_skill"
version: "1.0.0"
---
Test content'''
result = SkillParser.parse_content(old_content)
print(f'\n兼容旧格式解析:')
print(f'  - name: {result["metadata"].name}')
print(f'  - description: {result["metadata"].description}')
