# Phase 1 UI 设计升级方案

> 状态：**已规划，未实施** | 优先级：高 | 目标：先看效果再决定是否落地

---

## 一、现状分析

### 1.1 已有资产
- **框架**：Vue 3 + naive-ui + Pinia
- **图标**：原生 emoji（&#9883; &#128172; &#9881; 等）
- **动效**：仅流式三点弹跳动画（CSS keyframes）

### 1.2 当前 UI 问题
| 位置 | 问题 |
|------|------|
| 整体 | 侧边栏与聊天区无视觉分层，阴影太弱 |
| Logo | emoji 图标静态，缺少品牌感 |
| 导航项 | hover 仅变色，无位移或缩放 |
| 工具调用卡片 | 静态展开，缺少出现动画 |
| 消息气泡 | 缺少进入动画，FIFO 逐条出现 |
| 空状态 | 纯文字 + emoji，无吸引力 |
| 快捷按钮 | 样式单薄，无 hover 反馈 |
| 输入框 | 无聚焦动画 |
| 流式输出 | 仅三点弹跳，可升级为打字机光标 |
| 状态指示器 | 静态圆点，缺少呼吸动画 |

---

## 二、动画库选型

### 2.1 推荐方案（Vue 3 原生）

```
@vueuse/motion    ← 声明式动作（Vue 专用，比 GSAP/Framer 更轻）
lucide-vue-next   ← 专业图标库（替代 emoji）
@vueuse/core      ← 已安装，补充 useIntersectionObserver 等
```

**不选 `framer-motion`**：React 专用，在 Vue 中需要 Wrapper，性能损耗大。

**不选 `gsap`**：学习曲线陡，适合 ScrollTrigger 场景。当前项目无滚动叙事需求。

### 2.2 工具对应关系

| 需求 | 工具 | 原因 |
|------|------|------|
| 消息入场 | `@vueuse/motion` + CSS Transition | 逐条滑入，无序列表动画 |
| 卡片展开 | Vue `<Transition>` + CSS | naive-ui 兼容 |
| 工具卡片 | CSS `@keyframes` | 轻量，现有架构友好 |
| 快捷按钮 hover | CSS `transform: scale()` | 无需 JS |
| 状态呼吸灯 | CSS `animation` | 纯 CSS |
| 打字机效果 | CSS `step()` 或 Vue 实现 | 流式友好 |
| 导航项 hover | `@vueuse/motion` `useMotion()` | 滑块背景 |
| 图标 | `lucide-vue-next` | 替代 emoji，专业感 |

---

## 三、各页面动效规格

### 3.1 App.vue（布局 + 侧边栏）

```
Logo 区域
  - 静态显示即可，无需动画

导航项（nav-item）
  - hover：背景滑入（从左到右，200ms ease-out）
  - active：左侧蓝色滑条（4px 宽，高度与 item 等高）
  - 实现：CSS transition + 伪元素 sliding bg

状态指示器（status-dot）
  - 呼吸动画：opacity 0.4→1，scale 0.8→1，2s infinite
  - 连接断开时变红色 + 停止动画
```

### 3.2 ChatView.vue（对话界面）

```
空状态（empty-state）
  - 整体 fade-in（300ms）
  - 标题：stagger letter reveal（逐字出现，每字 30ms 延迟）
  - 快捷按钮：stagger 从下往上滑入（100ms 间隔）

消息入场（message 动画）
  - user 消息：从右滑入 + fade（250ms，ease-out）
  - assistant 消息：从左滑入 + fade（250ms，ease-out）
  - 注意：流式输出时最后一条不触发入场动画

工具调用卡片（tool-call-card）
  - 出现：height 从 0 展开 + fade（350ms，spring）
  - 展开后：轻微 pulse 边框高亮（success 绿色 / error 红色）
  - 折叠/展开结果区：Vue <Transition> height 动画

流式输出（streaming-indicator）
  - 改为打字机光标（| 闪烁，0.6s step-end infinite）
  - 替代当前三点弹跳

输入框聚焦
  - 边框颜色过渡（150ms）
  - 聚焦时背景轻微变亮
```

### 3.3 工具调用卡片（ToolCallCard）—— 独立组件

```
卡片结构：
  [图标] [工具名] [耗时]          ← header（始终可见）
  [参数展示区]（可选）            ← 可折叠
  [结果输出区]（可选）            ← 可折叠

动画：
  - 入场：从上方滑入 + fade（200ms）
  - 参数/结果展开：height + opacity（250ms）
  - 成功：边框左侧绿色高亮（4px）
  - 失败：边框左侧红色高亮 + 轻微抖动（shake 200ms）
```

### 3.4 SettingsView.vue / SkillsView.vue / MemoryView.vue

```
页面切换：fade + translateY（200ms）
卡片列表：stagger 出现（每项 50ms 间隔）
开关按钮：spring 滑动（naive-ui 已有）
```

---

## 四、色彩与视觉升级

### 4.1 图标替换（emoji → SVG）

| 位置 | emoji | 替换为 lucide 图标 |
|------|-------|------------------|
| Logo | &#9883; | `Bot` 或 `Sparkles` |
| 对话 | &#128172; | `MessageSquare` |
| Skill 市场 | &#9881; | `Puzzle` |
| 记忆面板 | &#128203; | `FileText` |
| 设置 | &#9881; | `Settings` |
| 用户头像 | &#128100; | `User` |
| 天气快捷 | &#127774; | `Sun` |
| 搜索快捷 | &#128269; | `Search` |
| 文件快捷 | &#128193; | `Folder` |

### 4.2 视觉增强

```
侧边栏：增加 subtle gradient（从左到右 rgba(79,138,255,0.05) → transparent）
Logo 区：增加底部辉光（box-shadow 向上发射）
导航 active：左侧 3px 蓝色滑条，非背景填充
快捷按钮：增加微光 hover 效果（box-shadow glow）
工具卡片 header：增加工具图标（WebSearch / FileText / Terminal 等）
```

---

## 五、依赖清单

```bash
npm install @vueuse/motion lucide-vue-next
```

- `@vueuse/motion`：~15KB gzip，声明式 Vue 动作
- `lucide-vue-next`：~50KB，提供 1000+ SVG 图标

**不需要安装**：
- framer-motion（React 专用）
- gsap（无滚动叙事需求）
- tailwind（已有 naive-ui 主题系统）
- three.js（无 3D 场景）

---

## 六、实施优先级

| 优先级 | 改动 | 难度 | 收益 |
|--------|------|------|------|
| P0 | 替换 emoji → lucide 图标 | 低 | 高 |
| P0 | 消息入场动画（滑入） | 低 | 高 |
| P0 | 工具卡片出现动画 | 低 | 高 |
| P1 | 导航 hover 滑块效果 | 低 | 中 |
| P1 | 流式打字机光标 | 低 | 中 |
| P1 | 状态呼吸灯 | 低 | 低 |
| P2 | 空状态 stagger 文字 | 中 | 中 |
| P2 | 工具卡片折叠交互 | 中 | 中 |
| P3 | 快捷按钮光效 | 低 | 低 |
| P3 | 页面切换过渡 | 中 | 低 |

---

## 七、效果预览说明

实施后主要变化：

1. **消息区**：AI 回复从左侧滑入，用户消息从右侧滑入，有层次感
2. **工具调用**：卡片出现时有弹性展开动画，成功/失败有颜色高亮
3. **导航栏**：hover 有背景滑入效果，active 有左侧蓝色滑条
4. **整体质感**：图标从 emoji 升级为专业 SVG，视觉统一度提升
5. **流式输出**：三点弹跳改为打字机光标，更接近真实对话感

实施方式为**增量修改现有 .vue 文件**，不改变组件逻辑，不破坏现有 API。
