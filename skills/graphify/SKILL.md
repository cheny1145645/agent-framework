---
name: graphify
description: 任意文件夹（代码/文档/论文/图片）→ 知识图谱 → 社区聚类 → 可交互相机图谱 + JSON + 审计报告
triggers: ["/graphify", "知识图谱", "图谱", "graphify", "知识网络", "文件图谱", "代码图谱"]
trigger: /graphify
---

# /graphify

Turn any folder of files into a navigable knowledge graph with community detection, an honest audit trail, and three outputs: interactive HTML, GraphRAG-ready JSON, and a plain-language GRAPH_REPORT.md.

## Usage

```
/graphify .                          # 当前目录完整流程
/graphify <path>                    # 指定目录
/graphify <path> --update           # 增量更新（只处理新增/修改文件）
```

## What graphify is for

graphify 围绕 Andrej Karpathy 的 /raw folder 工作流构建：把任何东西丢进一个文件夹 —— 论文、推文、截图、代码、笔记 —— 然后得到一个结构化的知识图谱，展示你不知道原来有关联的内容。

核心价值：
1. **持久化图谱** - 关系存储在 `graphify-out/graph.json`，跨会话保留
2. **诚实审计** - 每条边都标记 EXTRACTED（直接发现）、INFERRED（合理推断）或 AMBIGUOUS（需复核）
3. **跨文档惊喜** - 社区发现算法找出你不会主动问到的跨文件连接

## How to use

### Step 1 - 检测文件

```powershell
PYTHON_EXE -c "
import json
from graphify.detect import detect
from pathlib import Path
result = detect(Path('INPUT_PATH'))
print(json.dumps(result))
"
```

### Step 2 - 提取实体和关系

Part A - 代码文件 AST 提取：
```powershell
PYTHON_EXE -c "
import json
from graphify.extract import collect_files, extract
from pathlib import Path

detect = json.loads(Path('.graphify_detect.json').read_text())
code_files = []
for f in detect.get('files', {}).get('code', []):
    code_files.extend([Path(f)])

if code_files:
    result = extract(code_files)
    Path('.graphify_ast.json').write_text(json.dumps(result, indent=2))
    print(f'AST: {len(result[\"nodes\"])} nodes, {len(result[\"edges\"])} edges')
"
```

### Step 3 - 构建图谱、聚类、分析

```powershell
PYTHON_EXE -c "
import json
from graphify.build import build_from_json
from graphify.cluster import cluster, score_all
from graphify.analyze import god_nodes, surprising_connections
from graphify.report import generate
from pathlib import Path

extraction = json.loads(Path('.graphify_extract.json').read_text())
G = build_from_json(extraction)
communities = cluster(G)
cohesion = score_all(G, communities)
gods = god_nodes(G)
surprises = surprising_connections(G, communities)
report = generate(G, communities, cohesion, labels, gods, surprises, {}, {}, 'INPUT_PATH')
Path('graphify-out/GRAPH_REPORT.md').write_text(report)
print(f'Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges')
"
```

### Step 4 - 生成 HTML 可视化

```powershell
PYTHON_EXE -c "
import json
from graphify.build import build_from_json
from graphify.export import to_html
from pathlib import Path

extraction = json.loads(Path('.graphify_extract.json').read_text())
G = build_from_json(extraction)
communities = {int(k): v for k, v in analysis['communities'].items()}
to_html(G, communities, 'graphify-out/graph.html')
print('graph.html written')
"
```

## 输出说明

```
graphify-out/
  graph.html       可交互图谱（在浏览器打开）
  GRAPH_REPORT.md  人类可读的审计报告
  graph.json       持久化图谱（可跨会话查询）
```

## 快速查询已有图谱

```powershell
PYTHON_EXE -m graphify query "QUESTION" graphify-out/graph.json
PYTHON_EXE -m graphify path "概念A" "概念B"
```
