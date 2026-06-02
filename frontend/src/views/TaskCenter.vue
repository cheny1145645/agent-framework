<script setup lang="ts">
import { ref } from 'vue'
import * as api from '@/api'

const tasks = ref<any[]>([])

async function loadTasks() {
  const res = await api.listSchedulerTasks()
  tasks.value = res.tasks || []
}

loadTasks()
</script>

<template>
  <div class="task-center">
    <n-h2>任务中心</n-h2>
    <n-empty v-if="tasks.length === 0" description="暂无定时任务" />
    <n-list v-else>
      <n-list-item v-for="t in tasks" :key="t.id">
        <n-thing :title="t.name">
          {{ t.description }}
          <template #description>
            <n-tag size="small">{{ t.status }}</n-tag>
          </template>
        </n-thing>
      </n-list-item>
    </n-list>
  </div>
</template>

<style scoped>
.task-center {
  padding: 24px;
  max-width: 800px;
  margin: 0 auto;
}
</style>
