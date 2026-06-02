<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'

const store = useChatStore()
const router = useRouter()
const newTitle = ref('')

onMounted(() => store.loadConversations())

async function handleCreate() {
  const title = newTitle.value.trim() || undefined
  const conv = await store.createConversation(title)
  newTitle.value = ''
  await store.switchConversation(conv.id)
  router.push('/')
}

function handleSwitch(convId: number) {
  store.switchConversation(convId)
  router.push('/')
}

async function handleDelete(convId: number) {
  await store.deleteConversation(convId)
}

function formatDate(d: string | null): string {
  if (!d) return ''
  return new Date(d).toLocaleString('zh-CN')
}
</script>

<template>
  <div class="conversations-view">
    <n-h2>会话列表</n-h2>

    <div class="create-bar">
      <n-input v-model:value="newTitle" placeholder="新会话标题（可选）" @keydown.enter="handleCreate" />
      <n-button type="primary" @click="handleCreate">新建</n-button>
    </div>

    <n-list hoverable clickable>
      <n-list-item v-for="conv in store.conversations" :key="conv.id" @click="handleSwitch(conv.id)">
        <template #prefix>
          <span class="conv-icon">💬</span>
        </template>
        <n-thing :title="conv.title || `会话 #${conv.id}`">
          <template #description>
            {{ formatDate(conv.updated_at || conv.created_at) }}
          </template>
        </n-thing>
        <template #suffix>
          <n-button text type="error" size="small" @click.stop="handleDelete(conv.id)">删除</n-button>
        </template>
      </n-list-item>
    </n-list>

    <n-empty v-if="store.conversations.length === 0" description="暂无会话" />
  </div>
</template>

<style scoped>
.conversations-view {
  padding: 24px;
  max-width: 800px;
  margin: 0 auto;
}
.create-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}
.conv-icon {
  font-size: 20px;
}
</style>
