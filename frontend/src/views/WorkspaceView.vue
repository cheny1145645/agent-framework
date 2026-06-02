<script setup lang="ts">
import { ref } from 'vue'
import * as api from '@/api'

const goal = ref('')
const taskId = ref('')
const status = ref('')
const result = ref<any>(null)

async function handleRun() {
  if (!goal.value.trim()) return
  const res = await api.runCoordinator({ user_goal: goal.value })
  taskId.value = res.task_id
  status.value = 'running'
}

async function handleRefresh() {
  if (!taskId.value) return
  result.value = await api.getCoordinatorTask(taskId.value)
  status.value = result.value.status
}
</script>

<template>
  <div class="workspace">
    <n-h2>工作区 — 多 Agent 编排</n-h2>

    <div class="input-row">
      <n-input v-model:value="goal" placeholder="输入任务目标，AI 自动拆解执行" @keydown.enter="handleRun" />
      <n-button type="primary" @click="handleRun">执行</n-button>
    </div>

    <n-card v-if="taskId" style="margin-top: 16px">
      <n-space>
        <n-tag :type="status === 'completed' ? 'success' : status === 'failed' ? 'error' : 'info'">
          {{ status }}
        </n-tag>
        <span>Task ID: {{ taskId }}</span>
        <n-button size="small" @click="handleRefresh">刷新</n-button>
      </n-space>
    </n-card>

    <n-card v-if="result?.stage_results" title="阶段结果" style="margin-top: 16px">
      <n-timeline>
        <n-timeline-item
          v-for="(sr, i) in result.stage_results"
          :key="i"
          :type="sr.success ? 'success' : 'error'"
          :title="sr.stage"
        >
          {{ sr.summary }}
        </n-timeline-item>
      </n-timeline>
      <pre v-if="result.final_output" class="output">{{ result.final_output }}</pre>
    </n-card>
  </div>
</template>

<style scoped>
.workspace {
  padding: 24px;
  max-width: 800px;
  margin: 0 auto;
}
.input-row {
  display: flex;
  gap: 8px;
}
.output {
  white-space: pre-wrap;
  font-size: 13px;
  background: var(--n-color-embedded);
  padding: 12px;
  border-radius: 8px;
  margin-top: 12px;
  max-height: 400px;
  overflow-y: auto;
}
</style>
