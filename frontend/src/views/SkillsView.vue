<template>
  <div class="page">
    <div class="page-header">
      <h1>Skill 市场</h1>
      <div class="header-actions">
        <n-button @click="loadSkills">↻ 刷新</n-button>
        <n-button @click="loadDirectory" :loading="loadingDir" type="info">从目录加载</n-button>
        <n-button type="primary" @click="showCreate = true">+ 创建 Skill</n-button>
      </div>
    </div>

    <!-- 统计 -->
    <div class="skills-summary">
      <span>共 {{ skills.length }} 个 Skill</span>
      <span v-if="autoCount > 0" style="color:#4f8aff">，其中 {{ autoCount }} 个自动提炼</span>
    </div>

    <div v-if="loading" class="loading-state">
      <n-spin size="large" />
    </div>

    <div v-else-if="skills.length === 0" class="empty-state">
      <div class="empty-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="width:56px;height:56px;color:#4a4f58">
          <path d="M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10l8.59 8.59a2 2 0 010 2.82z"/>
          <line x1="7" y1="7" x2="7.01" y2="7"/>
        </svg>
      </div>
      <p>暂无 Skill，开始对话后自动提炼</p>
      <n-button type="primary" @click="showCreate = true">立即创建一个</n-button>
    </div>

    <div v-else class="skills-grid">
      <div
        v-for="skill in skills"
        :key="skill.id"
        class="skill-card"
        @click="openDetail(skill)"
      >
        <div class="skill-card-header">
          <span class="skill-title">{{ skill.title || skill.name }}</span>
          <div class="skill-badges">
            <span class="skill-version">v{{ skill.version }}</span>
            <span v-if="skill.author === 'OmniAgent-Auto'" class="skill-auto">✨</span>
          </div>
        </div>

        <div class="skill-triggers" v-if="skill.triggers && skill.triggers.length">
          <n-tag v-for="t in skill.triggers.slice(0, 4)" :key="t" size="small" type="info">{{ t }}</n-tag>
          <span v-if="skill.triggers.length > 4" class="trigger-more">+{{ skill.triggers.length - 4 }}</span>
        </div>

        <div class="skill-stats">
          <span>运行 {{ skill.run_count }} 次</span>
          <span>·</span>
          <span :style="{ color: efficiencyColor(skill.efficiency) }">
            成功率 {{ ((skill.efficiency || 0) * 100).toFixed(0) }}%
          </span>
        </div>

        <div class="skill-preview" v-if="skill.content">
          {{ skill.content.slice(0, 150) }}...
        </div>

        <div class="skill-actions" @click.stop>
          <n-button size="tiny" @click="openEdit(skill)">编辑</n-button>
          <n-button size="tiny" @click="confirmDelete(skill)" style="color:#f87171">删除</n-button>
        </div>
      </div>
    </div>

    <!-- 创建/编辑弹窗 -->
    <n-modal
      v-model:show="showModal"
      preset="card"
      :title="editingSkill ? '编辑 Skill' : '创建 Skill'"
      style="max-width: 640px"
    >
      <n-form :model="form" label-placement="top">
        <n-form-item label="名称 (唯一标识)">
          <n-input v-model:value="form.name" placeholder="如: web_search" :disabled="!!editingSkill" />
        </n-form-item>
        <n-form-item label="标题">
          <n-input v-model:value="form.title" placeholder="如: 网络搜索增强" />
        </n-form-item>
        <n-form-item label="触发词（逗号分隔）">
          <n-input v-model:value="form.triggers" placeholder="如: 搜索, 查一下, weather" />
        </n-form-item>
        <n-form-item label="内容">
          <n-input v-model:value="form.content" type="textarea" :rows="10" placeholder="Skill 的详细说明和使用方法..." />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showModal = false">取消</n-button>
        <n-button type="primary" @click="saveSkill" :loading="saving">
          {{ editingSkill ? '保存修改' : '创建' }}
        </n-button>
      </template>
    </n-modal>

    <!-- 详情弹窗 -->
    <n-modal v-model:show="showDetail" preset="card" title="Skill 详情" style="max-width: 700px">
      <div v-if="detailSkill" class="detail-content">
        <div class="detail-header">
          <div class="detail-title">{{ detailSkill.title || detailSkill.name }}</div>
          <n-tag type="info">v{{ detailSkill.version }}</n-tag>
          <n-tag v-if="detailSkill.author === 'OmniAgent-Auto'" type="warning">✨ 自动提炼</n-tag>
        </div>

        <div class="detail-triggers" v-if="detailSkill.triggers">
          <div class="detail-label">触发词</div>
          <div class="detail-tags">
            <n-tag v-for="t in detailSkill.triggers" :key="t" size="small">{{ t }}</n-tag>
          </div>
        </div>

        <div class="detail-stats">
          <div class="detail-stat">
            <span class="stat-num">{{ detailSkill.run_count }}</span>
            <span class="stat-name">运行次数</span>
          </div>
          <div class="detail-stat">
            <span class="stat-num">{{ detailSkill.success_count || 0 }}</span>
            <span class="stat-name">成功次数</span>
          </div>
          <div class="detail-stat">
            <span class="stat-num" :style="{ color: efficiencyColor(detailSkill.efficiency) }">
              {{ ((detailSkill.efficiency || 0) * 100).toFixed(0) }}%
            </span>
            <span class="stat-name">成功率</span>
          </div>
          <div class="detail-stat">
            <span class="stat-num">{{ detailSkill.created_at?.slice(0, 10) || '-' }}</span>
            <span class="stat-name">创建日期</span>
          </div>
        </div>

        <div class="detail-body" v-if="detailSkill.content">
          <div class="detail-label">内容</div>
          <pre class="detail-pre">{{ detailSkill.content }}</pre>
        </div>
      </div>
      <template #footer>
        <n-button @click="showDetail = false">关闭</n-button>
        <n-button type="primary" @click="openEdit(detailSkill); showDetail = false">编辑</n-button>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { skillsApi } from '../api'
import { NButton, NSpin, NTag, NModal, NForm, NFormItem, NInput, useMessage } from 'naive-ui'

// === 按钮涟漪 ===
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

const message = useMessage()
const skills = ref<any[]>([])
const loading = ref(false)
const saving = ref(false)
const loadingDir = ref(false)
const showCreate = ref(false)
const showModal = ref(false)
const showDetail = ref(false)
const editingSkill = ref<any>(null)
const detailSkill = ref<any>(null)

const form = reactive({
  name: '',
  title: '',
  triggers: '',
  content: '',
})

const autoCount = computed(() =>
  skills.value.filter(s => s.author === 'OmniAgent-Auto').length
)

function efficiencyColor(eff: number) {
  if (!eff) return '#5a5a78'
  if (eff >= 0.8) return '#4ade80'
  if (eff >= 0.5) return '#fbbf24'
  return '#f87171'
}

async function loadSkills() {
  loading.value = true
  try {
    const res = await skillsApi.list()
    skills.value = res.data
  } catch (e) {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
}

async function loadDirectory() {
  loadingDir.value = true
  try {
    const res = await skillsApi.loadDirectory()
    message.success(`从目录加载了 ${res.data.loaded || 0} 个 Skill`)
    await loadSkills()
  } catch (e) {
    message.error('加载目录失败')
  } finally {
    loadingDir.value = false
  }
}

function openCreate() {
  editingSkill.value = null
  Object.assign(form, { name: '', title: '', triggers: '', content: '' })
  showModal.value = true
}

function openEdit(skill: any) {
  editingSkill.value = skill
  Object.assign(form, {
    name: skill.name,
    title: skill.title || '',
    triggers: (skill.triggers || []).join(', '),
    content: skill.content || '',
  })
  showModal.value = true
}

function openDetail(skill: any) {
  detailSkill.value = skill
  showDetail.value = true
}

async function saveSkill() {
  if (!form.name.trim()) {
    message.warning('名称不能为空')
    return
  }
  saving.value = true
  try {
    await skillsApi.create({
      name: form.name,
      title: form.title,
      triggers: form.triggers.split(',').map(s => s.trim()).filter(Boolean),
      content: form.content,
    })
    message.success(editingSkill.value ? '修改已保存' : 'Skill 创建成功')
    showModal.value = false
    await loadSkills()
  } catch (e: any) {
    message.error('保存失败: ' + (e.message || JSON.stringify(e)))
  } finally {
    saving.value = false
  }
}

async function confirmDelete(skill: any) {
  if (!confirm(`确定删除 Skill「${skill.title || skill.name}」？`)) return
  try {
    await skillsApi.delete(skill.id)
    message.success('已删除')
    await loadSkills()
  } catch (e: any) {
    message.error('删除失败: ' + (e.message || JSON.stringify(e)))
  }
}

// 监听 showCreate
import { watch } from 'vue'
watch(showCreate, (v) => {
  if (v) openCreate()
})

onMounted(() => {
  loadSkills()
  // 涟漪
  document.querySelectorAll('button, .n-button').forEach(el => {
    el.addEventListener('click', createRipple)
  })
})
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
  --bg-base: #050506;
  --bg-elevated: #0a0a0c;
  --bg-card: rgba(255,255,255,0.04);
  --accent: #22c55e;
  --accent-glow: rgba(34, 197, 94, 0.1);
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
  --ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1);
}

.page {
  padding: var(--space-8);
  max-width: 1200px;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-5);
}

.page-header h1 {
  font-family: 'Inter', sans-serif;
  font-size: 26px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.03em;
}

.header-actions {
  display: flex;
  gap: var(--space-3);
}

.skills-summary {
  font-size: 13px;
  color: #6a6a7a;
  margin-bottom: var(--space-6);
}

.skills-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: var(--space-4);
}

/* Card entrance 动画 */
.skill-card {
  background: rgba(28, 28, 40, 0.6);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 16px;
  padding: var(--space-5);
  cursor: pointer;
  transition: all 0.3s var(--ease-out);
  animation: cardIn 0.5s var(--ease-out) backwards;
  position: relative;
  overflow: hidden;
}

/* 玻璃态顶部屋顶光 */
.skill-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.1), transparent);
  opacity: 0;
  transition: opacity 0.3s;
}

.skill-card:hover::before {
  opacity: 1;
}

.skill-card:nth-child(1) { animation-delay: 0.05s; }
.skill-card:nth-child(2) { animation-delay: 0.1s; }
.skill-card:nth-child(3) { animation-delay: 0.15s; }
.skill-card:nth-child(4) { animation-delay: 0.2s; }
.skill-card:nth-child(5) { animation-delay: 0.25s; }
.skill-card:nth-child(6) { animation-delay: 0.3s; }

@keyframes cardIn {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.skill-card:hover {
  border-color: rgba(34, 197, 94, 0.3);
  transform: translateY(-6px);
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.35), 0 0 40px rgba(34, 197, 94, 0.05);
  background: rgba(28, 28, 40, 0.85);
}

.skill-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-3);
}

.skill-title {
  font-size: 16px;
  font-weight: 600;
  color: #fff;
  flex: 1;
  letter-spacing: -0.01em;
}

.skill-badges {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.skill-version {
  font-size: 11px;
  color: #6a6a7a;
  background: rgba(255, 255, 255, 0.04);
  padding: 3px 10px;
  border-radius: 12px;
  font-family: 'JetBrains Mono', monospace;
}

.skill-auto {
  font-size: 14px;
}

.skill-triggers {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}

.trigger-more {
  font-size: 11px;
  color: #4a4a5a;
  align-self: center;
}

.skill-stats {
  display: flex;
  gap: var(--space-3);
  font-size: 12px;
  color: #6a6a7a;
  margin-bottom: var(--space-3);
}

.skill-preview {
  font-size: 12px;
  color: #5a5a6a;
  line-height: 1.6;
  margin-bottom: var(--space-3);
}

.skill-actions {
  display: flex;
  gap: var(--space-2);
  padding-top: var(--space-3);
  border-top: 1px solid rgba(255, 255, 255, 0.04);
}

.loading-state,
.empty-state {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: 300px;
  gap: var(--space-4);
  color: #6a6a7a;
}

.empty-icon {
  font-size: 56px;
  opacity: 0.4;
  filter: drop-shadow(0 0 12px rgba(79, 138, 255, 0.2));
}

/* 详情弹窗 */
.detail-content {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}

.detail-header {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.detail-title {
  font-family: 'Inter', sans-serif;
  font-size: 20px;
  font-weight: 700;
  color: #fff;
  flex: 1;
  letter-spacing: -0.03em;
}

.detail-label {
  font-size: 11px;
  font-weight: 600;
  color: #5a5a6a;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-bottom: var(--space-3);
}

.detail-tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.detail-stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--space-3);
}

.detail-stat {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 12px;
  padding: var(--space-4);
  text-align: center;
  transition: all 0.25s var(--ease-out);
}

.detail-stat:hover {
  background: rgba(255, 255, 255, 0.06);
  border-color: rgba(34, 197, 94, 0.2);
  box-shadow: 0 0 20px rgba(34, 197, 94, 0.06);
}

.stat-num {
  display: block;
  font-family: 'Inter', sans-serif;
  font-size: 24px;
  font-weight: 700;
  color: var(--accent);
  margin-bottom: var(--space-1);
  text-shadow: 0 0 16px rgba(34, 197, 94, 0.35);
}

.stat-name {
  font-size: 11px;
  color: #5a5a6a;
}

.detail-pre {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 12px;
  padding: var(--space-4);
  font-size: 12px;
  color: #a0a0b0;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 400px;
  overflow-y: auto;
}
</style>
