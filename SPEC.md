# OmniAgent Framework — 完整策划案

> 版本：v0.2（重构版）
> 日期：2026-04-20
> 核心定位：融合 OpenClaw + Hermes Agent + WorkBuddy 的下一代本地优先 AI Agent 框架

---

## 一、项目愿景

**一句话定位**：一款面向开发者与极客的本地优先 Agent 框架，融合 OpenClaw 的企业级架构、Hermes 的闭环学习、WorkBuddy 的 Skill 工程化，做到"越用越聪明、多 Agent 协作、全平台接入"。

**三个核心目标**：

1. **越用越聪明**：任务完成后自动将解决方案提炼成可复用 Skill，形成"经验积累→能力增长"的正向飞轮
2. **多 Agent 并行**：主 Agent 拆解任务，子 Agent 独立执行并行协作，结果智能汇总
3. **全平台接入**：复用 OpenClaw 的多通道网关架构，支持 20+ 消息平台一键接入

---

## 二、技术选型

| 层次 | 技术选型 | 理由 |
|------|---------|------|
| 核心运行时 | Python 3.11+（FastAPI） | 用户技术栈，复用 FastAPI 项目经验 |
| 网关层 | FastAPI 直接处理 SSE/WebSocket | 减少维护成本，协议处理足够用 |
| 前端 UI | Vue 3 + Naive UI | 深色主题，企业级组件库 |
| 记忆存储 | SQLite（中期）+ JSON 文件（长期）+ 向量库（知识） | 三层分离，各司其职 |
| Skill 管理 | 本地 Markdown + TOML frontmatter | Hermes 的简洁 + WorkBuddy 的工程化 |
| 定时任务 | APScheduler（iCalendar RRULE） | 原生定时调度，不需要外部 cron |
| 工具协议 | MCP（Model Context Protocol） | 标准化生态，OAuth 认证 |
| 部署方案 | Docker Compose + pip wheel 离线包 | 一键部署，无需用户配置环境 |

---

## 三、融合架构总览

基于五层融合思路构建 OmniAgent：

```
┌──────────────────────────────────────────────────────────────┐
│                        Frontend (Vue 3)                       │
│              对话界面 / Skill 市场 / 工作区 / 设置              │
└──────────────────────────┬───────────────────────────────────┘
                           │  HTTP / SSE / WebSocket
┌──────────────────────────▼───────────────────────────────────┐
│                      Gateway Layer                            │
│              （OpenClaw 架构：协议适配 + 消息路由）              │
│         支持 20+ 消息平台：Telegram / Discord / Slack /        │
│         WeChat / DingTalk / Feishu / WhatsApp / Line ...     │
└──────────────────────────┬───────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────┐
│                       Agent Core                               │
│         （Hermes Plan-Execute-Review 三段式 + WorkBuddy Hook）  │
│  ┌─────────┐    ┌──────────────┐    ┌──────────────────┐      │
│  │ Planner  │ →  │   Executor   │ →  │    Reviewer     │      │
│  │ (任务拆解)│    │ (工具调度)   │    │  (质量检查+反思) │      │
│  └─────────┘    └──────────────┘    └────────┬─────────┘      │
│                                                │               │
│                                    ┌───────────▼───────────┐   │
│                                    │    Skill Loop         │   │
│                                    │  (任务完成→提炼Skill)  │   │
│                                    └───────────────────────┘   │
└──────────────────────────┬───────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────┐
│                    Memory Engine                               │
│          （三层记忆：Hermes 创新 + WorkBuddy 文件格式）          │
│  ┌───────────┐   ┌───────────────┐   ┌──────────────────┐     │
│  │  短期      │   │   中期         │   │    长期          │     │
│  │ in-context │   │ SQLite/JSON   │   │  向量库 + JSON   │     │
│  └───────────┘   └───────────────┘   └──────────────────┘     │
└──────────────────────────┬───────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────┐
│                     Tool Layer                                 │
│              （MCP 协议 + OpenClaw 权限体系）                   │
│  内置工具：FileSystem / WebSearch / CodeRunner / Git / Memory   │
│  MCP 扩展：OAuth 标准认证 / 细粒度授权（once/session/always）    │
└───────────────────────────────────────────────────────────────┘
```

---

## 四、核心模块详细设计

### 4.1 Gateway Layer — 多通道接入（取自 OpenClaw）

**设计思路**：OpenClaw 的网关层是整个架构最清晰的分层。将消息协议适配和业务逻辑完全分离，网关负责解析各平台消息格式，转换为统一的内部事件。

**支持通道**：

| 通道 | 优先级 | 协议 |
|------|--------|------|
| Web UI | P0 | HTTP + SSE + WebSocket |
| REST API | P0 | HTTP/JSON |
| Telegram | P1 | Bot API + Webhook |
| Discord | P1 | Bot API + Gateway |
| Slack | P1 | RTM / Events API |
| WeChat | P2 | 企业微信 / 个人微信 Hook |
| DingTalk | P2 | Outgoing Robot |
| Feishu | P2 | Outgoing Robot |
| WhatsApp | P3 | WhatsApp Business API |
| Line | P3 | Line Messaging API |
| Email | P3 | IMAP / SMTP |

**统一消息格式**：

```python
class UnifiedMessage:
    platform: str           # "telegram", "discord", "slack" ...
    channel_id: str         # 渠道标识
    user_id: str            # 用户标识
    content: str            # 消息内容
    metadata: dict          # 平台原生元数据
    timestamp: datetime
```

**文件**：`gateway/` — 路由分发、协议适配器

---

### 4.2 Agent Core — 三段式编排（取自 Hermes + WorkBuddy Hook）

**设计思路**：Hermes 的 Plan-Execute-Review 三段式是最直观的 Agent 循环，WorkBuddy 的 Hook 系统让每一步都可插拔拦截。

```
用户输入
    │
    ▼
┌──────────────┐
│   PreHook    │  ← 拦截器：敏感词过滤 / 权限预检
└──────┬───────┘
    │
    ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────────┐
│   Planner    │ →  │   Executor   │ →  │    Reviewer     │
│   任务拆解    │    │   工具调度    │    │  质量检查+反思   │
└──────────────┘    └──────────────┘    └────────┬─────────┘
                                                  │
                                    ┌─────────────▼─────────┐
                                    │      Skill Loop       │
                                    │  任务完成→提炼Skill   │
                                    │  (Hermes核心创新)      │
                                    └───────────────────────┘
    │
    ▼
┌──────────────┐
│  PostHook    │  ← 拦截器：记忆存储 / 统计记录
└──────────────┘
    │
    ▼
用户输出
```

**Planner（任务拆解）**：
- 将用户意图拆解为有序任务列表
- 支持并行任务识别（无依赖任务可并行执行）
- 输出任务依赖图（DAG）

**Executor（工具调度）**：
- 顺序或并行执行任务
- 调用 Tool Layer，执行 MCP 工具
- 记录中间结果到 Memory Engine

**Reviewer（质量检查 + 反思）**：
- 检查输出质量，决定是否重试
- 调用子 Agent 补充执行
- 触发 Skill 提炼逻辑
- 自我反思与错误归纳

**Hook 系统（WorkBuddy 创新）**：

| 事件 | 触发时机 | 用途 |
|------|---------|------|
| `PreToolUse` | 工具调用前 | 权限检查、参数校验 |
| `PostToolUse` | 工具调用后 | 结果缓存、日志记录 |
| `Stop` | Agent 停止时 | 资源清理 |
| `SessionStart` | 会话开始时 | 上下文加载 |

**文件**：`core/agent.py` — 核心编排；`core/hooks/` — Hook 系统

---

### 4.3 Memory Engine — 三层记忆（取自 Hermes + WorkBuddy 文件格式）

**设计思路**：三层分离而不是用一个向量库通吃。短期用 context window 管理，中期用 SQLite 做精确 CRUD，长期用向量库做语义检索。

**三层架构**：

| 层级 | 存储 | 生命周期 | 用途 | 检索方式 |
|------|------|---------|------|---------|
| 短期 | in-context（Messages） | 会话内 | 当前任务上下文 | 直接读取 |
| 中期 | SQLite + JSON 文件 | 跨会话 | 用户偏好、项目状态、工具调用历史 | SQL 查询 |
| 长期 | 向量库 + JSON/Markdown | 持久化 | 记忆摘要、Skill、用户画像 | 向量相似度 |

**短期记忆**：
- 通过 context window 管理
- 超过阈值自动压缩（摘要生成）
- 参考 Hermes 的对话历史管理

**中期记忆（SQLite Schema）**：

```sql
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT,
    started_at DATETIME,
    ended_at DATETIME,
    summary TEXT
);

CREATE TABLE tool_calls (
    id INTEGER PRIMARY KEY,
    session_id TEXT,
    tool_name TEXT,
    arguments TEXT,      -- JSON
    result TEXT,
    duration_ms REAL,
    success BOOLEAN,
    created_at DATETIME
);

CREATE TABLE memories (
    id TEXT PRIMARY KEY,
    category TEXT,       -- "preference", "project", "skill", "context"
    content TEXT,
    importance REAL,     -- 0.0-1.0
    tags TEXT,           -- JSON array
    created_at DATETIME,
    updated_at DATETIME
);
```

**长期记忆**：
- 向量库存储记忆摘要语义索引
- JSON/Markdown 文件存储 Skill 和用户画像
- WorkBuddy 的文件格式：`memory/YYYY-MM-DD.md` + `MEMORY.md`

**文件**：`core/memory/` — short.py / mid.py / long.py

---

### 4.4 Skill Engine — 闭环学习（取自 Hermes + WorkBuddy 版本管理）

**设计思路**：这是 OmniAgent 最核心的差异化能力。Hermes 的闭环学习是灵魂，WorkBuddy 的版本管理让 Skill 可追踪、可协作。

**Skill 文件格式**（WorkBuddy 格式 + Hermes 理念）：

```markdown
---
title: "Web Search Enhancement"
name: "web_search"
trigger:
  - "搜索"
  - "查一下"
  - "weather"
  - "news"
version: "1.0.0"
author: "OmniAgent-Auto"
created: "2026-04-20"
updated: "2026-04-20"
efficiency: 0.85        -- 历史成功率
run_count: 12          -- 运行次数
dependencies: []        -- 依赖的 Skill
allowed_tools:
  - "web_search"
  - "web_fetch"
metadata:
  language: "zh-CN"
  tags: ["search", "tool", "enhancement"]
---

# 触发条件

当用户意图涉及信息检索、新闻查询、天气查询时激活。

# 核心经验

五层降级搜索策略（全部免费，无需 Key）：
1. **DuckDuckGo**：零配置，最稳定，官方 Lite API
2. **OpenWebSearch MCP**：腾讯云托管版，多引擎聚合（bing/duckduckgo/baidu）
3. **search-engine-tool**：Google/Bing/DuckDuckGo/Yahoo 多引擎直调
4. **Bing 爬虫**：零配置保底
5. **Exa Search**：需 Key（免费1000次/月），专为 LLM 设计

自动降级：按 1→2→3→4→5 顺序尝试，任一成功即返回。Exa Key 可选，配了质量更高。

# 关键参数

- max_results: 10
- timeout: 15
- fallback: "所有搜索引擎均不可用，请检查网络"
```

**Skill 生命周期**：

```
用户任务完成
    │
    ▼
Reviewer 评估
是否值得提炼？ ──否──→ 结束
    │
   是
    ▼
自动生成 Skill.md
    │
    ▼
存入 ~/.omniagent/skills/
    │
    ▼
Skill 激活（触发词匹配）
    │
    ▼
指导 Agent 行为
    │
    ▼
运行记录更新 efficiency
    │
    ▼
同领域 Skill 可合并版本
```

**Skill 版本管理（WorkBuddy 创新）**：

- 每个 Skill 有 `version` 字段（semver 格式）
- Skill 市场支持版本检测和更新提示
- Skill 之间可声明 `dependencies`
- 低效率 Skill（efficiency < 0.5）自动降权

**Skill 市场**：
- 本地目录安装：`~/.omniagent/skills/`
- GitHub URL 拉取
- 在线 Skill 市场发现

**文件**：`core/skill/` — parser.py / matcher.py / learner.py

---

### 4.5 Task Scheduler — 多 Agent 编排（取自 WorkBuddy Team + Hermes 子 Agent）

**设计思路**：WorkBuddy 的 Team 模式是最成熟的多 Agent 协作方案，Hermes 的子 Agent 隔离保证了上下文不污染。

**任务类型**：

| 类型 | 说明 | 通信方式 |
|------|------|---------|
| 同步任务 | 主 Agent 直接执行，结果返回 | 直接返回 |
| 异步任务 | 子 Agent 执行，结果通过消息总线回调 | Pub/Sub |
| 定时任务 | RRULE 规则触发，APScheduler 驱动 | 消息总线 + 通知 |

**子 Agent 隔离**：
- 每个子 Agent 有独立 context，不污染主 Agent
- 通过 `send_message` 机制通信
- 结果汇总后主 Agent 整合输出
- 子 Agent 可用不同模型（节省成本）

**多 Agent 协作视图**：
- 主 Agent 任务拆分树状图
- 子 Agent 执行状态实时反馈
- 结果合并预览

**RRULE 定时任务**（WorkBuddy 经验）：
- 支持 Cron 表达式和 iCalendar RRULE
- 一次性任务和循环任务
- 任务队列持久化（重启不丢失）

**文件**：`core/scheduler/` — worker.py / bus.py / cron.py

---

### 4.6 Tool Layer — MCP 协议 + 权限体系（取自 OpenClaw RBAC + Hermes 安全）

**内置工具**：

| 工具 | 功能 | 安全级别 |
|------|------|---------|
| `file_read` | 读取文件，带路径安全检查 | medium |
| `file_write` | 写入文件，黑名单模式限制系统目录 | high |
| `bash_command` | Shell 命令执行，超时控制 | critical |
| `web_search` | 搜索增强知识（Bing） | low |
| `web_fetch` | 网页内容抓取 | low |
| `code_interpreter` | Python 代码执行（安全沙箱） | high |
| `memory_read` | 记忆读取 | medium |
| `memory_write` | 记忆写入 | medium |
| `skill_invoke` | 触发其他 Skill | medium |
| `task_spawn` | 启动子 Agent | high |

**MCP 扩展**：
- 第三方 MCP Server 通过配置注入
- OAuth 标准认证
- 权限分级：

| 级别 | 说明 |
|------|------|
| once | 每次都需授权 |
| session | 本会话内有效 |
| always | 永久信任（需管理员确认） |
| deny | 永远拒绝 |

**五层安全防线（来自 Hermes）**：

1. 工具级权限检查
2. 内容安全过滤（PreHook）
3. 敏感操作二次确认
4. 操作审计日志
5. MCP 注入扫描

**文件**：`core/tools/` — base.py / file_tool.py / bash_tool.py / web_tool.py

---

## 五、Skill 系统详细规格

### 5.1 Skill 触发机制

**触发匹配算法**：

```
用户输入
    │
    ▼
向量化（all-MiniLM-L6-v2 或 BGE-M3）
    │
    ▼
Top-K 匹配（与所有 Skill 的 trigger 向量做余弦相似度）
    │
    ▼
efficiency 加权（历史成功率高的 Skill 优先）
    │
    ▼
阈值过滤（similarity > 0.6 且 efficiency > 0.3）
    │
    ▼
激活 Top-1 Skill 注入上下文
```

**多 Skill 同时激活**：支持多个 Skill 同时匹配，但按加权得分排序，依次注入上下文。

### 5.2 Skill 自动提炼流程

```python
# 触发条件
if review_result.quality > 0.8 and run_count < 3:
    # 任务完成质量高但 Skill 不存在或运行次数少
    trigger_skill_extraction()
    
# 提炼过程
1. 提取任务关键参数（tool_calls, arguments, result_summary）
2. 生成 trigger 触发词列表（从用户意图中抽取）
3. 写入 SKILL.md 文件（TOML frontmatter + Markdown 内容）
4. 更新 efficiency = 1.0（初始值）
```

### 5.3 Skill 市场协议

```python
class SkillPackage:
    name: str
    version: str           # semver
    description: str
    author: str
    repository: str        # GitHub URL
    readme: str            # Markdown
    skill_md: str           # SKILL.md 内容
    dependencies: list[str]
    checksum: str          # SHA256
```

---

## 六、前端 UI 设计

### 6.1 整体风格

**参考**：Notion + Linear + GitHub Copilot 的融合感

- 深色主题为主（93% 开发者偏好），支持浅色切换
- 字体：Inter + JetBrains Mono（代码块）
- 色彩体系：蓝灰主色 + 功能色点缀（绿=成功 / 红=错误 / 黄=警告）
- 组件：Naive UI Pro 风格，卡片式布局，留白充足

### 6.2 核心页面

| 页面 | 功能 | 设计要点 |
|------|------|---------|
| **对话首页** | 聊天输入 + 流式输出 | 底部输入框，消息左对齐 AI 右对齐用户，分段显示工具调用卡片 |
| **Skill 市场** | 浏览/安装/管理 Skill | 卡片列表，支持搜索、评分、安装数排序、版本更新提示 |
| **工作区** | 项目管理，多 Agent 协作视图 | 左侧项目树，右侧多 Tab 子 Agent 终端 |
| **记忆面板** | 三层记忆可视化 | 饼图/时间线展示记忆分布，可编辑/删除/搜索 |
| **任务中心** | 定时任务/异步任务状态 | Kanban 布局（待处理/进行中/完成） |
| **设置页** | 模型配置/MCP 工具/权限 | 分组卡片，连接测试实时反馈 |

### 6.3 关键交互

- **工具调用可见**：每次工具调用显示为可展开卡片（工具名 + 参数 + 结果 + 耗时）
- **流式输出骨架屏**：SSE 到达前显示加载动画
- **Skill 推荐**：根据上下文自动推荐可用 Skill，带一键激活
- **记忆摘要**：每次会话结束弹出"本次记忆摘要"，用户可编辑后保存
- **子 Agent 状态**：工作区实时显示子 Agent 执行进度

---

## 七、分阶段开发计划

### Phase 1：核心能力 —— 模型能用工具 + MCP 配置（2-3 周）

**目标**：让模型真正具备工具调用能力，跑通"对话→意图识别→工具执行→结果输出"的完整闭环，同时支持灵活接入 MCP 扩展。

**核心问题**：Agent 能不能用工具？这是 OmniAgent 和普通 LLM 对话的本质区别。Phase 1 就解决这个问题。

**交付物**：

- [ ] FastAPI 后端骨架（目录结构、依赖、配置）
- [ ] Agent 核心循环（Plan-Execute-Review）
- [ ] 工具调用框架（意图识别 → 参数提取 → 执行 → 结果解析）
- [ ] 3 个内置工具（file_read / bash_command / web_search）
- [ ] MCP 协议集成（MCP Server 配置接口 + 连接测试 + 工具透传）
- [ ] 短期会话记忆（context window 管理）
- [ ] Vue 前端对话界面 + SSE 流式输出
- [ ] 工具调用可视化卡片（执行过程可见）
- [ ] Docker Compose 一键启动

**验收标准**：
1. 用户输入"帮我查一下今天的北京天气"，Agent 自动调用 web_search，返回结果，全过程（意图→工具调用→结果）可见
2. 用户在设置页添加一个 MCP Server URL，Agent 能列出并调用其提供的工具

**阶段本质**：**"工具能用"** — 不是 Skill，不是子 Agent，就是最朴素的"模型调用工具"。

---

### Phase 2：能力扩展 —— Skill 系统 + 多 Agent + 企业特性（3-4 周）

**目标**：在 Phase 1 基础上扩展智能能力：让 Agent 能记住经验（Skill）、能分身后并行工作（多 Agent）、能定时执行任务。

**核心问题**：Agent 能不能越用越聪明？能不能同时做多件事？Phase 2 解决这些问题。

**交付物**：

- [ ] Skill 解析器（TOML frontmatter + Markdown 内容）
- [ ] Skill 触发匹配（向量相似度 + efficiency 加权）
- [ ] Skill 自动提炼（Reviewer 触发，从成功任务中提取）
- [ ] Skill 市场页面（浏览/安装/评分/版本管理）
- [ ] 子 Agent 独立执行 + 消息总线
- [ ] 多 Agent 协作视图 UI
- [ ] APScheduler 定时任务（RRULE 规则）
- [ ] 中期记忆（SQLite 持久化：用户偏好、工具调用历史）
- [ ] 长期记忆（向量库：BGE-M3 语义索引）
- [ ] RBAC 权限体系（角色/工具/用户）
- [ ] Hook 系统（PreHook/PostHook/Stop/SessionStart）

**验收标准**：
1. Agent 完成一个任务后，下次遇到类似任务自动调用之前积累的 Skill
2. 用户发起一个复杂任务，Agent 自动拆解并分配给 2 个子 Agent 并行执行，结果汇总
3. 用户设置"每天早 8 点推送天气摘要"，任务按时执行

**阶段本质**：**"能用更多能力"** — Skill 让经验可复用，多 Agent 让并行成为可能，定时任务让自动化落地。

---

### Phase 3：生态完善 —— 多通道 + 分发部署（2-3 周）

**目标**：让 OmniAgent 从"工具"变成"平台"：支持多消息通道接入、完善 Skill 生态、做到一键分发部署。

**核心问题**：别人能不能用？能不能在任何地方用？Phase 3 解决这些问题。

**交付物**：

- [ ] Gateway 层（Telegram / Discord / Slack 接入，Web UI 作为默认）
- [ ] 更多消息通道（WeChat / DingTalk / Feishu 接入）
- [ ] MCP Server 扩展市场（在线发现 + 一键安装）
- [ ] Skill GitHub 发布协议（版本检测 + 自动拉取更新）
- [ ] pip wheel 离线打包方案
- [ ] 完整部署文档 + 视频教程
- [ ] 性能优化（并发/缓存/索引）

**验收标准**：
1. 用户在 Telegram 上给 Bot 发消息，OmniAgent 能回复（Web UI 之外的通道）
2. 用户 B 从 GitHub 安装用户 A 发布的 Skill 包，无需配置直接使用
3. 用户下载离线安装包，pip install 后 docker-compose up 即可运行

**阶段本质**：**"能传播"** — 从个人工具变成可分发的平台产品。

---

### Phase 4：持续迭代（上线后）

- Skill 合并与版本进化（A/B 测试自动选择最优 Skill）
- 更多平台通道
- 自我反思增强（Phase 1-3 由人工定义 Skill，Phase 4 让 Agent 自我评判 Skill 质量）
- 性能调优与监控

---

## 八、目录结构

```
E:\agent-framework\
│
├── backend/                      # Python FastAPI 后端
│   ├── app/
│   │   ├── core/
│   │   │   ├── agent.py         # Agent 核心编排（Plan-Execute-Review）
│   │   │   ├── hooks.py         # Hook 事件系统
│   │   │   ├── memory/           # 三层记忆
│   │   │   │   ├── short.py      # 短期（context）
│   │   │   │   ├── mid.py        # 中期（SQLite）
│   │   │   │   └── long.py       # 长期（向量库 + JSON）
│   │   │   ├── skill/            # Skill 引擎
│   │   │   │   ├── parser.py     # TOML/MD 解析
│   │   │   │   ├── matcher.py    # 触发匹配
│   │   │   │   └── learner.py    # 自动提炼
│   │   │   ├── scheduler/        # 任务调度
│   │   │   │   ├── worker.py     # 子 Agent
│   │   │   │   ├── bus.py        # 消息总线
│   │   │   │   └── cron.py       # 定时触发（RRULE）
│   │   │   └── tools/            # 内置工具
│   │   │       ├── base.py        # 工具基类
│   │   │       ├── file_tool.py  # 文件读写
│   │   │       ├── bash_tool.py  # Shell 执行
│   │   │       ├── web_tool.py   # 搜索
│   │   │       └── security.py   # 权限检查
│   │   ├── gateway/              # 多通道接入（OpenClaw 架构）
│   │   │   ├── server.py         # HTTP/WebSocket/SSE
│   │   │   ├── router.py         # 消息路由
│   │   │   └── channels/         # 各平台适配器
│   │   │       ├── telegram.py
│   │   │       ├── discord.py
│   │   │       └── ...
│   │   ├── api/                  # API 路由
│   │   │   ├── chat.py
│   │   │   ├── skill.py
│   │   │   ├── memory.py
│   │   │   ├── task.py
│   │   │   └── tool.py
│   │   ├── models/               # Pydantic 模型
│   │   └── main.py               # FastAPI 入口
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/                     # Vue 3 前端
│   ├── src/
│   │   ├── views/               # 页面
│   │   │   ├── ChatView.vue
│   │   │   ├── SkillMarket.vue
│   │   │   ├── Workspace.vue
│   │   │   ├── MemoryPanel.vue
│   │   │   ├── TaskCenter.vue
│   │   │   └── Settings.vue
│   │   ├── components/           # 组件
│   │   ├── stores/               # Pinia 状态
│   │   └── api/                  # API 调用
│   ├── package.json
│   └── vite.config.ts
│
├── skills/                       # 预置 Skill 包
│   ├── web_search/
│   ├── code_assistant/
│   └── research/
│
├── deploy/                       # 部署相关
│   ├── docker-compose.yml
│   ├── install.bat               # Windows 一键安装
│   └── offline/                  # pip wheel 离线包
│
└── docs/                         # 文档
    ├── README.md
    ├── ARCHITECTURE.md           # 架构设计文档
    ├── SKILL_FORMAT.md           # Skill 格式说明
    └── DEPLOY.md                 # 部署指南
```

---

## 九、依赖清单

```
# backend/requirements.txt
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
sse-starlette>=1.8.0
sqlalchemy>=2.0.0
aiosqlite>=0.19.0
chromadb>=0.4.22
sentence-transformers>=2.2.2
httpx>=0.26.0
apscheduler>=3.10.0
pydantic>=2.5.0
pydantic-settings>=2.1.0
loguru>=0.7.2
python-multipart>=0.0.6

# frontend/package.json
vue>=3.4.0
naive-ui>=2.38.0
pinia>=2.1.0
vue-router>=4.2.0
@vueuse/core>=10.7.0
axios>=1.6.0
```

---

## 十、关键设计决策

**1. 为什么三层记忆不用向量库通吃？**
向量库擅长模糊匹配，但中期记忆（用户偏好、项目配置）需要精确 CRUD，SQLite 更高效。长期记忆用向量库做语义检索。职责分离，避免用错场景。

**2. 为什么不用 LangChain/LangGraph？**
LangChain 是通用框架，设计上偏向云端和 API Key 模式。OmniAgent 场景是本地优先 + 多 Agent 协作 + Skill 闭环，LangGraph 的图结构不够灵活。从头写核心逻辑，复用其部分工具调用思想即可。

**3. Skill 自动提炼的质量如何保证？**
Phase 1-2 用规则触发（任务完成 + 成功率 > 80%），Phase 3 引入 LLM 评判。Skill 有 `efficiency` 字段记录历史表现，低质量 Skill 自动降权。

**4. 子 Agent 通信为什么不用 Redis/RabbitMQ？**
Phase 1-2 用本地内存消息总线足够。重载场景下再上 Redis Pub/Sub，不提前过度工程化。

**5. 为什么优先接入 Telegram/Discord 而不是微信？**
Telegram/Discord 有成熟的 Bot API，Webhook 接入简单。微信需要企业资质或个人微信易被封号，优先级放 P2。

---

## 十一、风险与对策

| 风险 | 应对 |
|------|------|
| Skill 自动提炼质量不可控 | Phase 1-2 先不做，用人工撰写 Skill 验证流程；Phase 3 再上自动提炼 |
| 子 Agent 通信复杂度过高 | Phase 1-2 用本地内存消息总线，不上 Redis/RabbitMQ |
| 多通道接入维护成本高 | 抽象统一消息格式，各平台适配器独立维护 |
| Docker 离线部署包过大 | 按需拆分 backend/frontend/frontend-deps 三个镜像 |
| 前端 UI 工作量太大 | Phase 1 只做对话界面，其他页面后续迭代 |

---

*本文档为 OmniAgent 核心策划案，融合了 OpenClaw 的企业级架构、Hermes 的闭环学习、WorkBuddy 的 Skill 工程化。随着开发进展持续更新。*

*核心原则：先跑核心闭环，再迭代周边功能；先有，再好。*
