# AI 编程上下文 - OmniAgent 项目全局地图

> **AI 在每次对话开头必须先读此文件，获取项目全局信息。不要凭记忆或猜测。**

---

## 技术栈

| 层 | 技术 | 版本 |
|----|------|------|
| 后端框架 | Python FastAPI | 3.11+ |
| 前端框架 | Vue 3 + Naive UI | Vue 3.4 / Naive UI 2.44 |
| 状态管理 | Pinia | 2.1 |
| HTTP 客户端 | Axios | 1.6 |
| 数据库 | SQLite (aiosqlite) | — |
| 向量库 | ChromaDB / BGE-M3 | — |
| LLM 后端 | OpenAI 兼容协议 | 支持 Ark/硅基流动/Ollama |
| 任务调度 | APScheduler | 3.10 |
| 流式协议 | SSE (sse-starlette) | — |
| 构建工具 | Vite 5 | — |
| 类型系统 | TypeScript 5.4 (前端) / Pydantic 2 (后端) | — |

---

## 目录结构

```
E:/agent-framework/
├── AI-CONTEXT.md              ← 本文件（AI 必读）
├── API.md                     ← 完整接口文档
├── SPEC.md                    ← 架构策划案
├── README.md
├── backend/                   ← Python FastAPI 后端
│   ├── app/
│   │   ├── main.py            ← FastAPI 入口
│   │   ├── config.py          ← 全局配置 (Settings)
│   │   ├── schemas.py         ← 【字段定义源头】Pydantic 请求/响应模型
│   │   ├── api/               ← REST API 路由
│   │   │   ├── chat.py            /chat、/chat/stream、/chat/abort
│   │   │   ├── conversations.py   /conversations
│   │   │   ├── memory.py          /memory（中期记忆）
│   │   │   ├── long_memory.py     /memory/long（长期记忆/向量）
│   │   │   ├── tools.py           /tools
│   │   │   ├── skills.py          /skills
│   │   │   ├── config_api.py      /config
│   │   │   ├── search_config.py   /search-config
│   │   │   ├── mcp_api.py         /mcp/servers
│   │   │   ├── mcp_presets_api.py /mcp/presets
│   │   │   ├── agent_templates_api.py /agents
│   │   │   ├── coordinator_api.py     /coordinator
│   │   │   ├── scheduler_api.py       /scheduler
│   │   │   ├── multimodal_api.py      /multimodal
│   │   │   ├── rag_api.py             /rag
│   │   │   └── __init__.py
│   │   ├── core/              ← 核心引擎
│   │   │   ├── agent.py           AgentCore：Plan-Execute-Review 三段式
│   │   │   ├── coordinator.py     Coordinator：四阶段自动编排
│   │   │   ├── hooks.py           Hook 事件系统 (PRE/POST_TOOL_USE)
│   │   │   ├── llm_client.py      LLM 多后端客户端 (OpenAI/Ark/Ollama)
│   │   │   ├── llm_ark.py         火山方舟 Responses API 客户端
│   │   │   ├── mcp_client.py      MCP 协议客户端
│   │   │   ├── mcp_presets.py     预置 MCP 工具定义
│   │   │   ├── agent_templates.py Agent 模板存储
│   │   │   ├── agent_types.py     Agent 类型注册表
│   │   │   ├── agent_context.py   Agent 上下文管理器
│   │   │   ├── mailbox.py         消息邮箱（Agent 间通信）
│   │   │   ├── trace.py           Trace 追踪器（P1-1）
│   │   │   ├── logger.py          日志记录器
│   │   │   ├── memory/            三层记忆
│   │   │   │   ├── short.py       短期（in-context）
│   │   │   │   ├── mid.py         中期（SQLite）
│   │   │   │   └── long.py        长期（向量库+JSON）
│   │   │   ├── skill/             Skill 引擎
│   │   │   │   ├── matcher.py     触发匹配
│   │   │   │   └── learner.py     自动提炼
│   │   │   ├── scheduler/         任务调度
│   │   │   │   ├── cron.py        定时任务
│   │   │   │   ├── worker.py      子 Agent
│   │   │   │   └── bus.py         消息总线
│   │   │   └── tools/             内置工具
│   │   │       ├── registry.py    工具注册表
│   │   │       ├── file_tool.py   文件读写
│   │   │       ├── bash_tool.py   Shell 执行
│   │   │       ├── web_tool.py    网页搜索
│   │   │       ├── mcp_search.py  搜索实现
│   │   │       ├── image_tool.py  图像生成
│   │   │       ├── doc_generator_tool.py PPT/Word/Excel
│   │   │       ├── research_tool.py 深度研究
│   │   │       └── multimodal_coordinator.py 多模态编排
│   │   └── models/              ← SQLAlchemy 数据模型
│   │       └── database.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── start.bat / stop.bat
├── frontend/                   ← Vue 3 前端
│   ├── src/
│   │   ├── views/              ← 页面组件
│   │   ├── components/         ← 通用组件
│   │   ├── stores/             ← Pinia stores
│   │   ├── api/                ← API 调用层（axios 封装）
│   │   └── App.vue
│   ├── package.json
│   ├── vite.config.ts
│   └── index.html
├── skills/                     ← 预置 Skill 包
├── deploy/                     ← Docker Compose
└── .omniagent/                 ← 运行时数据
    ├── data/omniagent.db       ← SQLite 数据库
    └── long_memory.db          ← 长期记忆
```

---

## 接口契约

### 统一响应格式

**后端不包装统一 code/data/msg**，各接口直接返回业务数据。FastAPI 自动处理序列化。

**HTTP 状态码约定**：
- `200` — 成功
- `400` — 参数错误
- `404` — 资源不存在
- `500` — 服务端错误

### 核心 Schema 定义（字段名源头）

**前端/后端都必须以此文件为准**：`backend/app/schemas.py`

```python
# === Chat ===
ChatRequest:
  message: str                   # 用户消息（必填）
  conversation_id: int|str|None  # 会话ID，null=创建新会话
  stream: bool = False
  use_tools: bool = True
  enable_skills: bool = False

ChatResponse (非流式):
  conversation_id: int
  content: str
  tool_calls: list[{
    name: str, arguments: dict,
    output: str, success: bool,
    duration_ms: float
  }]
  model: str
  latency_ms: float

# === Conversation ===
ConversationResponse:
  id: int
  title: str
  sessionKey: str | None       # 用于 abort 等操作
  created_at: datetime | None
  updated_at: datetime | None

# === Skill ===
SkillResponse:
  id: int
  name: str
  title: str
  triggers: list[str]
  version: str
  content: str
  run_count: int
  success_count: int
  efficiency: float            # success_count / run_count
  created_at: datetime | None
  updated_at: datetime | None
```

### SSE 流式事件类型（`POST /chat/stream`）

| 事件名 | 数据结构 | 说明 |
|--------|---------|------|
| `conversation` | `{id: string}` | 新会话创建时推送 |
| `skill_hint` | `{context: string}` | 匹配到 Skill |
| `long_memory` | `{context: string}` | 检索到长期记忆 |
| `tool_call` | `{toolCallId, name, phase:"start"\|"result", args, result?, success?, duration_ms?}` | 两阶段：start → result |
| `content` | `{chunk: string}` | 逐字推送 |
| `skill_created` | `{skill: string}` | 自动提炼新 Skill |
| `done` | `{conversation_id: string}` | 对话结束 |
| `aborted` | `{reason: string}` | 被中止 |
| `error` | `{error: string}` | 异常 |

---

## 前端约束

1. **禁止在组件中硬编码 API 字段名** — 所有字段名必须从类型定义或 API service 层引用
2. **SSE 必须用 fetch + ReadableStream** — Naive UI 的 EventSource 不支持 POST SSE，必须手动实现
3. **tool_call 事件分两阶段处理** — `phase: "start"` 显示 loading 卡片，`phase: "result"` 更新结果
4. **状态管理统一用 Pinia** — 不要混用 provide/inject 做跨组件状态
5. **API 调用统一走 `src/api/` 封装** — 不要在各组件里直接调 axios
6. **Base URL 通过环境变量配置** — 开发环境 `http://localhost:8000`

---

## 后端约束

1. **新增接口字段必须先改 `schemas.py`** — 这是唯一字段定义源头
2. **API 路由前缀规范** — 聊天 `/chat`、会话 `/conversations`、工具 `/tools`、Skill `/skills`、配置 `/config`、MCP `/mcp`、协调器 `/coordinator`、调度器 `/scheduler`、多模态 `/multimodal`、RAG `/rag`
3. **Agent 核心循环不变更原则** — `AgentCore.chat()` 流程：长期记忆检索 → Skill 匹配 → 多步工具调用循环 → Learner 记录 → 长期记忆写入。新增功能通过 Hook 或工具扩展，不直接改核心循环
4. **工具注册** — 新工具在 `app/core/tools/` 创建，通过 `tool_registry.register()` 注册，自动生成 Function Calling schema
5. **数据库迁移** — 字段变更需同步更新 SQLAlchemy model 和 Pydantic schema

---

## 禁止事项

| # | 禁止行为 | 原因 |
|---|---------|------|
| 1 | 不读 AI-CONTEXT.md 就开始写代码 | 会导致字段名凭空编造 |
| 2 | 凭空编造 API 字段名 | 字段名必须从 `schemas.py` 取 |
| 3 | 一次修改前后端两个方向 | 容易字段不一致，应分两次对话 |
| 4 | 改 AgentCore 核心循环 | 核心流程通过 Hook/工具扩展，不改主逻辑 |
| 5 | 前端组件直接调 axios | 必须走 `src/api/` 封装层 |
| 6 | 在 `schemas.py` 之外定义请求/响应模型 | 分散定义会导致字段不同步 |
| 7 | 修改 API 响应格式不更新 API.md | API.md 是前端对接的唯一文档 |

---

## 日常开发原则

| 原则 | 做法 |
|------|------|
| 一次只改一个模块 | "加 Skill 自动提炼" → "加定时任务 UI" 分开做 |
| 改完立刻验证 | 用 curl 调接口，或用 pytest 跑测试 |
| 增量提交 | 每个功能点一个 commit |
| 接口先定义 | 新功能先在 schemas.py 定义字段，确认后再写逻辑 |
| 禁止猜字段名 | 写前端代码前先读 schemas.py + API.md |
| 改完自检三步 | ① 字段名一致性 ② 引用有效性 ③ 是否破坏已有功能 |

---

## 当前状态

- **活跃功能**：前端 UI 开发（Vue 3 + Naive UI）
- **Phase 1 完成度**：后端核心 100%（Agent 循环、工具调用、记忆、Skill 匹配、MCP 协议）；前端 0%（刚启动）
- **已知问题**：无
- **最近变更**：生成本 AI-CONTEXT.md + API.md 接口文档
