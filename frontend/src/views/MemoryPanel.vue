<script setup lang="ts">
import { ref, onMounted } from 'vue'
import * as api from '@/api'
import type { LongMemoryItem } from '@/types'

const memories = ref<LongMemoryItem[]>([])
const searchQuery = ref('')
const searchResults = ref<LongMemoryItem[]>([])

onMounted(async () => {
  memories.value = await api.listLongMemories()
})

async function handleSearch() {
  if (!searchQuery.value.trim()) return
  searchResults.value = await api.searchLongMemory({ query: searchQuery.value, top_k: 10 })
}

async function handleDelete(memId: string) {
  await api.deleteLongMemory(memId)
  memories.value = memories.value.filter(m => m.id !== memId)
  searchResults.value = searchResults.value.filter(m => m.id !== memId)
}
</script>

<template>
  <div class="memory-panel">
    <n-h2>记忆面板</n-h2>

    <div class="search-bar">
      <n-input v-model:value="searchQuery" placeholder="语义搜索记忆..." @keydown.enter="handleSearch" />
      <n-button type="primary" @click="handleSearch">搜索</n-button>
    </div>

    <n-h3 v-if="searchResults.length">搜索结果</n-h3>
    <n-list>
      <n-list-item v-for="m in (searchResults.length ? searchResults : memories)" :key="m.id">
        <n-thing :title="m.category">
          {{ m.content?.slice(0, 200) }}
          <template #description>
            <n-space>
              <n-tag v-for="t in m.tags" :key="t" size="small">{{ t }}</n-tag>
              <span>重要性: {{ (m.importance * 100).toFixed(0) }}%</span>
            </n-space>
          </template>
          <template #action>
            <n-button text type="error" size="small" @click="handleDelete(m.id)">删除</n-button>
          </template>
        </n-thing>
      </n-list-item>
    </n-list>
  </div>
</template>

<style scoped>
.memory-panel {
  padding: 24px;
  max-width: 800px;
  margin: 0 auto;
}
.search-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}
</style>
