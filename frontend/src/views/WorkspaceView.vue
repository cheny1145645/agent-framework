<template>
  <div class="page">
    <div class="page-header">
      <h1>工作区</h1>
      <n-button type="primary" @click="showNewAgent = true">+ 新建 Agent</n-button>
    </div>

    <div class="workspace-layout">
      <!-- 左侧：Agent 列表 -->
      <aside class="agent-sidebar">
        <div class="sidebar-title">子 Agent</div>
        <div
          v-for="agent in agents"
          :key="agent.id"
          class="agent-item"
          :class="{ active: selectedAgent?.id === agent.id }"
          @click="selectAgent(agent)"
        >
          <div class="agent-name">{{ agent.name }}</div>
          <div class="agent-status">
            <span class="status-dot" :class="agent.status"></span>
            {{ agentStatusLabel(agent.status) }}
          </div>
        </div>
        <div v-if="agents.length === 0" class="empty-agents">
          暂无子 Agent
        </div>
      </aside>

      <!-- 右侧：Agent 终端 -->
      <main class="agent-terminal">
        <div v-if="!selectedAgent" class="no-selection">
          <div class="no-selection-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="width:48px;height:48px;opacity:0.25"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
          </div>
          <p>选择左侧 Agent 查看详情</p>
          <p class="no-selection-hint">子 Agent 由主 Agent 任务拆分时自动创建</p>
        </div>

        <div v-else class="terminal-content">
          <!-- Agent 状态栏 -->
          <div class="terminal-header">
            <span class="terminal-name">{{ selectedAgent.name }}</span>
            <div class="terminal-meta">
              <n-tag size="small" :type="agentStatusType(selectedAgent.status)">
                {{ agentStatusLabel(selectedAgent.status) }}
              </n-tag>
              <span class="terminal-model">{{ selectedAgent.model || '默认模型' }}</span>
            </div>
          </div>

          <!-- 任务日志 -->
          <div class="terminal-log" ref="logEl">
            <div v-for="(log, i) in selectedAgent.logs" :key="i" class="log-entry">
              <span class="log-time">{{ log.time }}</span>
              <span class="log-type" :class="log.type">{{ log.label }}</span>
              <span class="log-msg">{{ log.msg }}</span>
            </div>
            <div v-if="!selectedAgent.logs.length" class="log-empty">
              等待任务分配...
            </div>
          </div>

          <!-- 任务列表 -->
          <div class="tasks-section">
            <div class="tasks-title">分配任务</div>
            <div v-for="task in selectedAgent.tasks" :key="task.id" class="task-item">
              <div class="task-priority" :class="task.priority">{{ task.priority }}</div>
              <div class="task-desc">{{ task.description }}</div>
              <n-tag size="tiny" :type="taskStatusType(task.status)">{{ task.status }}</n-tag>
            </div>
            <div v-if="!selectedAgent.tasks?.length" class="task-empty">
              暂无分配任务
            </div>
            <!-- 任务输入 -->
            <div class="task-input-row">
              <n-input
                v-model:value="taskInput"
                size="tiny"
                placeholder="输入任务描述，回车发送..."
                @keydown.enter.prevent="runAgent"
              />
            </div>
          </div>

          <!-- 操作 -->
          <div class="terminal-actions">
            <n-button size="small" @click="runAgent" :loading="running" type="primary">
              立即执行
            </n-button>
            <n-button size="small" @click="abortAgent">终止</n-button>
          </div>
        </div>
      </main>
    </div>

    <!-- 新建 Agent 弹窗 -->
    <n-modal v-model:show="showNewAgent" preset="card" title="新建子 Agent" style="max-width:480px">
      <n-form :model="newAgentForm" label-placement="top">
        <n-form-item label="Agent 名称">
          <n-input v-model:value="newAgentForm.name" placeholder="如: 代码审查 Agent" />
        </n-form-item>
        <n-form-item label="模型（留空使用默认）">
          <n-select
            v-model:value="newAgentForm.model"
            :options="modelOptions"
            placeholder="选择模型"
            clearable
          />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showNewAgent = false">取消</n-button>
        <n-button type="primary" @click="createAgent">创建</n-button>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, nextTick, onMounted } from 'vue'
import { agentsApi } from '../api'
import { NButton, NTag, NModal, NForm, NFormItem, NInput, NSelect, useMessage } from 'naive-ui'

const message = useMessage()
const agents = ref<any[]>([])
const selectedAgent = ref<any>(null)
const showNewAgent = ref(false)
const running = ref(false)
const logEl = ref<HTMLElement | null>(null)
const taskInput = ref('')

const newAgentForm = reactive({ name: '', model: '' })

const modelOptions = [
  { label: 'DeepSeek V3', value: 'deepseek-v3-2-251201' },
  { label: 'DeepSeek R1', value: 'deepseek-r1-250113' },
  { label: 'Ollama 本地', value: 'llama3' },
]

async function loadAgents() {
  try {
    const res = await agentsApi.list()
    agents.value = res.data.map((a: any) => ({
      ...a,
      logs: a.logs || [],
      tasks: a.tasks || [],
      status: a.status || 'idle',
    }))
  } catch (e) {
    // 静默失败，显示空状态
    agents.value = []
  }
}

function selectAgent(agent: any) {
  selectedAgent.value = agent
}

function agentStatusLabel(s: string) {
  const map: Record<string, string> = {
    idle: '空闲', running: '执行中', done: '已完成', error: '异常',
  }
  return map[s] || s
}

function agentStatusType(s: string) {
  const map: Record<string, string> = {
    idle: 'default', running: 'info', done: 'success', error: 'error',
  }
  return (map[s] || 'default') as any
}

function taskStatusType(s: string) {
  const map: Record<string, string> = {
    pending: 'default', running: 'info', done: 'success', failed: 'error',
  }
  return (map[s] || 'default') as any
}

async function createAgent() {
  if (!newAgentForm.name.trim()) {
    message.warning('名称不能为空')
    return
  }
  try {
    const res = await agentsApi.create({ name: newAgentForm.name, model: newAgentForm.model || undefined })
    agents.value.push({ ...res.data, logs: [], tasks: [], status: 'idle' })
    showNewAgent.value = false
    newAgentForm.name = ''
    newAgentForm.model = ''
    message.success('Agent 创建成功')
  } catch (e: any) {
    message.error('创建失败: ' + (e.message || JSON.stringify(e)))
  }
}

async function runAgent() {
  if (!selectedAgent.value || !taskInput.value.trim()) return
  running.value = true
  const desc = taskInput.value.trim()
  taskInput.value = ''
  const log = (label: string, msg: string, type = 'info') => {
    if (!selectedAgent.value) return
    const t = new Date()
    selectedAgent.value.logs.push({
      time: `${t.getHours()}:${String(t.getMinutes()).padStart(2, '0')}:${String(t.getSeconds()).padStart(2, '0')}`,
      label, msg, type,
    })
    nextTick(() => {
      if (logEl.value) logEl.value.scrollTop = logEl.value.scrollHeight
    })
  }

  log('SYS', `任务下发: ${desc.slice(0, 60)}`, 'info')
  try {
    const res = await agentsApi.sendTask({
      worker_id: selectedAgent.value.id,
      description: desc,
      priority: 1,
    })
    const taskId = res.data?.task_id
    if (taskId) {
      selectedAgent.value.tasks.push({
        id: taskId,
        description: desc,
        priority: 1,
        status: 'running',
      })
      log('AGENT', `任务已创建: ${taskId}`, 'info')
    }
    log('DONE', '任务已提交，等待执行', 'success')
  } catch (e: any) {
    log('ERROR', '任务下发失败: ' + (e.message || JSON.stringify(e)), 'error')
  } finally {
    running.value = false
  }
}

function abortAgent() {
  if (!selectedAgent.value) return
  message.info('终止请求已发送')
}

onMounted(loadAgents)
</script>

<style scoped>
.page {
  padding: 32px;
  height: 100%;
  display: flex;
  flex-direction: column;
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

.workspace-layout {
  display: flex;
  gap: 20px;
  flex: 1;
  min-height: 0;
}

.agent-sidebar {
  width: 220px;
  flex-shrink: 0;
  background: #0d0d12;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  padding: 16px;
  overflow-y: auto;
}

.sidebar-title {
  font-size: 11px;
  font-weight: 600;
  color: #5a5a78;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 12px;
}

.agent-item {
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s;
  margin-bottom: 4px;
}

.agent-item:hover {
  background: rgba(34, 197, 94, 0.08);
}

.agent-item.active {
  background: rgba(34, 197, 94, 0.14);
  border: 1px solid rgba(34, 197, 94, 0.2);
}

.agent-name {
  font-size: 13px;
  font-weight: 600;
  color: #e0e0e0;
  margin-bottom: 4px;
}

.agent-status {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: #5a5a78;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.status-dot.idle { background: #5a5a78; }
.status-dot.running { background: #22c55e; animation: pulse 1.5s infinite; }
.status-dot.done { background: #4ade80; }
.status-dot.error { background: #f87171; }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.empty-agents {
  font-size: 12px;
  color: #5a5a78;
  text-align: center;
  padding: 20px 0;
}

.agent-terminal {
  flex: 1;
  background: #0d0d12;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.no-selection {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  gap: 12px;
  color: #5a5a78;
}

.no-selection-icon {
  display: flex;
  align-items: center;
  justify-content: center;
}

.no-selection-hint {
  font-size: 12px;
  color: #3a3a58;
}

.terminal-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 20px;
  min-height: 0;
  overflow: hidden;
}

.terminal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.terminal-name {
  font-size: 16px;
  font-weight: 700;
  color: #fff;
}

.terminal-meta {
  display: flex;
  align-items: center;
  gap: 10px;
}

.terminal-model {
  font-size: 11px;
  color: #5a5a78;
  font-family: monospace;
}

.terminal-log {
  flex: 1;
  overflow-y: auto;
  background: #050506;
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 8px;
  padding: 12px;
  font-family: 'JetBrains Mono', 'Courier New', monospace;
  font-size: 12px;
  margin-bottom: 16px;
  min-height: 160px;
}

.log-entry {
  display: flex;
  gap: 10px;
  margin-bottom: 6px;
  align-items: baseline;
  line-height: 1.5;
}

.log-time {
  color: #3a3a58;
  flex-shrink: 0;
}

.log-type {
  flex-shrink: 0;
  padding: 0 6px;
  border-radius: 4px;
  font-weight: 600;
  font-size: 11px;
}

.log-type.SYS { color: #22c55e; background: rgba(34, 197, 94, 0.12); }
.log-type.LLM { color: #a78bfa; background: rgba(167, 139, 250, 0.12); }
.log-type.TOOL { color: #fbbf24; background: rgba(251, 191, 36, 0.12); }
.log-type.AGENT { color: #60a5fa; background: rgba(96, 165, 250, 0.12); }
.log-type.DONE { color: #4ade80; background: rgba(74, 222, 128, 0.12); }
.log-type.success { color: #4ade80; background: rgba(74, 222, 128, 0.12); }
.log-type.error { color: #f87171; background: rgba(248, 113, 113, 0.12); }

.log-msg {
  color: #c0c0d0;
  word-break: break-all;
}

.log-empty {
  color: #3a3a58;
  text-align: center;
  padding: 20px;
}

.tasks-section {
  margin-bottom: 12px;
}

.tasks-title {
  font-size: 11px;
  font-weight: 600;
  color: #5a5a78;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 8px;
}

.task-item {
  display: flex;
  align-items: center;
  gap: 10px;
  background: rgba(34, 197, 94, 0.04);
  border: 1px solid rgba(34, 197, 94, 0.1);
  border-radius: 6px;
  padding: 8px 12px;
  margin-bottom: 6px;
}

.task-priority {
  width: 20px;
  height: 20px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.task-priority.P0 { background: rgba(248, 113, 113, 0.3); color: #f87171; }
.task-priority.P1 { background: rgba(251, 191, 36, 0.3); color: #fbbf24; }
.task-priority.P2 { background: rgba(34, 197, 94, 0.2); color: #22c55e; }

.task-desc {
  flex: 1;
  font-size: 12px;
  color: #c0c0d0;
}

.task-empty {
  font-size: 12px;
  color: #3a3a58;
  text-align: center;
  padding: 10px;
}

.task-input-row {
  margin-top: 10px;
}

.terminal-actions {
  display: flex;
  gap: 10px;
}
</style>
