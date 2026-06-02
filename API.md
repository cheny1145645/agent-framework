# OmniAgent API Reference

> Base URL: `http://localhost:8000`
> 所有请求/响应均为 JSON，SSE 流式接口返回 `text/event-stream`

---

## 1. Chat — 对话

### `POST /chat` — 同步对话

```json
// Request
{
  "message": "帮我查一下今天北京天气",
  "conversation_id": null,    // null 或已有会话ID
  "stream": false,
  "use_tools": true,          // 是否启用工具调用
  "enable_skills": false      // 是否启用 Skill 匹配
}

// Response
{
  "conversation_id": 1,
  "content": "今天北京多云转晴，气温 15-25°C...",
  "tool_calls": [
    {
      "name": "web_search", "arguments": {"query": "北京天气"},
      "output": "...", "success": true, "duration_ms": 320
    }
  ],
  "model": "qwen2.5:7b",
  "latency_ms": 1523
}
```

### `POST /chat/stream` — SSE 流式对话

请求体同上。返回 SSE 事件流：

| event | data | 说明 |
|-------|------|------|
| `conversation` | `{"id": "1"}` | 新会话ID（无 conversation_id 时返回） |
| `skill_hint` | `{"context": "..."}` | 匹配到的 Skill 上下文 |
| `long_memory` | `{"context": "..."}` | 检索到的长期记忆 |
| `tool_call` | `{"toolCallId":"...","name":"web_search","phase":"start","args":{...}}` | 工具调用开始 |
| `tool_call` | `{"toolCallId":"...","name":"web_search","phase":"result","success":true,"output":"...","duration_ms":320}` | 工具调用结果 |
| `content` | `{"chunk": "今天"}` | 流式文本片段 |
| `content` | `{"chunk": "北京"}` | ... |
| `skill_created` | `{"skill": "weather_query"}` | 自动提炼出新 Skill |
| `done` | `{"conversation_id": "1"}` | 对话完成 |
| `aborted` | `{"reason": "用户中止"}` | 被用户中止 |
| `error` | `{"error": "..."}` | 错误 |

### `POST /chat/abort` — 中止对话

```json
// Request
{ "sessionKey": "1", "runId": null }
// Response
{ "status": "aborting", "conversation_id": "1" }
```

### `DELETE /chat/session/{conv_id}` — 清除会话短期记忆

---

## 2. Conversations — 会话管理

### `GET /conversations` — 列出所有会话

```json
[
  { "id": 1, "title": "问天气", "sessionKey": "abc123", "created_at": "...", "updated_at": "..." }
]
```

### `POST /conversations` — 创建新会话

```json
// Request:  { "title": "新对话" }
// Response: { "id": 2, "title": "新对话", "sessionKey": "def456", "created_at": "...", "updated_at": "..." }
```

### `GET /conversations/{conv_id}` — 获取会话详情

### `DELETE /conversations/{conv_id}` — 删除会话（含消息和记忆）

---

## 3. Memory — 记忆

### `GET /memory/stats` — 记忆统计数据

### `GET /memory/conversations/{conv_id}/messages?limit=50` — 获取会话消息历史

```json
[
  {
    "id": 1, "role": "user", "content": "你好",
    "tool_calls": null, "model": null, "latency_ms": null,
    "created_at": "2026-04-25T10:00:00"
  },
  {
    "id": 2, "role": "assistant", "content": "你好！有什么可以帮你的？",
    "tool_calls": [], "model": "qwen2.5:7b", "latency_ms": 820,
    "created_at": "2026-04-25T10:00:01"
  }
]
```

### `GET /memory/long/` — 列出长期记忆（?category=x&limit=100）

```json
[
  { "id": "mem_1", "content": "用户偏好深色主题...", "category": "preference", "importance": 0.8, "tags": ["ui"], "created_at": "..." }
]
```

### `POST /memory/long/` — 添加长期记忆

```json
// Request:  { "content": "...", "category": "general", "importance": 0.5, "tags": [] }
// Response: { "id": "mem_2", "created_at": "..." }
```

### `POST /memory/long/search` — 语义检索

```json
// Request:  { "query": "用户喜欢什么颜色", "top_k": 5, "category": "preference" }
// Response: [ { "id":"mem_1", "content":"...", "category":"preference", ... } ]
```

### `DELETE /memory/long/{mem_id}` — 删除记忆

### `GET /memory/long/stats` — 长期记忆统计

---

## 4. Tools — 工具管理

### `GET /tools` — 列出所有可用工具

```json
{
  "tools": [
    { "name": "file_read", "description": "读取文件内容", "parameters": {"path": {"type":"string","description":"文件路径"}} },
    { "name": "web_search", "description": "网页搜索", "parameters": {"query": {"type":"string","description":"搜索关键词"}} },
    ...
  ]
}
```

### `GET /tools?category=file` — 按类别筛选

### `GET /tools/categories` — 列出所有工具类别

### `GET /tools/category/{category}` — 获取指定类别工具

### `POST /tools/invoke` — 手动调用工具

```json
// Request:  { "name": "web_search", "arguments": {"query": "天气"} }
// Response: { "name":"web_search", "arguments":{...}, "success":true, "output":"搜索结果...", "error":null, "duration_ms":320 }
```

---

## 5. Skills — Skill 管理

### `GET /skills` — 列出所有 Skill

```json
[
  {
    "id": 1, "name": "web_search", "title": "Web Search Enhancement",
    "triggers": ["搜索","查一下"], "version": "1.0.0",
    "content": "# 搜索策略...", "run_count": 12, "success_count": 10,
    "efficiency": 0.83, "created_at": "...", "updated_at": "..."
  }
]
```

### `POST /skills` — 创建 Skill

```json
// Request
{
  "name": "my_skill",
  "title": "我的技能",
  "triggers": ["触发词1", "触发词2"],
  "content": "# 技能内容 markdown...",
  "version": "1.0.0"
}
```

### `POST /skills/load-directory` — 从 `skills/` 目录批量导入 .md 文件

### `GET /skills/{skill_id}` — 获取 Skill 详情

### `DELETE /skills/{skill_id}` — 删除 Skill

---

## 6. Config — 配置

### `GET /config` — 获取当前配置（api_key 脱敏）

```json
{
  "provider": "ollama",
  "base_url": "http://localhost:11434/v1",
  "model": "qwen2.5:7b",
  "api_key": "***",
  "timeout": 120,
  "gateway_url": "ws://localhost:8000/gateway",
  "api_base": "http://localhost:8000",
  "gateway_token": ""
}
```

### `POST /config` — 更新 LLM 配置（运行时生效，重启恢复）

```json
{ "provider": "ark", "base_url": "https://ark.cn-beijing.volces.com/api/v3", "model": "...", "api_key": "sk-xxx", "timeout": 120 }
```

### `POST /config/gateway` — 更新 Gateway 配置

### `GET /config/test` — 测试 LLM 连接

```json
{ "ok": true, "message": "Ollama 连接成功" }
```

### `GET /config/models` — 列出可用模型

```json
{ "provider": "ollama", "models": [{"id":"qwen2.5:7b","name":"qwen2.5:7b"}, ...] }
```

---

## 7. Search Config — 搜索配置

### `GET /search-config/status` — 查看五层搜索降级状态

```json
{
  "layers": [
    {"layer":1, "engine":"DuckDuckGo", "key":"无需", "priority":"主体"},
    {"layer":2, "engine":"OpenWebSearch MCP", "key":"无需", "priority":"主体"},
    {"layer":3, "engine":"search-engine-tool", "key":"无需", "priority":"兜底1"},
    {"layer":4, "engine":"Bing 爬虫", "key":"无需", "priority":"兜底2"},
    {"layer":5, "engine":"Exa Search", "key":"可选（免费1000次/月）", "priority":"增强"}
  ]
}
```

### `GET /search-config/exa-key` — 查询 Exa Key 是否已配置

### `POST /search-config/exa-key` — 设置/清除 Exa Key

```json
{ "key": "exa-xxx" }
```

### `POST /search-config/test` — 测试所有搜索引擎

---

## 8. Agent Templates — Agent 模板

### `GET /agents/` — 列出所有模板

```json
{
  "agents": [
    { "id":"builtin_1", "name":"explorer", "display_name":"探索研究员", "description":"...", "role":"researcher", "system_prompt":"...", "blocked_tools":[], "allowed_tools":[], "max_iterations":8, "temperature":0.7 }
  ]
}
```

### `GET /agents/{name}` — 获取模板详情（含 `is_builtin` 标记）

### `POST /agents/` — 创建自定义模板

```json
{
  "name": "my_agent", "display_name": "我的助手", "description": "...",
  "role": "assistant", "system_prompt": "你是一个...",
  "blocked_tools": [], "allowed_tools": [], "max_iterations": 8, "temperature": 0.7
}
```

### `PUT /agents/{template_id}` — 更新模板（仅自定义）

```json
{ "display_name": "新名称", "temperature": 0.5 }
```

### `DELETE /agents/{template_id}` — 删除模板（仅自定义，内置不可删）

---

## 9. Coordinator — 多 Agent 编排

### `POST /coordinator/run` — 触发四阶段自动编排

```json
// Request
{
  "user_goal": "帮我分析代码库并找出潜在bug",
  "team_name": "default_team",
  "parent_agent_id": "main"
}
// Response
{
  "task_id": "coord_1a2b3c4d",
  "status": "running",
  "current_stage": "research",
  "message": "流水线已启动"
}
```

**四阶段**：Research → Synthesize → Implement → Verify

### `GET /coordinator/tasks` — 活跃任务列表

```json
{
  "count": 2,
  "tasks": [
    { "id":"coord_xxx", "status":"running", "current_stage":"implement", "user_goal":"...", "created_at":"..." }
  ]
}
```

### `GET /coordinator/{task_id}` — 任务详情（含各阶段结果 + final_output）

---

## 10. Scheduler — 定时任务

### `GET /scheduler/tasks` — 列出所有定时任务

### `POST /scheduler/tasks/cron` — 创建 Cron 任务

```json
{ "name": "每日天气", "cron_expr": "30 8 * * *", "action_type": "agent_chat", "action_config": {"message":"今天天气"}, "description": "每天早上8:30推送天气" }
```

### `POST /scheduler/tasks/interval` — 创建间隔任务

```json
{ "name": "定期检查", "interval_seconds": 3600, "action_type": "agent_chat", "action_config": {...} }
```

### `POST /scheduler/tasks/once` — 创建一次性任务

```json
{ "name": "提醒", "run_at": "2026-06-02T09:00:00", "action_type": "agent_chat", "action_config": {...} }
```

### `DELETE /scheduler/tasks/{task_id}` — 删除任务

### `POST /scheduler/tasks/{task_id}/run` — 立即执行

### `POST /scheduler/tasks/{task_id}/pause` — 暂停

### `POST /scheduler/tasks/{task_id}/resume` — 恢复

### `GET /scheduler/agents` — 列出子 Agent

### `POST /scheduler/agents` — 创建子 Agent

```json
{ "description": "代码审查助手", "model": "qwen2.5:7b" }
```

### `POST /scheduler/agents/tasks` — 分配任务给子 Agent

### `GET /scheduler/agents/tasks/{task_id}` — 查询子任务状态

### `GET /scheduler/messages?limit=100` — 消息总线历史

---

## 11. MCP — MCP Server 管理

### `GET /mcp/servers` — 列出已配置的 MCP Server

### `POST /mcp/servers` — 添加 MCP Server

```json
{
  "name": "github",
  "command": "npx",
  "args": ["-y", "@modelcontextprotocol/server-github"],
  "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_xxx"}
}
```

### `PATCH /mcp/servers/{name}` — 更新并重连

### `DELETE /mcp/servers/{name}` — 移除

### `POST /mcp/servers/test` — 测试连接

### `GET /mcp/tools` — 列出所有 MCP 工具

### `GET /mcp/presets` — 列出预置 MCP 工具

### `GET /mcp/presets/{name}` — 预置详情（含 `is_installed`）

### `POST /mcp/presets/{name}` — 一键安装预置

```json
{ "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "ghp_xxx"} }
```

---

## 12. Multimodal — 多模态生成

### `GET /multimodal/capabilities` — 能力列表

### `POST /multimodal/image/generate` — 图像生成

```json
{ "prompt": "一只猫在太空", "size": "1024x1024", "style": "vivid", "n": 1, "output_dir": null }
```

### `POST /multimodal/document/ppt` — 生成 PPT

```json
{
  "title": "季度汇报", "subtitle": "Q2 2026",
  "slides": [{"title":"页1","content":"..."}],
  "theme": "corporate", "output_path": null
}
```

### `POST /multimodal/document/word` — 生成 Word

```json
{ "title": "报告", "content": "正文内容...", "author": "我", "output_path": null }
```

### `POST /multimodal/document/excel` — 生成 Excel

```json
{ "title": "数据", "headers": ["姓名","分数"], "rows": [["张三",95],["李四",88]], "sheet_name": "Sheet1" }
```

### `POST /multimodal/research/deep` — 深度研究

```json
{ "topic": "AI Agent发展趋势", "depth": "medium", "angles": ["技术","商业"], "output_format": "report" }
```

### `POST /multimodal/research/compare` — 对比分析

```json
{ "subjects": ["React","Vue"], "criteria": ["性能","生态"], "output_format": "both" }
```

### `POST /multimodal/research/fact-check` — 事实核查

```json
{ "statement": "99%的开发者在用VS Code", "search_count": 5 }
```

### `POST /multimodal/coordinate` — 多模态编排（一次调用完成多种输出）

```json
{ "request": "帮我分析这个主题并发一份报告", "task_types": ["research","ppt"], "params": {} }
```

### `POST /multimodal/summary` — 内容摘要

```json
{ "content": "长文本...", "max_points": 5, "format": "bullet" }
```

---

## 13. RAG — 检索增强生成

### `POST /rag/query` — 混合检索（向量+BM25+Rerank）

```json
// Request
{
  "query": "用户喜欢什么颜色",
  "top_k": 5,
  "use_rerank": true,
  "use_bm25": true,
  "use_vector": true,
  "vector_weight": 0.7,
  "bm25_weight": 0.3
}
// Response
{
  "results": [{ "id":"mem_1","content":"...","category":"preference","importance":0.8,"source":"vector","score":0.92 }],
  "query": "用户喜欢什么颜色",
  "total": 1,
  "method": "hybrid_rerank"
}
```

### `POST /rag/ingest` — 文档入库

```json
{ "content": "文档内容...", "category": "document", "importance": 0.5, "tags": ["ai"] }
```

### `GET /rag/stats` — RAG 统计

---

## 14. WebSocket — Gateway

### `ws://localhost:8000/gateway`

WebSocket 实时双向通信通道，用于多通道消息平台接入（Telegram/Discord 等）。发送 JSON 消息，接收流式响应。
