<template>
  <div class="conversations-view">
    <div class="page-header">
      <h2>📋 会话列表</h2>
      <n-button type="primary" @click="newConv">新建会话</n-button>
    </div>

    <n-spin :show="loading">
      <div v-if="conversations.length === 0" class="empty">
        <p>暂无会话记录</p>
      </div>

      <n-list hoverable clickable>
        <n-list-item v-for="conv in conversations" :key="conv.id">
          <template #prefix>
            <span style="font-size:20px">💬</span>
          </template>
          <n-thing :title="conv.title || `会话 #${conv.id}`">
            <template #description>
              <span>{{ formatDate(conv.updated_at) }}</span>
            </template>
          </n-thing>
          <template #suffix>
            <n-button text type="primary" @click.stop="openChat(conv.id)">进入</n-button>
            <n-popconfirm @positive-click="delConv(conv.id)">
              <template #trigger>
                <n-button text type="error">删除</n-button>
              </template>
              确认删除此会话？
            </n-popconfirm>
          </template>
        </n-list-item>
      </n-list>
    </n-spin>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useConversationStore } from '@/stores/conversation'
import { useChatStore } from '@/stores/chat'
import type { Conversation } from '@/types'

const store = useConversationStore()
const chatStore = useChatStore()
const router = useRouter()
const loading = ref(false)

const conversations = ref<Conversation[]>([])

const emit = defineEmits<{
  select: [conv: { id: number }]
}>()

async function load() {
  loading.value = true
  await store.fetchConversations()
  conversations.value = store.conversations
  loading.value = false
}

onMounted(load)

async function newConv() {
  chatStore.reset()
  router.push('/chat')
}

function openChat(id: number) {
  emit('select', { id })
  router.push(`/chat/${id}`)
}

async function delConv(id: number) {
  await store.removeConversation(id)
  conversations.value = store.conversations
}

function formatDate(ts: string | null) {
  if (!ts) return ''
  return new Date(ts).toLocaleString('zh-CN')
}
</script>

<style scoped>
.conversations-view {
  max-width: 800px;
  margin: 0 auto;
  padding: 24px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h2 {
  font-size: 20px;
  font-weight: 700;
}

.empty {
  text-align: center;
  padding: 60px 0;
  color: var(--n-text-color-disabled);
}
</style>