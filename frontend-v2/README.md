# OmniAgent 前端

## CDN 方式（无需 npm，直接浏览器打开）

直接打开 `index.html`，零配置。

## Vite 开发方式（完整功能）

```bash
cd frontend
npm install
npm run dev    # 开发模式，localhost:3000
npm run build  # 构建生产版本到 dist/
```

安装后，`npm run dev` 启动 Vite 开发服务器，提供：
- 6 个完整页面（对话 / Skill 市场 / 记忆面板 / 工作区 / 任务中心 / 设置）
- Vue Router 路由导航
- 完整 Naive UI 组件库

## API 代理

Vite 开发服务器自动代理 `/api` 请求到 `http://localhost:8000`，无需额外配置。
