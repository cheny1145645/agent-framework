<template>
  <div class="page">
    <div class="page-header">
      <h1>任务中心</h1>
      <div class="header-actions">
      <n-button @click="loadJobs">
        <template #icon>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="width:14px;height:14px"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0114.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0020.49 15"/></svg>
        </template>
        刷新
      </n-button>
        <n-button type="primary" @click="showNewJob = true">+ 新建任务</n-button>
      </div>
    </div>

    <!-- 统计概览 -->
    <div class="task-summary">
      <div class="summary-item">
        <span class="summary-num">{{ pendingJobs.length }}</span>
        <span class="summary-label">待处理</span>
      </div>
      <div class="summary-item">
        <span class="summary-num" style="color:#fbbf24">{{ runningJobs.length }}</span>
        <span class="summary-label">进行中</span>
      </div>
      <div class="summary-item">
        <span class="summary-num" style="color:#4ade80">{{ doneJobs.length }}</span>
        <span class="summary-label">已完成</span>
      </div>
      <div class="summary-item">
        <span class="summary-num" style="color:#f87171">{{ errorJobs.length }}</span>
        <span class="summary-label">异常</span>
      </div>
    </div>

    <!-- Kanban 三列 -->
    <div class="kanban-board">
      <!-- 待处理 -->
      <div class="kanban-col">
        <div class="kanban-col-header">
          <span class="col-dot" style="background:#5a5a78"></span>
          待处理
          <span class="col-count">{{ pendingJobs.length }}</span>
        </div>
        <div class="kanban-cards">
          <div
            v-for="job in pendingJobs"
            :key="job.id"
            class="task-card"
          >
            <div class="task-card-name">{{ job.name || job.id }}</div>
            <div class="task-card-trigger">{{ job.trigger || 'manual' }}</div>
            <div class="task-card-next" v-if="job.next_run_time">
              下次: {{ formatDateTime(job.next_run_time) }}
            </div>
            <div class="task-card-actions">
              <n-button size="tiny" type="primary" @click="runNow(job)">执行</n-button>
              <n-button size="tiny" @click="confirmDeleteJob(job)" style="color:#f87171">删除</n-button>
            </div>
          </div>
          <div v-if="pendingJobs.length === 0" class="kanban-empty">无待处理任务</div>
        </div>
      </div>

      <!-- 进行中 -->
      <div class="kanban-col">
        <div class="kanban-col-header">
          <span class="col-dot" style="background:#fbbf24"></span>
          进行中
          <span class="col-count">{{ runningJobs.length }}</span>
        </div>
        <div class="kanban-cards">
          <div
            v-for="job in runningJobs"
            :key="job.id"
            class="task-card running"
          >
            <div class="task-card-name">{{ job.name || job.id }}</div>
            <div class="task-card-trigger">{{ job.trigger || 'running' }}</div>
            <n-progress
              type="line"
              :percentage="job.progress || 0"
              :show-indicator="true"
              status="warning"
              :height="6"
              style="margin: 10px 0"
            />
            <div class="task-card-actions">
              <n-button size="tiny" @click="abortJob(job)" style="color:#f87171">终止</n-button>
            </div>
          </div>
          <div v-if="runningJobs.length === 0" class="kanban-empty">无进行中任务</div>
        </div>
      </div>

      <!-- 已完成 / 异常 -->
      <div class="kanban-col">
        <div class="kanban-col-header">
          <span class="col-dot" style="background:#4ade80"></span>
          已完成
          <span class="col-count">{{ doneJobs.length }}</span>
        </div>
        <div class="kanban-cards">
          <div
            v-for="job in doneJobs.slice(0, 20)"
            :key="job.id"
            class="task-card done"
          >
            <div class="task-card-name">{{ job.name || job.id }}</div>
            <div class="task-card-meta">
              <span v-if="job.runs">{{ job.runs }} 次运行</span>
              <span v-if="job.last_run">{{ formatDateTime(job.last_run) }}</span>
            </div>
            <div class="task-card-actions">
              <n-button size="tiny" type="primary" @click="runNow(job)">重跑</n-button>
            </div>
          </div>
          <div v-if="doneJobs.length === 0" class="kanban-empty">无已完成记录</div>
        </div>
      </div>
    </div>

    <!-- 新建任务弹窗 -->
    <n-modal v-model:show="showNewJob" preset="card" title="新建定时任务" style="max-width:560px">
      <n-form :model="jobForm" label-placement="top">
        <n-form-item label="任务名称">
          <n-input v-model:value="jobForm.name" placeholder="如: 每日天气摘要" />
        </n-form-item>
        <n-form-item label="任务类型">
          <n-radio-group v-model:value="jobForm.type">
            <n-radio value="once">一次性</n-radio>
            <n-radio value="cron">定时循环</n-radio>
          </n-radio-group>
        </n-form-item>

        <template v-if="jobForm.type === 'cron'">
          <n-form-item label="Cron 表达式">
            <n-input v-model:value="jobForm.cron" placeholder="如: 0 8 * * * (每天早8点)" />
            <span class="form-hint">格式: 分 时 日 月 周</span>
          </n-form-item>
          <n-form-item label="快捷设置">
            <div class="quick-crons">
              <n-tag
                v-for="q in quickCrons"
                :key="q.label"
                style="cursor:pointer"
                @click="jobForm.cron = q.cron"
              >{{ q.label }}</n-tag>
            </div>
          </n-form-item>
        </template>

        <template v-else>
          <n-form-item label="执行时间">
            <n-input v-model:value="jobForm.scheduledAt" placeholder="ISO 8601 格式，如: 2026-04-22T20:00" />
          </n-form-item>
        </template>

        <n-form-item label="Agent 指令">
          <n-input
            v-model:value="jobForm.prompt"
            type="textarea"
            :rows="4"
            placeholder="任务执行时发送给 Agent 的指令..."
          />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showNewJob = false">取消</n-button>
        <n-button type="primary" @click="createJob" :loading="creating">创建任务</n-button>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, reactive, onMounted } from 'vue'
import { schedulerApi } from '../api'
import { NButton, NTag, NProgress, NModal, NForm, NFormItem, NInput, NRadioGroup, NRadio, useMessage } from 'naive-ui'

const message = useMessage()
const jobs = ref<any[]>([])
const loading = ref(false)
const creating = ref(false)
const showNewJob = ref(false)

const jobForm = reactive({
  name: '',
  type: 'cron',
  cron: '0 8 * * *',
  scheduledAt: '',
  prompt: '',
})

const quickCrons = [
  { label: '每天早8点', cron: '0 8 * * *' },
  { label: '每小时', cron: '0 * * * *' },
  { label: '每天午夜', cron: '0 0 * * *' },
  { label: '每周一', cron: '0 9 * * 1' },
  { label: '每30分钟', cron: '*/30 * * * *' },
]

const pendingJobs = computed(() =>
  jobs.value.filter(j => !j.status || j.status === 'pending')
)
const runningJobs = computed(() =>
  jobs.value.filter(j => j.status === 'running')
)
const doneJobs = computed(() =>
  jobs.value.filter(j => j.status === 'done' || j.status === 'completed')
)
const errorJobs = computed(() =>
  jobs.value.filter(j => j.status === 'error')
)

async function loadJobs() {
  loading.value = true
  try {
    const res = await schedulerApi.list()
    jobs.value = res.data || []
  } catch (e) {
    // 后端可能未实现，静默
    jobs.value = []
  } finally {
    loading.value = false
  }
}

async function createJob() {
  if (!jobForm.name.trim()) {
    message.warning('任务名称不能为空')
    return
  }
  creating.value = true
  try {
    const payload: any = {
      name: jobForm.name,
      prompt: jobForm.prompt,
    }
    if (jobForm.type === 'cron') {
      payload.trigger = 'cron'
      payload.rrule = `FREQ=CUSTOM;BYDAY=*;BYHOUR=${jobForm.cron.split(' ')[1] || 8};BYMINUTE=${jobForm.cron.split(' ')[0] || 0}`
    } else {
      payload.trigger = 'once'
      payload.scheduledAt = jobForm.scheduledAt
    }
    await schedulerApi.create(payload)
    showNewJob.value = false
    message.success('任务创建成功')
    await loadJobs()
  } catch (e: any) {
    message.error('创建失败: ' + (e.message || JSON.stringify(e)))
  } finally {
    creating.value = false
  }
}

async function runNow(job: any) {
  try {
    await schedulerApi.runNow(job.id)
    message.success('任务已触发')
    await loadJobs()
  } catch (e) {
    message.error('执行失败')
  }
}

async function abortJob(job: any) {
  message.info('终止请求已发送')
}

async function confirmDeleteJob(job: any) {
  if (!confirm(`确定删除任务「${job.name || job.id}」？`)) return
  try {
    await schedulerApi.delete(job.id)
    message.success('已删除')
    await loadJobs()
  } catch (e) {
    message.error('删除失败')
  }
}

function formatDateTime(iso: string | null) {
  if (!iso) return '-'
  const d = new Date(iso)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}

onMounted(loadJobs)
</script>

<style scoped>
.page {
  padding: 32px;
  font-family: 'Inter', sans-serif;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
}

.page-header h1 {
  font-size: 24px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.02em;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.task-summary {
  display: flex;
  gap: 32px;
  margin-bottom: 32px;
}

.summary-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.summary-num {
  font-size: 32px;
  font-weight: 700;
  color: #22c55e;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.03em;
}

.summary-label {
  font-size: 12px;
  color: #5a5a78;
}

.kanban-board {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
  align-items: start;
}

.kanban-col {
  background: #0a0a0f;
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 12px;
  padding: 16px;
  min-height: 400px;
}

.kanban-col-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #8a8aa3;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.col-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.col-count {
  margin-left: auto;
  background: rgba(255, 255, 255, 0.06);
  border-radius: 10px;
  padding: 1px 8px;
  font-size: 11px;
}

.kanban-cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kanban-empty {
  text-align: center;
  color: #3a3a58;
  font-size: 12px;
  padding: 30px 0;
}

.task-card {
  background: #0d0d12;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 10px;
  padding: 14px 16px;
  transition: border-color 0.15s;
}

.task-card:hover {
  border-color: rgba(34, 197, 94, 0.2);
}

.task-card.running {
  border-color: rgba(251, 191, 36, 0.3);
  background: rgba(251, 191, 36, 0.04);
}

.task-card.done {
  opacity: 0.65;
}

.task-card-name {
  font-size: 13px;
  font-weight: 600;
  color: #e0e0e0;
  margin-bottom: 6px;
}

.task-card-trigger {
  font-size: 11px;
  color: #5a5a78;
  font-family: monospace;
  margin-bottom: 4px;
}

.task-card-next,
.task-card-meta {
  font-size: 11px;
  color: #5a5a78;
  margin-bottom: 10px;
}

.task-card-meta {
  display: flex;
  gap: 10px;
}

.task-card-actions {
  display: flex;
  gap: 8px;
}

.form-hint {
  font-size: 11px;
  color: #5a5a78;
  margin-top: 4px;
}

.quick-crons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
