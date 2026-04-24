# OmniAgent 多模态能力升级指南

## 新增功能概览

本次升级为 OmniAgent 添加了三大核心能力模块：

### 1. 图像生成 (`image_tool.py`)
| 工具名 | 功能 | 触发方式 |
|--------|------|----------|
| `image_generate` | 根据文本描述生成图像 | Agent 调用或 POST `/api/multimodal/image/generate` |
| `image_variate` | 基于参考图像生成变体 | Agent 调用 |

**示例调用**:
```python
# 通过工具注册表
tool = tool_registry.get("image_generate")
result = await tool.execute(
    prompt="一只穿着宇航服的猫在月球上",
    size="1024x1024",
    style="vivid"
)
```

### 2. 文档生成 (`doc_generator_tool.py`)
| 工具名 | 功能 | 触发方式 |
|--------|------|----------|
| `ppt_generate` | 生成 PowerPoint 演示文稿 | POST `/api/multimodal/document/ppt` |
| `word_generate` | 生成 Word 文档 | POST `/api/multimodal/document/word` |
| `excel_generate` | 生成 Excel 表格 | POST `/api/multimodal/document/excel` |

**示例调用**:
```python
# 生成 PPT
result = await ppt_tool.execute(
    title="项目汇报",
    slides=[
        {"title": "项目概述", "content": "本项目实现..."},
        {"title": "技术架构", "content": "采用微服务架构..."}
    ],
    theme="corporate"
)

# 生成 Excel
result = await excel_tool.execute(
    title="销售数据",
    headers=["姓名", "销售额", "地区"],
    rows=[
        ["张三", 10000, "华东"],
        ["李四", 15000, "华南"]
    ]
)
```

### 3. 批量文件操作 (`file_batch_tool.py`)
| 工具名 | 功能 | 触发方式 |
|--------|------|----------|
| `file_search` | 文件搜索（支持通配符） | Agent 调用 |
| `file_batch_read` | 批量读取多个文件 | Agent 调用 |
| `file_batch_write` | 批量写入多个文件 | Agent 调用 |
| `file_batch_rename` | 批量重命名 | Agent 调用 |
| `file_stats` | 目录统计（大小/行数/类型） | Agent 调用 |

### 4. 深度研究 (`research_tool.py`)
| 工具名 | 功能 | 触发方式 |
|--------|------|----------|
| `deep_research` | 深度调研报告生成 | POST `/api/multimodal/research/deep` |
| `web_compare` | 对比分析 | POST `/api/multimodal/research/compare` |
| `fact_check` | 事实核查 | POST `/api/multimodal/research/fact-check` |

### 5. 多模态编排 (`multimodal_coordinator.py`)
| 工具名 | 功能 | 触发方式 |
|--------|------|----------|
| `multimodal_coordinate` | 一站式多类型输出 | POST `/api/multimodal/coordinate` |
| `content_summary` | 长文本摘要 | POST `/api/multimodal/summary` |
| `translate` | 多语言翻译 | Agent 调用 |

---

## 新增 API 端点

### 多模态能力 API (`/api/multimodal/*`)

```bash
# 能力概览
GET /api/multimodal/capabilities

# 图像生成
POST /api/multimodal/image/generate
Body: {"prompt": "...", "size": "1024x1024", "style": "vivid", "n": 1}

# 文档生成
POST /api/multimodal/document/ppt
POST /api/multimodal/document/word
POST /api/multimodal/document/excel

# 深度研究
POST /api/multimodal/research/deep
Body: {"topic": "...", "depth": "medium", "angles": ["技术", "市场"]}

POST /api/multimodal/research/compare
Body: {"subjects": ["A", "B"], "criteria": ["价格", "性能"]}

# 多模态编排
POST /api/multimodal/coordinate
Body: {"request": "生成一份研究报告和配套PPT", "task_types": ["research", "ppt"]}
```

### 工具分类 API

```bash
# 按类别列出工具
GET /api/tools/categories
GET /api/tools/category/图像生成
GET /api/tools?category=深度研究
```

---

## 文件清单

### 新增文件
```
backend/app/core/tools/
├── image_tool.py              # 图像生成工具
├── doc_generator_tool.py      # PPT/Word/Excel 生成工具
├── file_batch_tool.py         # 批量文件操作工具
├── research_tool.py           # 深度研究工具
└── multimodal_coordinator.py   # 多模态任务编排器

backend/app/api/
└── multimodal_api.py          # 多模态能力 API
```

### 修改文件
```
backend/app/core/tools/registry.py  # 注册所有新工具
backend/app/api/__init__.py        # 导出 multimodal_router
backend/app/api/tools.py           # 添加分类查询
backend/app/main.py                 # 注册 multimodal_router
```

---

## 依赖安装

部分功能需要额外依赖：

```bash
# 文档生成
pip install python-docx openpyxl

# PPT 生成（可选，需要 Node.js）
# npm install -g pptxgenjs
```

---

## 使用示例

### 场景1：通过 Agent 调用
```
用户：帮我研究一下 AI Agent 的发展趋势，生成一份报告和配套的 PPT

Agent 执行：
1. 调用 deep_research → 生成研究报告
2. 调用 ppt_generate → 基于报告生成 PPT
```

### 场景2：批量文件整理
```
用户：帮我把 D:\projects 目录下所有 .py 文件统计一下行数

Agent 执行：
1. 调用 file_stats → 统计目录信息
```

### 场景3：多模态一键输出
```
用户：我要做一份市场调研，包含调研报告、数据表格和封面图

Agent 执行：
1. 调用 multimodal_coordinate
2. 自动解析任务：research + excel + image
3. 并行执行各任务
4. 汇总输出
```

---

## 架构设计

```
┌─────────────────────────────────────────────────────┐
│                    Agent Core                        │
│              (任务解析 + 工具调度)                    │
└─────────────────────┬───────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        ▼             ▼             ▼
┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│  图像工具     │ │  文档工具     │ │  研究工具     │
│  image_tool   │ │  doc_tool    │ │  research    │
│  - 生成图片   │ │  - PPT       │ │  - 深度调研  │
│  - 变体生成   │ │  - Word      │ │  - 对比分析  │
│               │ │  - Excel     │ │  - 事实核查  │
└───────────────┘ └───────────────┘ └───────────────┘
        │             │             │
        └─────────────┼─────────────┘
                      ▼
            ┌─────────────────────┐
            │  multimodal_api    │
            │  (统一 HTTP 接口)  │
            └─────────────────────┘
```

---

## 后续优化方向

1. **PPT 样式增强**：支持更多主题模板、图表插入
2. **图像生成集成**：对接 Midjourney/DALL-E API
3. **研究能力扩展**：支持学术论文检索、数据集分析
4. **文件操作增强**：支持压缩/解压、PDF 转换
5. **批量处理优化**：添加进度回调、超大文件分片处理
