<template>
  <div class="chat-layout">
    <!-- 左侧会话列表 -->
    <div class="conv-list">
      <!-- 玻璃态模糊背景 -->
      <div class="conv-list-bg"></div>
      <div class="conv-header">
        <span class="conv-title">对话列表</span>
        <n-button size="small" @click="handleNewChat" :loading="store.isStreaming">
          <template #icon>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" style="width:13px;height:13px"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          </template>
          新对话
        </n-button>
      </div>

      <div class="conv-items">
        <div
          v-for="conv in store.conversations"
          :key="conv.id"
          class="conv-item"
          :class="{ 'conv-item-active': store.conversationId === conv.id }"
          @click="store.loadConversation(conv.id)"
        >
          <span class="conv-item-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="width:14px;height:14px"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>
          </span>
          <span class="conv-item-title">{{ conv.title }}</span>
        </div>
      </div>
    </div>

    <!-- 右侧聊天区 -->
    <div class="chat-main">
      <!-- 消息列表 -->
      <div class="messages-area" ref="messagesAreaRef">
        <div v-if="store.messages.length === 0" class="empty-state">
          <div class="empty-icon">
            <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:64px;height:64px">
              <path d="M13 2L4.5 13.5H11L10 22L20 10H13.5L13 2Z" fill="url(#emptyGrad)" stroke="url(#emptyGrad)" stroke-width="0.5" stroke-linejoin="round"/>
              <defs>
                <linearGradient id="emptyGrad" x1="4.5" y1="2" x2="20" y2="22" gradientUnits="userSpaceOnUse">
                  <stop offset="0%" stop-color="#22c55e"/>
                  <stop offset="100%" stop-color="#16a34a"/>
                </linearGradient>
              </defs>
            </svg>
          </div>
          <h2>OmniAgent</h2>
          <p>你的智能助手，已内置文件、搜索、Shell 工具</p>
          <div class="quick-prompts">
            <button class="quick-btn" @click="quickAsk('帮我查一下今天的天气')">
              查天气
            </button>
            <button class="quick-btn" @click="quickAsk('帮我搜索一下 AI Agent 框架的最新动态')">
              搜索 AI 动态
            </button>
            <button class="quick-btn" @click="quickAsk('列举当前目录下所有文件')">
              列举文件
            </button>
          </div>
        </div>

        <div v-for="msg in store.messages" :key="msg.id" class="message-wrapper">
          <!-- 用户消息 -->
          <div v-if="msg.role === 'user'" class="message message-user">
            <div class="message-avatar message-avatar-user">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" style="width:18px;height:18px"><path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
            </div>
            <div class="message-bubble">
              <div class="message-content">{{ msg.content }}</div>
            </div>
          </div>

          <!-- AI 消息 -->
          <div v-else-if="msg.role === 'assistant'" class="message message-assistant">
            <div class="message-avatar message-avatar-ai">
              <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:18px;height:18px">
                <path d="M13 2L4.5 13.5H11L10 22L20 10H13.5L13 2Z" fill="#22c55e" stroke="#22c55e" stroke-width="0.5" stroke-linejoin="round"/>
              </svg>
            </div>
            <div class="message-content-wrapper">
              <!-- 工具调用卡片 -->
              <div
                v-for="(tc, i) in msg.tool_calls"
                :key="tc.id || i"
                class="tool-call-card"
                :class="{ 'tool-running': tc.status === 'running', 'tool-error': tc.status === 'error' }"
                @click="toggleToolDetail(tc.id)"
              >
                <div class="tool-header">
                  <span class="tool-icon">{{ getToolIcon(tc) }}</span>
                  <span class="tool-name">{{ tc.name }}</span>
                  <span class="tool-status" v-if="tc.status === 'running'">运行中...</span>
                  <span class="tool-duration" v-if="tc.duration_ms">{{ tc.duration_ms.toFixed(0) }}ms</span>
                </div>
                <!-- 工具参数预览 -->
                <div class="tool-args-preview" v-if="tc.arguments && Object.keys(tc.arguments).length > 0">
                  <span class="args-count">{{ Object.keys(tc.arguments).length }} 个参数</span>
                </div>
                <!-- 工具结果预览 -->
                <div class="tool-result-preview" v-if="tc.result && !expandedTools.has(tc.id)">
                  <span>{{ truncateResult(tc.result) }}</span>
                </div>
                <!-- 工具详情展开 -->
                <div class="tool-detail" v-if="expandedTools.has(tc.id) && tc.arguments">
                  <div class="detail-section">
                    <div class="detail-label">参数</div>
                    <pre class="detail-code">{{ formatArgs(tc.arguments) }}</pre>
                  </div>
                  <div class="detail-section" v-if="tc.result">
                    <div class="detail-label">结果</div>
                    <pre class="detail-code">{{ tc.result }}</pre>
                  </div>
                  <div class="detail-section" v-if="tc.error">
                    <div class="detail-label error">错误</div>
                    <pre class="detail-code error">{{ tc.error }}</pre>
                  </div>
                </div>
              </div>

              <!-- AI 回复 -->
              <div class="message-bubble">
                <div v-if="msg.streaming" class="streaming-indicator">
                  <span class="dot"></span><span class="dot"></span><span class="dot"></span>
                </div>
                <div class="message-content" v-html="renderMarkdown(msg.content)"></div>
              </div>

              <!-- 底部信息 -->
              <div class="message-meta" v-if="!msg.streaming">
                <span v-if="msg.model" class="meta-item">&#9679; {{ msg.model }}</span>
                <span v-if="msg.latency_ms" class="meta-item">&#9679; {{ msg.latency_ms.toFixed(0) }}ms</span>
                <button class="meta-btn" @click="copyMessage(msg)">复制</button>
              </div>
            </div>
          </div>
        </div>

        <!-- 流式输出中 -->
        <div v-if="store.isStreaming && store.streamingContent" class="message-wrapper">
          <div class="message message-assistant">
            <div class="message-avatar message-avatar-ai">
              <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" style="width:18px;height:18px">
                <path d="M13 2L4.5 13.5H11L10 22L20 10H13.5L13 2Z" fill="#22c55e" stroke="#22c55e" stroke-width="0.5" stroke-linejoin="round"/>
              </svg>
            </div>
            <div class="message-content-wrapper">
              <div class="message-bubble">
                <div class="streaming-indicator">
                  <span class="dot"></span><span class="dot"></span><span class="dot"></span>
                </div>
                <div class="message-content" v-html="renderMarkdown(store.streamingContent)"></div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 输入区 -->
      <div class="input-area">
        <!-- Slash 命令面板 -->
        <div class="slash-panel" v-if="showSlashPanel && filteredCommands.length > 0">
          <div
            v-for="(cmd, i) in filteredCommands"
            :key="cmd.key"
            class="slash-item"
            :class="{ 'slash-item-active': selectedCommandIndex === i }"
            @click="executeCommand(cmd)"
            @mouseenter="selectedCommandIndex = i"
          >
            <span class="slash-icon">{{ cmd.icon }}</span>
            <div class="slash-info">
              <span class="slash-title">{{ cmd.title }}</span>
              <span class="slash-desc">{{ cmd.description }}</span>
            </div>
          </div>
        </div>

        <div class="input-container">
          <div class="input-wrapper">
            <n-input
              v-model:value="inputText"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 6 }"
              :placeholder="store.isStreaming ? 'AI 正在生成，请稍候...' : '输入消息，/ 调出命令'"
              :disabled="store.isStreaming"
              @keydown="handleKeydown"
              @input="handleInputChange"
            />
            <div class="input-actions">
              <n-button
                v-if="store.isStreaming"
                quaternary
                @click="handleStop"
                class="stop-btn"
              >
                停止
              </n-button>
              <n-button
                type="primary"
                :loading="store.isStreaming"
                @click="handleSend"
                :disabled="!inputText.trim() || store.isStreaming"
              >
                {{ store.isStreaming ? '生成中' : '发送' }}
              </n-button>
            </div>
          </div>
        </div>

        <div class="input-hint">
          <span>工具调用</span>
          <span class="hint-sep">·</span>
          <span>记忆持久化</span>
          <span class="hint-sep">·</span>
          <span>Skill 触发</span>
          <span class="hint-divider"></span>
          <span class="hint-shortcut">/ 调出命令面板</span>
        </div>
      </div>
    </div>

    <!-- 错误提示 -->
    <div class="error-toast" v-if="store.lastError">
      <span>{{ store.lastError }}</span>
      <button @click="store.lastError = null">关闭</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, computed, watch } from 'vue'
import { useChatStore, type Message } from '../stores/chat'
import { type ToolCall } from '../stores/chat'
import { parseSlashCommand, getSlashCommands, filterSlashCommands, isStopCommand } from '../stores/slash-commands'

// === 按钮涟漪效果 ===
function createRipple(event: MouseEvent) {
  const target = event.currentTarget as HTMLElement
  const circle = document.createElement('span')
  const rect = target.getBoundingClientRect()
  const size = Math.max(rect.width, rect.height)
  circle.style.width = circle.style.height = size + 'px'
  circle.style.left = (event.clientX - rect.left - size / 2) + 'px'
  circle.style.top = (event.clientY - rect.top - size / 2) + 'px'
  circle.className = 'ripple'
  const existing = target.querySelector('.ripple')
  if (existing) existing.remove()
  target.appendChild(circle)
}

// 注册全局涟漪
function initRipple() {
  document.querySelectorAll('button, .n-button').forEach(el => {
    el.addEventListener('click', createRipple as EventListener)
  })
}
import { formatToolOutput } from '../api/tool-stream'

const store = useChatStore()
const inputText = ref('')
const messagesAreaRef = ref<HTMLElement>()
const expandedTools = ref<Set<string>>(new Set())
const showSlashPanel = ref(false)
const selectedCommandIndex = ref(0)

const filteredCommands = computed(() => {
  if (inputText.value.startsWith('/')) {
    return filterSlashCommands(inputText.value.slice(1))
  }
  return []
})

watch(filteredCommands, (cmds) => {
  showSlashPanel.value = cmds.length > 0
  selectedCommandIndex.value = 0
})

onMounted(() => {
  store.init()
  initRipple()
})

function handleInputChange() {
  showSlashPanel.value = filteredCommands.value.length > 0
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey) {
    e.preventDefault()
    handleSend()
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    navigateCommand(-1)
  } else if (e.key === 'ArrowDown') {
    e.preventDefault()
    navigateCommand(1)
  }
}

function navigateCommand(direction: number) {
  if (!showSlashPanel.value) return
  const len = filteredCommands.value.length
  if (len === 0) return
  selectedCommandIndex.value = (selectedCommandIndex.value + direction + len) % len
}

async function handleSend() {
  const text = inputText.value.trim()
  if (!text) return

  // 处理停止命令
  if (isStopCommand(text)) {
    await store.abortChat()
    inputText.value = ''
    return
  }

  // 检查 slash 命令
  const parsed = parseSlashCommand(text)
  if (parsed) {
    await executeCommand(parsed.command)
    inputText.value = ''
    return
  }

  // 如果没有会话，先创建一个
  if (!store.conversationId) {
    await store.createConversation()
  }

  inputText.value = ''
  await store.sendMessage(text)
  await nextTick()
  scrollToBottom()
}

async function handleStop() {
  await store.abortChat()
}

async function handleNewChat() {
  await store.createConversation()
}

function quickAsk(text: string) {
  inputText.value = text
  handleSend()
}

async function executeCommand(cmd: any) {
  showSlashPanel.value = false

  switch (cmd.key) {
    case 'new':
    case 'reset':
      await store.createConversation()
      break
    case 'clear':
      await store.clearSession()
      break
    case 'stop':
      await store.abortChat()
      break
    case 'export':
      exportConversation()
      break
    case 'tools':
      inputText.value = '显示所有可用工具'
      await store.sendMessage(inputText.value)
      inputText.value = ''
      break
    default:
      inputText.value = cmd.title
  }
}

function exportConversation() {
  const md = store.messages.map((msg) => {
    const role = msg.role === 'user' ? 'User' : 'Assistant'
    const tools = msg.tool_calls?.length
      ? `\n\n**Tools:**\n${msg.tool_calls.map((t) => `- ${t.name}`).join('\n')}`
      : ''
    return `## ${role}\n\n${msg.content}${tools}`
  }).join('\n\n---\n\n')

  const blob = new Blob([md], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `conversation-${Date.now()}.md`
  a.click()
  URL.revokeObjectURL(url)
}

function copyMessage(msg: Message) {
  navigator.clipboard.writeText(msg.content)
}

function toggleToolDetail(id: string) {
  if (expandedTools.value.has(id)) {
    expandedTools.value.delete(id)
  } else {
    expandedTools.value.add(id)
  }
}

function getToolIcon(tc: ToolCall): string {
  if (tc.status === 'error') return '×'
  if (tc.status === 'running') return '◐'
  if (tc.status === 'done') return '✓'
  return '⊙'
}

function truncateResult(result: string, maxLen = 100): string {
  // 先转义HTML防止XSS
  const escaped = escapeHtml(result)
  if (escaped.length <= maxLen) return escaped
  return escaped.slice(0, maxLen) + '...'
}

function formatArgs(args: Record<string, unknown>): string {
  try {
    return JSON.stringify(args, null, 2)
  } catch {
    return String(args)
  }
}

function scrollToBottom() {
  messagesAreaRef.value?.scrollTo({
    top: messagesAreaRef.value.scrollHeight,
    behavior: 'smooth'
  })
}

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function renderMarkdown(text: string): string {
  if (!text) return ''
  let html = escapeHtml(text)
  html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
    return `<pre><code class="lang-${lang}">${code.trim()}</code></pre>`
  })
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>')
  html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>')
  html = html.replace(/\n/g, '<br>')
  return html
}
</script>

<style scoped>
/* 间距系统 */
:root {
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --bg-elevated: #0a0a0c;
  --bg-card: rgba(255,255,255,0.04);
  --accent: #22c55e;
  --accent-glow: rgba(34, 197, 94, 0.1);
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
  --ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1);
}

.chat-layout {
  display: flex;
  height: 100vh;
}

/* 左侧会话列表 — 玻璃态 + 霓虹边缘 */
.conv-list {
  width: 240px;
  background: rgba(10, 10, 18, 0.7);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-right: 1px solid rgba(34, 197, 94, 0.08);
  display: flex;
  flex-direction: column;
  position: relative;
  overflow: hidden;
  box-shadow: 4px 0 30px rgba(0,0,0,0.3), inset -1px 0 0 rgba(34, 197, 94, 0.05);
}

/* 玻璃态背景光 — 动态绿色 */
.conv-list-bg {
  position: absolute;
  top: -80px;
  left: 50%;
  transform: translateX(-50%);
  width: 240px;
  height: 240px;
  background: radial-gradient(circle, rgba(34, 197, 94, 0.12) 0%, rgba(34, 197, 94, 0.04) 40%, transparent 70%);
  border-radius: 50%;
  pointer-events: none;
  filter: blur(24px);
  animation: convGlow 6s ease-in-out infinite;
}

@keyframes convGlow {
  0%, 100% { opacity: 0.5; transform: translateX(-50%) scale(1); }
  50%       { opacity: 0.9; transform: translateX(-50%) scale(1.1); }
}

.conv-header {
  padding: var(--space-4);
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(255, 255, 255, 0.04);
  position: relative;
  z-index: 1;
}

.conv-title {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  color: #5a5a6a;
  letter-spacing: 0.1em;
}

.conv-items {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-2);
  position: relative;
  z-index: 1;
}

.conv-item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: 10px;
  cursor: pointer;
  font-size: 13px;
  color: #6a6a7a;
  transition: all 0.2s var(--ease-out);
  margin-bottom: 2px;
  position: relative;
}

.conv-item:hover {
  background: rgba(255, 255, 255, 0.04);
  color: #b0b0c0;
}

.conv-item-active {
  background: var(--accent-glow);
  color: var(--accent);
}

.conv-item-icon {
  font-size: 14px;
  opacity: 0.7;
}

.conv-item-title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conv-header {
  padding: var(--space-4);
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
}

.conv-title {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  color: #6a6a7a;
  letter-spacing: 0.08em;
}

.conv-items {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-2);
}

.conv-item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
  color: #7a7a8c;
  transition: all 0.2s var(--ease-out);
  margin-bottom: 2px;
}

.conv-item:hover {
  background: rgba(34, 197, 94, 0.06);
  color: #c0c0d0;
  border-left: 2px solid rgba(34, 197, 94, 0.4);
  padding-left: calc(var(--space-3) - 2px);
  box-shadow: 0 0 16px rgba(34, 197, 94, 0.08);
}

.conv-item-active {
  background: rgba(34, 197, 94, 0.1);
  color: var(--accent);
  border-left: 2px solid rgba(34, 197, 94, 0.8);
  padding-left: calc(var(--space-3) - 2px);
  box-shadow:
    0 0 20px rgba(34, 197, 94, 0.12),
    inset 0 0 10px rgba(34, 197, 94, 0.05);
  text-shadow: 0 0 8px rgba(34, 197, 94, 0.4);
}

/* 聊天主区 */
.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.messages-area {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-6);
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
  scroll-behavior: smooth;
}

/* Entrance 动画 */
.message-wrapper {
  animation: slideIn 0.3s var(--ease-out);
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 空状态 — 霓虹冲击 */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
  text-align: center;
  padding: var(--space-8);
}

.empty-icon {
  font-size: 64px;
  margin-bottom: var(--space-4);
  filter:
    drop-shadow(0 0 12px rgba(34, 197, 94, 0.8))
    drop-shadow(0 0 30px rgba(34, 197, 94, 0.5))
    drop-shadow(0 0 60px rgba(34, 197, 94, 0.2));
  animation: floatNeon 3s ease-in-out infinite;
  position: relative;
}

/* 空状态光圈 */
.empty-icon::before {
  content: '';
  position: absolute;
  inset: -30px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(34, 197, 94, 0.15) 0%, transparent 70%);
  animation: emptyRing 3s ease-in-out infinite;
  z-index: -1;
}

@keyframes floatNeon {
  0%, 100% {
    transform: translateY(0);
    filter:
      drop-shadow(0 0 12px rgba(34, 197, 94, 0.8))
      drop-shadow(0 0 30px rgba(34, 197, 94, 0.5))
      drop-shadow(0 0 60px rgba(34, 197, 94, 0.2));
  }
  50% {
    transform: translateY(-12px);
    filter:
      drop-shadow(0 0 20px rgba(34, 197, 94, 1))
      drop-shadow(0 0 45px rgba(34, 197, 94, 0.7))
      drop-shadow(0 0 80px rgba(34, 197, 94, 0.35));
  }
}

@keyframes emptyRing {
  0%, 100% { opacity: 0.4; transform: scale(1); }
  50%       { opacity: 0.8; transform: scale(1.2); }
}

.empty-state h2 {
  font-family: 'Geist', sans-serif;
  font-size: 32px;
  font-weight: 700;
  color: #fff;
  margin-bottom: var(--space-2);
  letter-spacing: -0.02em;
}

.empty-state p {
  color: #6a6a7a;
  font-size: 15px;
  margin-bottom: var(--space-8);
}

.quick-prompts {
  display: flex;
  gap: var(--space-3);
  flex-wrap: wrap;
  justify-content: center;
}

.quick-btn {
  padding: var(--space-3) var(--space-5);
  border-radius: 24px;
  border: 1px solid rgba(34, 197, 94, 0.25);
  background: rgba(34, 197, 94, 0.07);
  color: #ededef;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.25s var(--ease-out);
  font-family: 'Inter', inherit;
  font-weight: 500;
  position: relative;
  overflow: hidden;
  box-shadow: 0 0 12px rgba(34, 197, 94, 0.08), inset 0 1px 0 rgba(255,255,255,0.05);
}

/* 扫光动画 */
.quick-btn::before {
  content: '';
  position: absolute;
  top: -50%;
  left: -75%;
  width: 50%;
  height: 200%;
  background: linear-gradient(
    120deg,
    transparent 30%,
    rgba(34, 197, 94, 0.4) 50%,
    transparent 70%
  );
  transform: skewX(-20deg);
  animation: sweep 4s ease-in-out infinite;
  pointer-events: none;
}

@keyframes sweep {
  0%   { left: -75%; opacity: 0; }
  10%  { opacity: 1; }
  50%  { left: 120%; opacity: 0.5; }
  100% { left: 120%; opacity: 0; }
}

.quick-btn:hover::before {
  animation-duration: 1.5s;
}

.quick-btn:hover {
  background: rgba(34, 197, 94, 0.15);
  border-color: rgba(34, 197, 94, 0.6);
  transform: translateY(-3px);
  box-shadow:
    0 6px 24px rgba(34, 197, 94, 0.25),
    0 0 40px rgba(34, 197, 94, 0.12),
    inset 0 1px 0 rgba(255,255,255,0.08);
  text-shadow: 0 0 10px rgba(34, 197, 94, 0.5);
}

/* 消息 */
.message {
  display: flex;
  gap: var(--space-3);
  align-items: flex-start;
}

.message-user {
  flex-direction: row-reverse;
}

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.08);
  transition: transform 0.2s var(--ease-spring), box-shadow 0.2s;
  color: #8a8f98;
}

.message:hover .message-avatar {
  transform: scale(1.05);
}

.message-avatar-user {
  background: rgba(255, 255, 255, 0.06);
  color: #ededef;
}

.message-avatar-ai {
  background: rgba(34, 197, 94, 0.1);
  border-color: rgba(34, 197, 94, 0.2);
  box-shadow: 0 0 12px rgba(34, 197, 94, 0.1);
}

.message:hover .message-avatar-ai {
  box-shadow: 0 0 18px rgba(34, 197, 94, 0.2);
}

.message-bubble {
  max-width: 72%;
  padding: var(--space-4);
  border-radius: 16px;
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
  position: relative;
}

.message-user .message-bubble {
  background: linear-gradient(135deg, #22c55e, #16a34a);
  color: #fff;
  border-bottom-right-radius: 6px;
  box-shadow:
    0 4px 20px rgba(34, 197, 94, 0.25),
    0 0 40px rgba(34, 197, 94, 0.1),
    inset 0 1px 0 rgba(255,255,255,0.2);
  text-shadow: 0 1px 2px rgba(0,0,0,0.2);
}

.message-assistant .message-bubble {
  background: rgba(255, 255, 255, 0.05);
  color: #ededef;
  border-bottom-left-radius: 6px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  box-shadow:
    0 4px 16px rgba(0, 0, 0, 0.3),
    0 0 30px rgba(34, 197, 94, 0.04),
    inset 0 1px 0 rgba(255,255,255,0.04);
  position: relative;
}

/* AI气泡左侧光刃 */
.message-assistant .message-bubble::before {
  content: '';
  position: absolute;
  left: -1px;
  top: 10px;
  bottom: 10px;
  width: 2px;
  background: linear-gradient(180deg, transparent, rgba(34, 197, 94, 0.3), transparent);
  border-radius: 1px;
}

/* 消息发送时的脉冲动画 */
.message-wrapper.new-message .message-bubble {
  animation: bubblePop 0.35s var(--ease-spring);
}

@keyframes bubblePop {
  0% { opacity: 0; transform: scale(0.95) translateY(6px); }
  60% { transform: scale(1.02) translateY(-1px); }
  100% { opacity: 1; transform: scale(1) translateY(0); }
}

.message-content-wrapper {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

/* 工具调用卡片 - 流光边框 */
.tool-call-card {
  background: var(--bg-card);
  border: 1px solid rgba(79, 138, 255, 0.15);
  border-radius: 12px;
  overflow: hidden;
  margin-bottom: var(--space-1);
  cursor: pointer;
  transition: all 0.25s var(--ease-out);
  position: relative;
}

/* 流光边框动画 */
.tool-call-card::before {
  content: '';
  position: absolute;
  inset: -1px;
  border-radius: 12px;
  padding: 1px;
  background: linear-gradient(
    135deg,
    transparent 30%,
    rgba(79, 138, 255, 0.4) 50%,
    transparent 70%
  );
  -webkit-mask: linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  background-size: 200% 200%;
  animation: borderFlow 3s linear infinite;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.3s;
}

.tool-call-card:hover::before {
  opacity: 1;
}

@keyframes borderFlow {
  0% { background-position: 200% 200%; }
  100% { background-position: 0% 0%; }
}

.tool-call-card:hover {
  border-color: rgba(79, 138, 255, 0.35);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.25), 0 0 20px rgba(79, 138, 255, 0.08);
  transform: translateX(2px);
}

.tool-running {
  border-color: rgba(251, 191, 36, 0.3);
  animation: pulseSoft 2s ease-in-out infinite;
}

.tool-running::before {
  background: linear-gradient(
    135deg,
    transparent 30%,
    rgba(251, 191, 36, 0.4) 50%,
    transparent 70%
  );
  animation: borderFlowGold 2s linear infinite;
  opacity: 1;
}

@keyframes borderFlowGold {
  0% { background-position: 200% 200%; }
  100% { background-position: 0% 0%; }
}

@keyframes pulseSoft {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.8; }
}

.tool-error {
  border-color: rgba(239, 68, 68, 0.3);
}

.tool-error::before {
  background: linear-gradient(
    135deg,
    transparent 30%,
    rgba(239, 68, 68, 0.4) 50%,
    transparent 70%
  );
  animation: borderFlowRed 2s linear infinite;
  opacity: 1;
}

@keyframes borderFlowRed {
  0% { background-position: 200% 200%; }
  100% { background-position: 0% 0%; }
}

.tool-header {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-3);
  background: rgba(79, 138, 255, 0.06);
  font-size: 13px;
  font-weight: 500;
  font-family: 'JetBrains Mono', monospace;
}

.tool-icon {
  font-size: 14px;
}

.tool-name {
  flex: 1;
  color: var(--accent);
}

.tool-status {
  color: #fbb83c;
  font-size: 11px;
}

.tool-duration {
  color: #5a5a6a;
  font-size: 11px;
}

.tool-args-preview {
  padding: var(--space-2) var(--space-3);
  font-size: 11px;
  color: #5a5a6a;
  border-bottom: 1px solid rgba(255, 255, 255, 0.04);
}

.args-count {
  background: rgba(79, 138, 255, 0.1);
  padding: 2px var(--space-2);
  border-radius: 4px;
}

.tool-result-preview {
  padding: var(--space-2) var(--space-3);
  font-size: 12px;
  color: #8a8a9a;
  border-top: 1px solid rgba(255, 255, 255, 0.04);
}

.tool-detail {
  padding: var(--space-3);
  border-top: 1px solid rgba(255, 255, 255, 0.06);
}

.detail-section {
  margin-bottom: var(--space-3);
}

.detail-section:last-child {
  margin-bottom: 0;
}

.detail-label {
  font-size: 11px;
  color: #5a5a6a;
  margin-bottom: var(--space-1);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.detail-label.error {
  color: #f87171;
}

.detail-code {
  background: rgba(0, 0, 0, 0.25);
  padding: var(--space-3);
  border-radius: 8px;
  font-size: 12px;
  font-family: 'JetBrains Mono', monospace;
  color: #c0c0d0;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 300px;
  overflow-y: auto;
}

.detail-code.error {
  color: #f87171;
}

/* 流式动画 - 改进版带光晕 */
.streaming-indicator {
  display: flex;
  gap: 4px;
  margin-bottom: var(--space-2);
  align-items: center;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  animation: dotPulse 1.4s ease-in-out infinite;
  box-shadow: 0 0 8px rgba(34, 197, 94, 0.9), 0 0 16px rgba(34, 197, 94, 0.4);
}

.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; }

@keyframes dotPulse {
  0%, 60%, 100% { transform: scale(1); opacity: 0.4; box-shadow: 0 0 4px rgba(34, 197, 94, 0.3); }
  30% { transform: scale(1.5); opacity: 1; box-shadow: 0 0 14px rgba(34, 197, 94, 1), 0 0 30px rgba(34, 197, 94, 0.5); }
}

/* 打字机光标 */
.typing-cursor {
  display: inline-block;
  width: 2px;
  height: 1em;
  background: var(--accent);
  margin-left: 2px;
  vertical-align: text-bottom;
  animation: blink 0.8s step-end infinite;
  box-shadow: 0 0 6px rgba(79, 138, 255, 0.6);
  border-radius: 1px;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}

/* 流式文字渐入 */
.streaming-char {
  animation: charFade 0.05s ease-out forwards;
  opacity: 0;
}

@keyframes charFade {
  to { opacity: 1; }
}

/* 元信息 */
.message-meta {
  display: flex;
  gap: var(--space-3);
  padding-left: 48px;
  align-items: center;
}

.meta-item {
  font-size: 11px;
  color: #5a5a6a;
}

.meta-btn {
  background: none;
  border: none;
  color: var(--accent);
  font-size: 11px;
  cursor: pointer;
  padding: 2px var(--space-2);
  border-radius: 4px;
  opacity: 0.7;
  transition: opacity 0.2s;
}

.meta-btn:hover {
  opacity: 1;
  background: rgba(79, 138, 255, 0.1);
}

/* 输入区 — 霓虹呼吸边框 */
.input-area {
  padding: var(--space-4) var(--space-6);
  background: rgba(22, 22, 31, 0.9);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-top: 1px solid rgba(34, 197, 94, 0.12);
  position: relative;
  box-shadow:
    0 -1px 0 rgba(34, 197, 94, 0.08),
    0 -20px 60px rgba(34, 197, 94, 0.04);
  animation: inputAreaBreath 4s ease-in-out infinite;
}

/* 输入区顶部霓虹渐变线 */
.input-area::before {
  content: '';
  position: absolute;
  top: 0;
  left: 5%;
  right: 5%;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(34, 197, 94, 0.5), rgba(34, 197, 94, 0.8), rgba(34, 197, 94, 0.5), transparent);
  box-shadow: 0 0 12px rgba(34, 197, 94, 0.4), 0 0 30px rgba(34, 197, 94, 0.2);
  animation: neonLine 3s ease-in-out infinite;
}

@keyframes neonLine {
  0%, 100% { opacity: 0.6; box-shadow: 0 0 12px rgba(34, 197, 94, 0.4), 0 0 30px rgba(34, 197, 94, 0.2); }
  50%       { opacity: 1;   box-shadow: 0 0 18px rgba(34, 197, 94, 0.7), 0 0 50px rgba(34, 197, 94, 0.35); }
}

@keyframes inputAreaBreath {
  0%, 100% { box-shadow: 0 -1px 0 rgba(34, 197, 94, 0.08), 0 -20px 60px rgba(34, 197, 94, 0.04); }
  50%       { box-shadow: 0 -1px 0 rgba(34, 197, 94, 0.18), 0 -20px 80px rgba(34, 197, 94, 0.08); }
}

.input-wrapper {
  display: flex;
  gap: var(--space-3);
  align-items: flex-end;
}

.input-wrapper :deep(.n-input) {
  flex: 1;
}

.input-actions {
  display: flex;
  gap: var(--space-2);
}

.stop-btn {
  color: #f87171;
}

/* Slash 命令面板 */
.slash-panel {
  background: var(--bg-card);
  border: 1px solid rgba(79, 138, 255, 0.15);
  border-radius: 12px;
  margin-bottom: var(--space-3);
  max-height: 300px;
  overflow-y: auto;
}

.slash-item {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3);
  cursor: pointer;
  transition: background 0.15s;
}

.slash-item:hover,
.slash-item-active {
  background: rgba(79, 138, 255, 0.08);
}

.slash-icon {
  font-size: 18px;
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(79, 138, 255, 0.12);
  border-radius: 8px;
}

.slash-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.slash-title {
  font-size: 13px;
  color: #c0c0d0;
  font-weight: 500;
}

.slash-desc {
  font-size: 11px;
  color: #5a5a6a;
}

.input-hint {
  display: flex;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-1);
  font-size: 11px;
  color: #4a4f58;
  align-items: center;
}

.hint-sep {
  color: #2a2f38;
}

.hint-divider {
  flex: 1;
}

.hint-shortcut {
  color: var(--accent);
  opacity: 0.7;
}

/* 错误提示 */
.error-toast {
  position: fixed;
  bottom: 100px;
  left: 50%;
  transform: translateX(-50%);
  background: rgba(239, 68, 68, 0.95);
  color: white;
  padding: var(--space-3) var(--space-5);
  border-radius: 10px;
  display: flex;
  align-items: center;
  gap: var(--space-4);
  z-index: 1000;
  animation: slideUp 0.3s var(--ease-out);
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateX(-50%) translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateX(-50%) translateY(0);
  }
}

.error-toast button {
  background: rgba(255, 255, 255, 0.2);
  border: none;
  color: white;
  padding: var(--space-1) var(--space-3);
  border-radius: 4px;
  cursor: pointer;
}

/* Markdown 样式 */
.message-content :deep(code) {
  background: rgba(255, 255, 255, 0.08);
  padding: 2px 6px;
  border-radius: 4px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
}

.message-content :deep(pre) {
  background: rgba(0, 0, 0, 0.25);
  padding: var(--space-3);
  border-radius: 8px;
  overflow-x: auto;
  margin-top: var(--space-2);
}

.message-content :deep(pre code) {
  background: none;
  padding: 0;
}
</style>
