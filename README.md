# OmniAgent Framework

> 融合 OpenClaw + Hermes + WorkBuddy 的自研 Agent 框架
> "越用越聪明、多 Agent 协作、可分发部署"

---

## 快速启动

### 方式一：Windows 一键启动（推荐）

```bash
cd backend
start.bat
```

### 方式二：Docker 一键部署

```bash
cd deploy
docker-compose up -d
```

### 方式三：手动启动

```bash
# 后端
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# 前端（新开窗口）
cd frontend
npm install
npm run dev
```

---

## 前置要求

- **Python 3.11+**
- **Ollama**（本地 LLM）或其他兼容 OpenAI API 的服务
  ```bash
  ollama pull qwen2.5:7b
  ollama serve
  ```

---

## 功能概览

| 功能 | 说明 |
|------|------|
| &#128172; 对话 | SSE 流式输出，工具调用可见 |
| &#9889; 工具调用 | file_read / bash_command / web_search / web_fetch |
| &#128203; 三层记忆 | 短期（context）+ 中期（SQLite）+ 长期（Skill） |
| &#9881; Skill 系统 | 自动提炼 + 版本管理 + 触发匹配 |
| &#128337; 定时任务 | APScheduler RRULE 规则驱动 |
| &#128274; 权限控制 | 工具级细粒度授权 |

---

## 项目结构

```
backend/          Python FastAPI 后端
  app/
    core/        Agent Core / 记忆 / 工具 / Skill
    api/         REST API 路由
    models/      SQLAlchemy 数据模型
frontend/        Vue 3 + Naive UI 前端
deploy/          Docker Compose 部署配置
skills/          预置 Skill 包
```

---

## 访问地址

- 前端：http://localhost:5173
- API 文档：http://localhost:8000/docs

---

## 开发说明

### 启动后端（开发模式）
```bash
cd backend
venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```

### 启动前端（开发模式）
```bash
cd frontend
npm install
npm run dev
```

### 停止服务
```bash
cd backend
stop.bat
```

---

## Phase 2 预告

- [ ] Skill 自动提炼（Reviewer 触发）
- [ ] 子 Agent 并行调度 + 消息总线
- [ ] Skill 市场 UI（浏览/安装/评分）
- [ ] RBAC 权限体系
- [ ] pip wheel 离线打包

---

*OmniAgent — 让 AI 越用越聪明。*
