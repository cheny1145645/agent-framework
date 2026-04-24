"""
高级文件操作工具 - 批量处理
包括：批量读写、文件搜索、批量重命名、文件统计等
"""
from __future__ import annotations

import os
import re
import glob
import asyncio
from pathlib import Path
from typing import Optional, List
from functools import lru_cache
from app.core.tools import BaseTool, ToolResult
from app.config import settings


# ============ 模块级共享函数 ============

@lru_cache(maxsize=128)
def _get_path_allow_lists():
    """获取允许/禁止路径配置（带缓存）"""
    try:
        allowed = getattr(settings, 'ALLOWED_PATHS', None) or []
        blocked = getattr(settings, 'BLOCKED_PATHS', None) or []
    except Exception:
        # 配置读取失败时使用默认值
        allowed = [os.getcwd()]
        blocked = []

    return (
        {Path(os.path.normpath(a)).resolve() for a in allowed},
        {Path(os.path.normpath(b)).resolve() for b in blocked}
    )


def is_safe_path(path_str: str) -> bool:
    """
    检查路径是否安全（模块级共享函数）

    安全策略：
    1. 如果没有配置，默认允许当前工作目录
    2. 路径必须在允许列表中
    3. 路径不能在禁止列表中
    """
    try:
        p = Path(os.path.normpath(path_str)).resolve()
        p_allow, p_block = _get_path_allow_lists()

        # 检查是否在禁止目录内
        for blocked in p_block:
            if p.is_relative_to(blocked):
                return False

        # 检查是否在允许目录内
        # 如果没有配置任何允许目录，默认允许当前工作目录
        if not p_allow:
            return True

        for allowed in p_allow:
            if p.is_relative_to(allowed):
                return True

        return False
    except Exception:
        return False


def _format_size(size: int) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}PB"


# ============ 工具类 ============

class FileSearchTool(BaseTool):
    """文件搜索工具 - 在目录中搜索文件"""

    name = "file_search"
    description = "在指定目录及其子目录中搜索文件。支持按名称模式、扩展名、内容关键词搜索。可用于查找代码文件、配置文件等。"
    parameters = {
        "type": "object",
        "properties": {
            "directory": {
                "type": "string",
                "description": "搜索的根目录路径"
            },
            "pattern": {
                "type": "string",
                "description": "文件名匹配模式，支持通配符。如 *.py, test_*.js, **/*.json"
            },
            "recursive": {
                "type": "boolean",
                "description": "是否递归搜索子目录",
                "default": True
            },
            "max_results": {
                "type": "integer",
                "description": "最多返回结果数",
                "default": 100
            }
        },
        "required": ["directory", "pattern"]
    }

    async def execute(
        self,
        directory: str,
        pattern: str,
        recursive: bool = True,
        max_results: int = 100
    ) -> ToolResult:
        try:
            if not is_safe_path(directory):
                return ToolResult(success=False, output="", error=f"目录不在允许范围内: {directory}")

            dir_path = Path(directory)
            if not dir_path.exists():
                return ToolResult(success=False, output="", error=f"目录不存在: {directory}")

            # 搜索文件
            def _search():
                results = []
                search_pattern = str(dir_path / pattern)

                if recursive:
                    # 递归搜索
                    for root, dirs, files in os.walk(dir_path):
                        for name in files:
                            if self._match_pattern(name, pattern):
                                results.append(str(Path(root) / name))
                                if len(results) >= max_results:
                                    return results
                else:
                    # 非递归搜索
                    for p in glob.glob(search_pattern):
                        if Path(p).is_file():
                            results.append(p)
                        if len(results) >= max_results:
                            break

                return sorted(results)

            results = await asyncio.to_thread(_search)

            if not results:
                return ToolResult(success=True, output=f"[搜索完成] 在 {directory} 中未找到匹配 '{pattern}' 的文件")

            # 格式化输出
            result_lines = [f"[搜索结果] 在 {directory} 中找到 {len(results)} 个文件:\n"]
            for i, path in enumerate(results[:50], 1):
                rel_path = Path(path).relative_to(dir_path)
                size = Path(path).stat().st_size
                size_str = _format_size(size)
                result_lines.append(f"{i:3}. {rel_path} ({size_str})")

            if len(results) > 50:
                result_lines.append(f"\n... 还有 {len(results) - 50} 个文件")

            return ToolResult(success=True, output="\n".join(result_lines))

        except Exception as e:
            return ToolResult(success=False, output="", error=f"搜索失败: {str(e)}")

    def _match_pattern(self, filename: str, pattern: str) -> bool:
        """简单模式匹配"""
        import fnmatch
        return fnmatch.fnmatch(filename, pattern)


class FileBatchReadTool(BaseTool):
    """批量文件读取工具"""

    name = "file_batch_read"
    description = "批量读取多个文件的内容。适用于需要同时查看多个文件或目录结构的场景。"
    parameters = {
        "type": "object",
        "properties": {
            "paths": {
                "type": "array",
                "description": "要读取的文件路径数组",
                "items": {"type": "string"}
            },
            "show_line_numbers": {
                "type": "boolean",
                "description": "是否显示行号",
                "default": True
            },
            "max_lines_per_file": {
                "type": "integer",
                "description": "每个文件最多显示行数",
                "default": 100
            }
        },
        "required": ["paths"]
    }

    async def execute(
        self,
        paths: List[str],
        show_line_numbers: bool = True,
        max_lines_per_file: int = 100
    ) -> ToolResult:
        try:
            results = []
            errors = []

            for path_str in paths[:20]:  # 最多20个文件
                if not is_safe_path(path_str):
                    errors.append(f"{path_str}: 路径不安全")
                    continue

                path = Path(path_str)
                if not path.exists():
                    errors.append(f"{path_str}: 文件不存在")
                    continue
                if not path.is_file():
                    errors.append(f"{path_str}: 不是文件")
                    continue

                try:
                    with open(path, 'r', encoding='utf-8', errors='replace') as f:
                        lines = f.readlines()

                    truncated = len(lines) > max_lines_per_file
                    content_lines = lines[:max_lines_per_file]

                    lines_str = []
                    for i, line in enumerate(content_lines, 1):
                        prefix = f"{i:4}| " if show_line_numbers else ""
                        lines_str.append(f"{prefix}{line.rstrip()}")

                    content = "\n".join(lines_str)
                    if truncated:
                        content += f"\n\n... (还有 {len(lines) - max_lines_per_file} 行未显示)"

                    results.append({
                        "path": str(path),
                        "lines": len(lines),
                        "content": content
                    })

                except Exception as e:
                    errors.append(f"{path_str}: {str(e)}")

            # 格式化输出
            output_parts = []
            for r in results:
                output_parts.append(f"{'='*60}\n")
                output_parts.append(f"File: {r['path']} ({r['lines']} lines)\n")
                output_parts.append(f"{'='*60}\n")
                output_parts.append(r['content'])
                output_parts.append("\n\n")

            if errors:
                output_parts.append(f"{'='*60}\n")
                output_parts.append("Error List:\n")
                for err in errors:
                    output_parts.append(f"  - {err}\n")

            return ToolResult(
                success=True,
                output="".join(output_parts)
            )

        except Exception as e:
            return ToolResult(success=False, output="", error=f"Batch read failed: {str(e)}")


class FileBatchWriteTool(BaseTool):
    """批量文件写入工具"""

    name = "file_batch_write"
    description = "批量写入多个文件。适用于生成脚手架、配置文件、测试文件等场景。"
    parameters = {
        "type": "object",
        "properties": {
            "files": {
                "type": "array",
                "description": "文件写入配置数组",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"}
                    },
                    "required": ["path", "content"]
                }
            }
        },
        "required": ["files"]
    }

    async def execute(self, files: List[dict]) -> ToolResult:
        try:
            results = []
            errors = []

            for item in files:
                path_str = item['path']
                content = item['content']

                if not is_safe_path(path_str):
                    errors.append(f"{path_str}: path unsafe")
                    continue

                try:
                    path = Path(path_str)
                    path.parent.mkdir(parents=True, exist_ok=True)

                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(content)

                    results.append({
                        "path": str(path),
                        "size": len(content)
                    })

                except Exception as e:
                    errors.append(f"{path_str}: {str(e)}")

            # 格式化输出
            output_parts = [f"[Batch Write Complete]\n\n"]
            output_parts.append(f"Success: {len(results)} files\n")
            for r in results:
                output_parts.append(f"   - {r['path']} ({r['size']} chars)\n")

            if errors:
                output_parts.append(f"\nFailed: {len(errors)} files\n")
                for err in errors:
                    output_parts.append(f"   - {err}\n")

            return ToolResult(success=True, output="".join(output_parts))

        except Exception as e:
            return ToolResult(success=False, output="", error=f"Batch write failed: {str(e)}")


class FileRenameTool(BaseTool):
    """文件批量重命名工具"""

    name = "file_batch_rename"
    description = "批量重命名文件。支持前缀/后缀添加、替换、编号添加等模式。"
    parameters = {
        "type": "object",
        "properties": {
            "directory": {
                "type": "string",
                "description": "要重命名的文件所在目录"
            },
            "pattern": {
                "type": "string",
                "description": "文件匹配模式，如 *.txt, photo_*.jpg"
            },
            "rename_type": {
                "type": "string",
                "description": "重命名类型: prefix(add prefix), suffix(add suffix), replace(replace), number(add number)",
                "default": "prefix"
            },
            "value": {
                "type": "string",
                "description": "重命名值：前缀/后缀字符串，或替换的旧字符串(替换模式)，或编号格式如 001(编号模式)"
            },
            "dry_run": {
                "type": "boolean",
                "description": "预览模式，不实际执行",
                "default": True
            }
        },
        "required": ["directory", "pattern", "rename_type", "value"]
    }

    async def execute(
        self,
        directory: str,
        pattern: str,
        rename_type: str,
        value: str,
        dry_run: bool = True
    ) -> ToolResult:
        try:
            if not is_safe_path(directory):
                return ToolResult(success=False, output="", error=f"目录不在允许范围内: {directory}")

            dir_path = Path(directory)
            if not dir_path.exists():
                return ToolResult(success=False, output="", error=f"目录不存在: {directory}")

            # 找到匹配的文件
            files = list(dir_path.glob(pattern))
            files = [f for f in files if f.is_file()]

            if not files:
                return ToolResult(success=True, output=f"在 {directory} 中未找到匹配 '{pattern}' 的文件")

            # 生成重命名映射
            renames = []
            for i, f in enumerate(sorted(files)):
                old_name = f.name
                stem = f.stem
                ext = f.suffix

                if rename_type == "prefix":
                    new_name = value + old_name
                elif rename_type == "suffix":
                    new_name = stem + value + ext
                elif rename_type == "replace":
                    new_name = old_name.replace(value, "")
                elif rename_type == "number":
                    num = str(i + 1).zfill(len(str(len(files))))
                    new_name = f"{value}{num}{ext}"
                else:
                    new_name = old_name

                renames.append((str(f), str(f.parent / new_name)))

            # 格式化输出
            output_parts = [f"[Batch Rename {'Preview' if dry_run else 'Execute'}]\n\n"]
            output_parts.append(f"Directory: {directory}\n")
            output_parts.append(f"Pattern: {pattern}\n")
            output_parts.append(f"Operation: {rename_type} '{value}'\n")
            output_parts.append(f"File count: {len(renames)}\n\n")

            if dry_run:
                output_parts.append("Preview:\n")
                for old, new in renames:
                    output_parts.append(f"   {Path(old).name} -> {Path(new).name}\n")
                output_parts.append("\nSet dry_run=False to execute")
            else:
                # 执行重命名
                for old, new in renames:
                    try:
                        Path(old).rename(new)
                    except Exception as e:
                        output_parts.append(f"Failed: {Path(old).name} - {str(e)}\n")

                output_parts.append("\nRename complete")

            return ToolResult(success=True, output="".join(output_parts))

        except Exception as e:
            return ToolResult(success=False, output="", error=f"Rename failed: {str(e)}")


class FileStatsTool(BaseTool):
    """文件/目录统计工具"""

    name = "file_stats"
    description = "统计目录或文件的详细信息，包括大小、行数、文件类型分布等。"
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "要统计的目录或文件路径"
            },
            "include_subdirs": {
                "type": "boolean",
                "description": "是否包含子目录",
                "default": True
            },
            "max_depth": {
                "type": "integer",
                "description": "子目录最大深度",
                "default": 3
            }
        },
        "required": ["path"]
    }

    async def execute(
        self,
        path: str,
        include_subdirs: bool = True,
        max_depth: int = 3
    ) -> ToolResult:
        try:
            if not is_safe_path(path):
                return ToolResult(success=False, output="", error=f"路径不在允许范围内: {path}")

            target = Path(path)
            if not target.exists():
                return ToolResult(success=False, output="", error=f"路径不存在: {path}")

            # 收集统计信息
            stats = await self._collect_stats(target, include_subdirs, max_depth, 0)

            # 格式化输出
            output_parts = [f"[Directory Stats] {path}\n\n"]
            output_parts.append(f"Total files: {stats['file_count']:,}\n")
            output_parts.append(f"Total size: {_format_size(stats['total_size'])}\n")
            output_parts.append(f"Total lines: {stats['total_lines']:,}\n")

            if stats['by_extension']:
                output_parts.append(f"\nFile Type Distribution:\n")
                for ext, count in sorted(stats['by_extension'].items(), key=lambda x: x[1], reverse=True)[:10]:
                    ext_size = _format_size(stats['by_extension_size'].get(ext, 0))
                    output_parts.append(f"   {ext or '(no ext)':15} {count:5} ({ext_size})\n")

            if stats['largest_files']:
                output_parts.append(f"\nTop 5 Largest Files:\n")
                for f in stats['largest_files'][:5]:
                    output_parts.append(f"   {_format_size(f['size']):10} {f['path']}\n")

            if include_subdirs and stats['subdirs']:
                output_parts.append(f"\nSubdirectories:\n")
                for sd in sorted(stats['subdirs'], key=lambda x: x['size'], reverse=True)[:10]:
                    output_parts.append(f"   {_format_size(sd['size']):10} {sd['path']}\n")

            return ToolResult(success=True, output="".join(output_parts))

        except Exception as e:
            return ToolResult(success=False, output="", error=f"Stats failed: {str(e)}")

    async def _collect_stats(self, path: Path, include_subdirs: bool, max_depth: int, current_depth: int) -> dict:
        """递归收集统计信息"""
        stats = {
            'file_count': 0,
            'total_size': 0,
            'total_lines': 0,
            'by_extension': {},
            'by_extension_size': {},
            'largest_files': [],
            'subdirs': []
        }

        def add_file(file_path: Path):
            try:
                size = file_path.stat().st_size
                ext = file_path.suffix.lower() or '(no ext)'

                stats['file_count'] += 1
                stats['total_size'] += size

                # 统计扩展名
                stats['by_extension'][ext] = stats['by_extension'].get(ext, 0) + 1
                stats['by_extension_size'][ext] = stats['by_extension_size'].get(ext, 0) + size

                # 统计行数
                if ext in ['.py', '.js', '.ts', '.jsx', '.tsx', '.vue', '.md', '.txt', '.json', '.yaml', '.yml', '.xml', '.html', '.css', '.c', '.cpp', '.h', '.java', '.go', '.rs', '.sql']:
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            stats['total_lines'] += len(f.readlines())
                    except Exception:
                        pass

                # 最大文件
                stats['largest_files'].append({'path': str(file_path.relative_to(path)), 'size': size})
                stats['largest_files'].sort(key=lambda x: x['size'], reverse=True)
                stats['largest_files'] = stats['largest_files'][:20]

            except Exception:
                pass

        def scan_dir(dir_path: Path, depth: int):
            if depth > max_depth:
                return

            try:
                for item in dir_path.iterdir():
                    if item.is_file():
                        add_file(item)
                    elif item.is_dir() and include_subdirs:
                        # 记录子目录
                        subdir_size = sum(f.stat().st_size for f in item.rglob('*') if f.is_file())
                        stats['subdirs'].append({'path': str(item.relative_to(path)), 'size': subdir_size})
                        scan_dir(item, depth + 1)
            except Exception:
                pass

        scan_dir(path, current_depth)
        return stats
