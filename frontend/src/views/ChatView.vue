<script setup lang="ts">
import { ref, nextTick, watch, onMounted } from 'vue'
import { useChatStore } from '@/stores/chat'
import type { ToolCall } from '@/types'

const store = useChatStore()
const inputText = ref('')
const chatContainer = ref<HTMLElement | null>(null)

onMounted(async () => {
  await store.loadConversations()
  if (store.conversations.length > 0) {
    await store.switchConversation(store.conversations[0].id)
  }
})

function scrollToBottom() {
  nextTick(() => {
    if (chatContainer.value) {
      chatContainer.value.scrollTop = chatContainer.value.scrollHeight
    }
  })
}

watch(() => store.streamingContent, scrollToBottom)
watch(() => store.messages.length, scrollToBottom)

async function handleSend() {
  const text = inputText.value.trim()
  if (!text) return
  inputText.value = ''
  await store.sendMessage(text)
  scrollToBottom()
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

function toolResultText(tc: ToolCall): string {
  if (!tc.output) return ''
  return tc.output.length > 300 ? tc.output.slice(0, 300) + '...' : tc.output
}
</script>

<template>
  <div class="chat-view">
    <!-- 消息列表 -->
    <div ref="chatContainer" class="messages">
      <div v-if="!store.activeConvId && store.messages.length === 0" class="welcome">
        <h1>⚡ OmniAgent</h1>
        <p>输入消息开始对话，AI 会自动调用工具完成任务。</p>
      </div>

      <div
        v-for="msg in store.messages"
        :key="msg.id"
        :class="['message', msg.role]"
      >
        <div class="avatar">
          {{ msg.role === 'user' ? '👤' : '⚡' }}
        </div>
        <div class="bubble">
          <!-- 工具调用卡片 -->
          <div v-if="msg.tool_calls && msg.tool_calls.length > 0" class="tool-calls">
            <n-collapse>
              <n-collapse-item
                v-for="(tc, i) in msg.tool_calls"
                :key="i"
                :name="`tool-${msg.id}-${i}`"
              >
                <template #header>
                  <n-tag :type="tc.success ? 'success' : 'error'" size="small">
                    {{ tc.name }}
                  </n-tag>
                  <span class="tool-args">{{ JSON.stringify(tc.arguments) }}</span>
                </template>
                <pre class="tool-output">{{ toolResultText(tc) }}</pre>
              </n-collapse-item>
            </n-collapse>
          </div>

          <!-- 消息内容 -->
          <div class="content">
            <template v-if="msg.role === 'user'">
              {{ msg.content }}
            </template>
            <template v-else>
              <div v-if="msg.content" v-text="msg.content"></div>
              <n-spin v-else-if="store.isStreaming && msg === store.messages[store.messages.length - 1]" size="small" />
            </template>
          </div>
        </div>
      </div>
    </div>

    <!-- 输入区 -->
    <div class="input-area">
      <n-input
        v-model:value="inputText"
        type="textarea"
        :autosize="{ minRows: 1, maxRows: 4 }"
        placeholder="输入消息，Enter 发送，Shift+Enter 换行"
        :disabled="store.isStreaming"
        @keydown="handleKeydown"
      />
      <n-button
        type="primary"
        :disabled="!inputText.trim()"
        :loading="store.isStreaming"
        @click="handleSend"
      >
        {{ store.isStreaming ? '生成中...' : '发送' }}
      </n-button>
      <n-button
        v-if="store.isStreaming"
        type="error"
        secondary
        @click="store.abortChat()"
      >
        中止
      </n-button>
    </div>
  </div>
</template>

<style scoped>
.chat-view {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
}
.welcome {
  text-align: center;
  padding: 80px 20px;
  color: var(--n-text-color-2);
}
.welcome h1 {
  font-size: 32px;
  margin-bottom: 12px;
}
.message {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
}
.message.user {
  flex-direction: row-reverse;
}
.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--n-color-embedded);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}
.bubble {
  max-width: 75%;
}
.message.user .bubble {
  background: var(--n-color-target);
  border-radius: 12px 0 12px 12px;
  padding: 10px 14px;
}
.message.assistant .bubble {
  background: var(--n-color-embedded);
  border-radius: 0 12px 12px 12px;
  padding: 10px 14px;
}
.tool-calls {
  margin-bottom: 8px;
}
.tool-args {
  margin-left: 8px;
  font-size: 12px;
  color: var(--n-text-color-3);
}
.tool-output {
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 200px;
  overflow-y: auto;
}
.content {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.6;
}
.input-area {
  padding: 12px 24px;
  border-top: 1px solid var(--n-border-color);
  display: flex;
  gap: 8px;
  align-items: flex-end;
}
.input-area :deep(.n-input) {
  flex: 1;
}
</style>
