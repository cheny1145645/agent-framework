<template>
  <div class="chat-view">
    <!-- 顶部会话信息 -->
    <div class="chat-header">
      <n-button text @click="showConversations = true" v-if="!store.conversationId">
        <span style="font-size:16px">📋</span> 历史会话
      </n-button>
      <n-tag v-else type="info" closable @close="store.reset(); $router.push('/chat')">
        会话 #{{ store.conversationId }}
      </n-tag>
      <n-button text type="error" @click="store.reset()" style="margin-left:auto">
        清空对话
      </n-button>
    </div>

    <!-- 消息列表 -->
    <div class="message-list" ref="msgListRef">
      <div v-if="store.messages.length === 0 && !store.isStreaming" class="empty-state">
        <div class="empty-icon">💬</div>
        <h3>OmniAgent 对话</h3>
        <p>在下方输入消息开始与 AI Agent 对话</p>
      </div>

      <div v-for="msg in store.messages" :key="msg.id" class="msg-wrapper">
        <div :class="['msg-bubble', msg.role]">
          <div class="msg-role">{{ msg.role === 'user' ? '你' : 'Agent' }}</div>
          <div class="msg-content" v-text="msg.content"></div>
          <div v-if="msg.tool_calls && msg.tool_calls.length" class="msg-tools">
            <div v-for="tc in msg.tool_calls" :key="tc.name" class="tool-badge"
              :class="{ success: tc.success, fail: !tc.success }">
              {{ tc.name }} ({{ tc.duration_ms }}ms)
            </div>
          </div>
          <div class="msg-time">{{ formatTime(msg.created_at) }}</div>
        </div>
      </div>

      <!-- 流式输出中 -->
      <div v-if="store.isStreaming" class="msg-wrapper">
        <div class="msg-bubble assistant streaming">
          <div class="msg-role">Agent</div>
          <div class="msg-content">
            {{ store.streamingContent }}
            <span class="cursor-blink">|</span>
          </div>
          <div v-if="store.streamingToolCalls.length" class="msg-tools">
            <div v-for="tc in store.streamingToolCalls" :key="tc.toolCallId" class="tool-badge"
              :class="{ loading: tc.loading, success: !tc.loading && tc.success, fail: !tc.loading && !tc.success }">
              {{ tc.loading ? '⏳' : tc.success ? '✅' : '❌' }}
              {{ tc.name }}
              <span v-if="!tc.loading">({{ tc.duration_ms }}ms)</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 输入区域 -->
    <div class="chat-input-area">
      <n-input
        v-model:value="inputText"
        type="textarea"
        placeholder="输入消息，Enter 发送，Shift+Enter 换行"
        :autosize="{ minRows: 1, maxRows: 5 }"
        :disabled="store.isStreaming"
        @keydown.enter.exact.prevent="send"
        :input-props="{ style: 'resize:none' }"
      />
      <div class="input-actions">
        <n-button
          type="primary"
          @click="send"
          :disabled="!inputText.trim() || store.isStreaming"
          :loading="store.isStreaming"
        >
          发送
        </n-button>
        <n-button
          v-if="store.isStreaming"
          type="warning"
          @click="store.stopStreaming()"
        >
          停止
        </n-button>
      </div>
    </div>

    <!-- 会话列表抽屉 -->
    <n-drawer v-model:show="showConversations" :width="320">
      <n-drawer-content title="历史会话" closable>
        <ConversationList @select="selectConv" />
      </n-drawer-content>
    </n-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'
import ConversationList from './ConversationsView.vue'

const store = useChatStore()
const route = useRoute()
const router = useRouter()
const inputText = ref('')
const msgListRef = ref<HTMLDivElement>()
const showConversations = ref(false)

onMounted(() => {
  const convId = route.params.id as string
  if (convId) {
    store.loadMessages(convId)
  }
})

watch(() => route.params.id, (id) => {
  if (id) store.loadMessages(id as string)
  else store.reset()
})

function send() {
  const text = inputText.value.trim()
  if (!text) return
  const convId = route.params.id as string | undefined
  store.sendMessage(text, convId || null)
  inputText.value = ''
}

function selectConv(conv: { id: number }) {
  showConversations.value = false
  router.push(`/chat/${conv.id}`)
}

function formatTime(ts: string) {
  if (!ts) return ''
  const d = new Date(ts)
  return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

watch(
  () => [store.messages.length, store.streamingContent],
  () => nextTick(() => {
    msgListRef.value?.scrollTo({ top: msgListRef.value.scrollHeight, behavior: 'smooth' })
  }),
  { deep: false }
)
</script>

<style scoped>
.chat-view {
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--n-color-body);
}

.chat-header {
  height: 48px;
  display: flex;
  align-items: center;
  padding: 0 16px;
  border-bottom: 1px solid var(--n-border-color);
  gap: 8px;
  flex-shrink: 0;
  background: var(--n-color);
}

.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 16px 24px;
}

.empty-state {
  text-align: center;
  padding-top: 120px;
  color: var(--n-text-color-disabled);
}
.empty-icon {
  font-size: 48px;
  margin-bottom: 16px;
}
.empty-state h3 {
  margin: 8px 0;
  font-size: 20px;
  color: var(--n-text-color);
}
.empty-state p {
  font-size: 14px;
}

.msg-wrapper {
  margin-bottom: 12px;
}

.msg-bubble {
  max-width: 80%;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 14px;
  line-height: 1.6;
  position: relative;
}

.msg-bubble.user {
  margin-left: auto;
  background: var(--n-color-primary);
  color: #fff;
  border-bottom-right-radius: 4px;
}

.msg-bubble.assistant {
  margin-right: auto;
  background: var(--n-color-modal);
  border: 1px solid var(--n-border-color);
  border-bottom-left-radius: 4px;
}

.msg-role {
  font-size: 11px;
  font-weight: 600;
  margin-bottom: 4px;
  opacity: 0.7;
}

.msg-content {
  white-space: pre-wrap;
  word-break: break-word;
}

.msg-tools {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.tool-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(0,0,0,0.06);
}
.tool-badge.loading {
  background: rgba(108,92,231,0.15);
  color: #6C5CE7;
}
.tool-badge.success {
  background: rgba(0,200,83,0.12);
  color: #00c853;
}
.tool-badge.fail {
  background: rgba(255,82,82,0.12);
  color: #ff5252;
}

.msg-time {
  font-size: 11px;
  margin-top: 4px;
  opacity: 0.5;
}

.cursor-blink {
  animation: blink 0.8s infinite;
  color: #6C5CE7;
  font-weight: bold;
}
@keyframes blink {
  50% { opacity: 0; }
}

.chat-input-area {
  padding: 12px 16px;
  border-top: 1px solid var(--n-border-color);
  background: var(--n-color);
  flex-shrink: 0;
}

.input-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}
</style>