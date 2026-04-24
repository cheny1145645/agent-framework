# OmniAgent 项目进度

**最后更新：2026-04-21**

---

## 当前状态

- 后端：http://localhost:8000 ✅ 运行中
- 前端：http://localhost:3000 ✅ 运行中（CDN Vue3）
- LLM：火山方舟 API ✅ 已集成
- 数据库：E:\agent-framework\data\omniagent.db

---

## Phase 1 ✅ 已完成

### 核心能力
- ✅ FastAPI 后端骨架
- ✅ Agent 核心循环（Plan-Execute-Review）
- ✅ 工具调用框架（file_read / bash_command / web_search / web_fetch）
- ✅ 火山方舟 API 集成（修复了 _build_input 格式问题）
- ✅ Vue 前端 + SSE 流式输出（修复了 JSON.parse 解码问题）
- ✅ **MCP 协议集成**（新增）
  - `core/mcp_client.py` - MCP 客户端
  - `api/mcp_api.py` - MCP Server 管理 API
  - 支持连接本地/远程 MCP Server

---

## Phase 2 ✅ 已完成

### Skill 系统
- ✅ Skill 解析器 (`core/skill/parser.py`)
  - TOML frontmatter + Markdown 解析
  - 章节提取
- ✅ Skill 触发匹配器 (`core/skill/matcher.py`)
  - 关键词精确匹配 + 模糊匹配
  - efficiency 加权排序
- ✅ Skill 自动提炼器 (`core/skill/learner.py`)
  - 从成功任务自动生成 Skill
  - 触发词提取 + 核心内容生成

### 多 Agent + 调度
- ✅ 消息总线 (`core/scheduler/bus.py`)
  - Pub/Sub 模式
  - 消息队列支持
- ✅ 子 Agent 执行器 (`core/scheduler/worker.py`)
  - 独立上下文
  - Worker 池管理
- ✅ APScheduler 定时任务 (`core/scheduler/cron.py`)
  - Cron 表达式
  - 间隔任务
  - 一次性任务
- ✅ Hook 系统 (`core/hooks.py`)
  - PreToolUse / PostToolUse
  - PreSession / PostSession
  - 内置安全检查 + 日志记录

### API 端点
- `GET/POST /api/mcp/servers` - MCP Server 管理
- `GET/POST /api/scheduler/tasks` - 定时任务
- `GET/POST /api/scheduler/agents` - 子 Agent 管理
- `GET /api/scheduler/messages` - 消息总线

---

## 待优化

### P1
1. 前端 Skill 市场页面 UI
2. 多 Agent 协作视图 UI
3. 定时任务管理 UI

### P2
1. 长期记忆（向量库）集成
2. Gateway 层（多通道接入）

---

## 启动命令

```powershell
# 终端1：后端
cd E:\agent-framework\backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 终端2：前端
cd E:\agent-framework
python -m http.server 3000
```

---

## 技术栈

- 后端：FastAPI + SQLAlchemy（async）+ aiosqlite + APScheduler
- LLM：火山方舟 API / Ollama
- 前端：Vue3（CDN）+ 原生 JS
- 数据库：SQLite
- 工具：BeautifulSoup + httpx
