<template>
  <div class="page">
    <div class="page-header">
      <h1>记忆面板</h1>
      <n-button @click="loadAll">↻ 刷新</n-button>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-value">{{ stats.conversations }}</div>
        <div class="stat-label">对话数</div>
        <div class="stat-sub">中期记忆</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.messages }}</div>
        <div class="stat-label">消息数</div>
        <div class="stat-sub">中期记忆</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.tool_calls }}</div>
        <div class="stat-label">工具调用</div>
        <div class="stat-sub">中期记忆</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ longStats.total || 0 }}</div>
        <div class="stat-label">长期记忆</div>
        <div class="stat-sub">{{ longStats.vector_enabled ? '向量库' : 'BM25' }}</div>
      </div>
    </div>

    <!-- 标签页 -->
    <n-tabs v-model:value="activeTab" type="line" animated>
      <n-tab-pane name="overview" tab="三层架构">
        <div class="memory-layers">
          <div class="layer">
            <div class="layer-icon layer-icon-short">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" style="width:22px;height:22px"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>
            </div>
            <div class="layer-info">
              <h3>短期记忆</h3>
              <p>会话上下文（in-context），当前对话内的消息，自动压缩超长会话</p>
              <div class="layer-tags">
                <n-tag size="small" type="info">in-context</n-tag>
                <n-tag size="small" type="info">会话级</n-tag>
                <n-tag size="small" type="info">自动压缩</n-tag>
              </div>
            </div>
          </div>
          <div class="layer">
            <div class="layer-icon layer-icon-mid">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" style="width:22px;height:22px"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
            </div>
            <div class="layer-info">
              <h3>中期记忆</h3>
              <p>SQLite 持久化，跨会话保存对话历史、工具调用记录、用户偏好</p>
              <div class="layer-tags">
                <n-tag size="small" type="success">SQLite</n-tag>
                <n-tag size="small" type="success">跨会话</n-tag>
                <n-tag size="small" type="success">精确 CRUD</n-tag>
              </div>
            </div>
          </div>
          <div class="layer">
            <div class="layer-icon layer-icon-long">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" style="width:22px;height:22px"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            </div>
            <div class="layer-info">
              <h3>长期记忆</h3>
              <p>Skill 文件 + 向量库，经验积累和语义检索，越用越聪明</p>
              <div class="layer-tags">
                <n-tag size="small" :type="longStats.vector_enabled ? 'warning' : 'default'">
                  {{ longStats.vector_enabled ? '向量库' : 'BM25' }}
                </n-tag>
                <n-tag size="small" type="warning">语义检索</n-tag>
                <n-tag size="small" type="warning">经验积累</n-tag>
              </div>
            </div>
          </div>
        </div>
      </n-tab-pane>

      <n-tab-pane name="long" tab="长期记忆">
        <!-- 搜索栏 -->
        <div class="long-search-bar">
          <n-input v-model:value="searchQuery" placeholder="用自然语言搜索记忆..." @keyup.enter="doSearch" />
          <n-button type="primary" @click="doSearch" :loading="searching">搜索</n-button>
          <n-button @click="showAdd = true">+ 添加</n-button>
        </div>

        <!-- 分类筛选 -->
        <div class="category-filter" v-if="longStats.by_category">
          <n-tag
            v-for="(count, cat) in longStats.by_category"
            :key="cat"
            :type="selectedCategory === cat ? 'primary' : 'default'"
            @click="filterByCategory(cat)"
            style="cursor:pointer"
          >
            {{ cat }} ({{ count }})
          </n-tag>
          <n-tag v-if="selectedCategory" @click="clearCategory" style="cursor:pointer">
            清除筛选
          </n-tag>
        </div>

        <!-- 搜索结果 -->
        <div v-if="searchResults.length > 0" class="search-results">
          <div class="section-title">搜索结果 ({{ searchResults.length }})</div>
          <div v-for="mem in searchResults" :key="mem.id" class="long-card">
            <div class="long-card-header">
              <n-tag size="small" type="info">{{ mem.category }}</n-tag>
              <span class="long-date">{{ formatDate(mem.created_at) }}</span>
              <n-button size="tiny" text @click="deleteMemory(mem.id)" style="color:#f87171">删除</n-button>
            </div>
            <div class="long-content">{{ mem.content }}</div>
            <div class="long-tags" v-if="mem.tags.length">
              <n-tag v-for="t in mem.tags" :key="t" size="tiny">{{ t }}</n-tag>
            </div>
          </div>
        </div>

        <!-- 记忆列表 -->
        <div v-else class="long-list">
          <div class="section-title">所有记忆 ({{ longMemories.length }})</div>
          <div v-if="loadingMemories" class="loading-state">
            <n-spin size="large" />
          </div>
          <div v-else-if="longMemories.length === 0" class="empty-state">
            暂无长期记忆，开始对话后自动积累
          </div>
          <div v-else v-for="mem in longMemories" :key="mem.id" class="long-card">
            <div class="long-card-header">
              <n-tag size="small" type="info">{{ mem.category }}</n-tag>
              <span class="long-date">{{ formatDate(mem.created_at) }}</span>
              <n-button size="tiny" text @click="deleteMemory(mem.id)" style="color:#f87171">删除</n-button>
            </div>
            <div class="long-content">{{ mem.content }}</div>
            <div class="long-tags" v-if="mem.tags.length">
              <n-tag v-for="t in mem.tags" :key="t" size="tiny">{{ t }}</n-tag>
            </div>
          </div>
        </div>
      </n-tab-pane>

      <n-tab-pane name="conversations" tab="对话历史">
        <div class="conv-list">
          <div v-if="loadingConvs" class="loading-state">
            <n-spin size="large" />
          </div>
          <div v-else-if="conversations.length === 0" class="empty-state">
            暂无对话记录
          </div>
          <div
            v-else
            v-for="conv in conversations"
            :key="conv.id"
            class="conv-item"
            @click="loadConvMessages(conv.id)"
          >
            <div class="conv-title">{{ conv.title || '新对话' }}</div>
            <div class="conv-meta">
              {{ formatDate(conv.updated_at) }}
            </div>
          </div>
        </div>

        <!-- 对话消息 -->
        <div v-if="selectedConvId" class="conv-messages">
          <div class="messages-header">
            <span>消息历史</span>
            <n-button size="tiny" @click="selectedConvId = null">关闭</n-button>
          </div>
          <div v-for="msg in convMessages" :key="msg.id" class="msg-item">
            <div class="msg-role">{{ msg.role === 'user' ? '用户' : 'AI' }}</div>
            <div class="msg-content">{{ msg.content }}</div>
            <div class="msg-meta" v-if="msg.tool_calls && msg.tool_calls.length">
              工具调用: {{ msg.tool_calls.map((t: any) => t.name).join(', ') }}
            </div>
          </div>
        </div>
      </n-tab-pane>
    </n-tabs>

    <!-- 添加记忆弹窗 -->
    <n-modal v-model:show="showAdd" preset="card" title="添加长期记忆" style="max-width:600px">
      <n-form :model="addForm" label-placement="top">
        <n-form-item label="内容">
          <n-input v-model:value="addForm.content" type="textarea" :rows="4" placeholder="记忆内容..." />
        </n-form-item>
        <n-form-item label="分类">
          <n-select v-model:value="addForm.category" :options="categoryOptions" />
        </n-form-item>
        <n-form-item label="重要性 (0-1)">
          <n-slider v-model:value="addForm.importance" :min="0" :max="1" :step="0.1" />
          {{ addForm.importance }}
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showAdd = false">取消</n-button>
        <n-button type="primary" @click="addMemory">保存</n-button>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { memoryApi } from '../api'
import { NTag, NInput, NButton, NSpin, NModal, NForm, NFormItem, NTabs, NTabPane, NSlider, NSelect } from 'naive-ui'

const activeTab = ref('overview')
const loading = ref(false)
const loadingMemories = ref(false)
const loadingConvs = ref(false)
const searching = ref(false)

// 中期记忆
const stats = reactive({ conversations: 0, messages: 0, tool_calls: 0, skills: 0 })

// 长期记忆
const longStats = reactive<{ total: number; by_category: Record<string, number>; vector_enabled: boolean }>({
  total: 0,
  by_category: {},
  vector_enabled: false,
})
const longMemories = ref<any[]>([])
const searchResults = ref<any[]>([])
const searchQuery = ref('')
const selectedCategory = ref<string | null>(null)
const showAdd = ref(false)
const addForm = reactive({
  content: '',
  category: 'general',
  importance: 0.5,
})

const categoryOptions = [
  { label: '通用', value: 'general' },
  { label: '偏好', value: 'preference' },
  { label: '项目', value: 'project' },
  { label: '技能', value: 'skill' },
  { label: '上下文', value: 'context' },
]

// 对话历史
const conversations = ref<any[]>([])
const selectedConvId = ref<number | null>(null)
const convMessages = ref<any[]>([])

async function loadAll() {
  await Promise.all([loadStats(), loadLongStats()])
}

async function loadStats() {
  try {
    const res = await memoryApi.stats()
    Object.assign(stats, res.data)
  } catch (e) {
    // ignore
  }
}

async function loadLongStats() {
  try {
    const res = await memoryApi.longStats()
    Object.assign(longStats, res.data)
    await loadLongMemories()
  } catch (e) {
    longStats.total = 0
    longStats.by_category = {}
    longStats.vector_enabled = false
  }
}

async function loadLongMemories() {
  loadingMemories.value = true
  try {
    const res = await memoryApi.longList({ category: selectedCategory.value || undefined })
    longMemories.value = res.data
  } catch (e) {
    longMemories.value = []
  } finally {
    loadingMemories.value = false
  }
}

async function doSearch() {
  if (!searchQuery.value.trim()) {
    searchResults.value = []
    return
  }
  searching.value = true
  try {
    const res = await memoryApi.longSearch(searchQuery.value, 10)
    searchResults.value = res.data
  } catch (e) {
    searchResults.value = []
  } finally {
    searching.value = false
  }
}

async function addMemory() {
  if (!addForm.content.trim()) return
  try {
    await memoryApi.longAdd({
      content: addForm.content,
      category: addForm.category,
      importance: addForm.importance,
    })
    showAdd.value = false
    addForm.content = ''
    await loadLongStats()
  } catch (e) {
    // ignore
  }
}

async function deleteMemory(id: string) {
  try {
    await memoryApi.longDelete(id)
    await loadLongStats()
  } catch (e) {
    // ignore
  }
}

function filterByCategory(cat: string) {
  selectedCategory.value = selectedCategory.value === cat ? null : cat
  loadLongMemories()
}

function clearCategory() {
  selectedCategory.value = null
  loadLongMemories()
}

async function loadConversations() {
  loadingConvs.value = true
  try {
    const res = await memoryApi.messages(0)
    conversations.value = []
  } catch (e) {
    conversations.value = []
  } finally {
    loadingConvs.value = false
  }
}

async function loadConvMessages(convId: number) {
  selectedConvId.value = convId
  try {
    const res = await memoryApi.messages(convId, 50)
    convMessages.value = res.data
  } catch (e) {
    convMessages.value = []
  }
}

function formatDate(iso: string | null) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}

onMounted(() => {
  loadAll()
})
</script>

<style scoped>
.page {
  padding: 32px;
  max-width: 1000px;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 32px;
}

.page-header h1 {
  font-size: 24px;
  font-weight: 700;
  color: #fff;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 32px;
}

.stat-card {
  background: #0d0d12;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  padding: 20px;
  text-align: center;
}

.stat-value {
  font-size: 36px;
  font-weight: 700;
  color: #22c55e;
  margin-bottom: 6px;
  font-family: 'Inter', sans-serif;
  letter-spacing: -0.03em;
}

.stat-label {
  font-size: 13px;
  color: #8a8aa3;
  margin-bottom: 2px;
}

.stat-sub {
  font-size: 11px;
  color: #5a5a78;
}

.memory-layers {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 16px;
}

.layer {
  display: flex;
  align-items: flex-start;
  gap: 20px;
  background: #0d0d12;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  padding: 20px 24px;
  transition: border-color 0.15s;
}

.layer:hover {
  border-color: rgba(34, 197, 94, 0.2);
}

.layer-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
}

.layer-icon-short {
  background: rgba(59, 130, 246, 0.1);
  color: #3b82f6;
}

.layer-icon-mid {
  background: rgba(34, 197, 94, 0.1);
  color: #22c55e;
}

.layer-icon-long {
  background: rgba(245, 158, 11, 0.1);
  color: #f59e0b;
}

.layer-info h3 {
  font-size: 15px;
  font-weight: 600;
  color: #fff;
  margin-bottom: 6px;
}

.layer-info p {
  font-size: 13px;
  color: #8a8aa3;
  line-height: 1.6;
  margin-bottom: 10px;
}

.layer-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.long-search-bar {
  display: flex;
  gap: 12px;
  margin: 20px 0;
}

.long-search-bar .n-input {
  flex: 1;
}

.category-filter {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.section-title {
  font-size: 13px;
  font-weight: 600;
  color: #8a8aa3;
  margin: 20px 0 12px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.long-card {
  background: #0a0a0f;
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 10px;
  padding: 16px 20px;
  margin-bottom: 12px;
}

.long-card-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.long-date {
  font-size: 11px;
  color: #5a5a78;
  margin-left: auto;
}

.long-content {
  font-size: 13px;
  color: #c0c0d0;
  line-height: 1.7;
}

.long-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.loading-state,
.empty-state {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 120px;
  color: #5a5a78;
  font-size: 14px;
}

.conv-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 16px;
}

.conv-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #0a0a0f;
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 10px;
  padding: 14px 18px;
  cursor: pointer;
  transition: all 0.15s;
}

.conv-item:hover {
  border-color: rgba(34, 197, 94, 0.25);
  background: rgba(34, 197, 94, 0.04);
}

.conv-title {
  font-size: 14px;
  color: #e0e0e0;
  font-weight: 500;
}

.conv-meta {
  font-size: 11px;
  color: #5a5a78;
}

.conv-messages {
  margin-top: 20px;
}

.messages-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  font-size: 14px;
  font-weight: 600;
  color: #8a8aa3;
}

.msg-item {
  background: #0a0a0f;
  border-radius: 10px;
  padding: 14px 18px;
  margin-bottom: 10px;
}

.msg-role {
  font-size: 11px;
  font-weight: 700;
  color: #22c55e;
  margin-bottom: 6px;
  text-transform: uppercase;
}

.msg-content {
  font-size: 13px;
  color: #c0c0d0;
  line-height: 1.6;
}

.msg-meta {
  font-size: 11px;
  color: #5a5a78;
  margin-top: 8px;
}
</style>
