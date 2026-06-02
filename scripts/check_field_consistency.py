"""
前后端字段一致性校验脚本
对比 backend/app/schemas.py 和 frontend/src/types/index.ts
"""
import re
import sys
from pathlib import Path

# Windows 下强制 UTF-8 输出
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def parse_python_schemas(path: Path) -> dict:
    """解析 Python Pydantic schemas，提取类名→字段映射"""
    content = path.read_text(encoding="utf-8")
    schemas = {}
    current_class = None
    brace_depth = 0

    for line in content.split("\n"):
        line = line.rstrip()

        # 检测 class 定义
        class_match = re.match(r"class\s+(\w+)\(BaseModel\)", line)
        if class_match:
            current_class = class_match.group(1)
            schemas[current_class] = {"fields": [], "types": {}}
            brace_depth = 0
            continue

        if current_class is None:
            continue

        # 追踪花括号深度
        brace_depth += line.count("(") - line.count(")")

        # 检测字段（带类型注解的行）
        field_match = re.match(r"\s+(\w+)\s*:\s*(\S.*?)(?:\s*=\s*.*)?$", line)
        if field_match and brace_depth == 0:
            field_name = field_match.group(1)
            field_type = field_match.group(2)
            # 跳过 __init__, model_config 等
            if field_name.startswith("_") or field_name == "model_config":
                continue
            schemas[current_class]["fields"].append(field_name)
            schemas[current_class]["types"][field_name] = field_type.strip()

        # 检测类结束（空行或下一个 class）
        if not line.strip() and brace_depth == 0:
            current_class = None
            brace_depth = 0

    return schemas


def parse_typescript_types(path: Path) -> dict:
    """解析 TypeScript interfaces，提取接口名→字段映射"""
    content = path.read_text(encoding="utf-8")
    interfaces = {}
    current_interface = None
    brace_depth = 0

    for line in content.split("\n"):
        line = line.rstrip()

        # 检测 export interface
        iface_match = re.match(r"export\s+interface\s+(\w+)", line)
        if iface_match:
            current_interface = iface_match.group(1)
            interfaces[current_interface] = {"fields": [], "types": {}}
            brace_depth = 0
            continue

        if current_interface is None:
            continue

        brace_depth += line.count("{") - line.count("}")

        # 检测字段
        field_match = re.match(r"\s+(\w+)(\??)\s*:\s*(.+?);?\s*(?://.*)?$", line)
        if field_match and brace_depth > 0:
            field_name = field_match.group(1)
            field_type = field_match.group(3).strip()
            interfaces[current_interface]["fields"].append(field_name)
            interfaces[current_interface]["types"][field_name] = field_type

        if line.strip() == "}" and brace_depth == 0:
            current_interface = None

    return interfaces


import sys
sys.stdout.reconfigure(encoding="utf-8")

def main():
    py_path = PROJECT_ROOT / "backend" / "app" / "schemas.py"
    ts_path = PROJECT_ROOT / "frontend" / "src" / "types" / "index.ts"

    if not py_path.exists():
        print(f"❌ 未找到后端 schemas: {py_path}")
        return 1
    if not ts_path.exists():
        print(f"❌ 未找到前端 types: {ts_path}")
        return 1

    py_schemas = parse_python_schemas(py_path)
    ts_interfaces = parse_typescript_types(ts_path)

    # 映射关系（Python 类 → TypeScript 接口）
    mapping = {
        "ChatRequest": "ChatRequest",
        "ConversationCreate": "ConversationCreate",
        "ConversationResponse": "Conversation",
        "SkillCreate": "SkillCreate",
        "SkillResponse": "Skill",
    }

    errors = []
    warnings = []

    for py_class, ts_iface in mapping.items():
        if py_class not in py_schemas:
            errors.append(f"后端 schemas.py 中未找到 {py_class}")
            continue
        if ts_iface not in ts_interfaces:
            errors.append(f"前端 types/index.ts 中未找到 {ts_iface}")
            continue

        py_fields = set(py_schemas[py_class]["fields"])
        ts_fields = set(ts_interfaces[ts_iface]["fields"])

        only_py = py_fields - ts_fields
        only_ts = ts_fields - py_fields

        if only_py:
            errors.append(f"{py_class} ↔ {ts_iface}: 后端有但前端缺少字段: {only_py}")
        if only_ts:
            warnings.append(f"{py_class} ↔ {ts_iface}: 前端有但后端缺少字段: {only_ts}")

    # 也检查所有 Python schemas 是否有对应 TypeScript
    py_classes = set(py_schemas.keys())
    ts_class_names = set(ts_interfaces.keys())

    for py_c in py_classes:
        # 去掉 Response/Create 后缀匹配
        ts_candidates = [
            py_c,
            py_c.replace("Response", ""),
            py_c.replace("Create", ""),
        ]
        if not any(t in ts_class_names for t in ts_candidates):
            warnings.append(f"后端 {py_c} 在前端 types/index.ts 中无对应接口")

    print("=" * 60)
    print("前后端字段一致性校验报告")
    print("=" * 60)

    if errors:
        print(f"\n❌ 发现 {len(errors)} 个错误:")
        for e in errors:
            print(f"   - {e}")
    else:
        print("\n✅ 所有核心字段一致")

    if warnings:
        print(f"\n⚠️  {len(warnings)} 个警告:")
        for w in warnings:
            print(f"   - {w}")

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
