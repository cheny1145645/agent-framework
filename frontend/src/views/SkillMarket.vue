<script setup lang="ts">
import { ref, onMounted } from 'vue'
import * as api from '@/api'
import type { Skill } from '@/types'

const skills = ref<Skill[]>([])
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  skills.value = await api.listSkills()
  loading.value = false
})

async function handleDelete(id: number) {
  await api.deleteSkill(id)
  skills.value = skills.value.filter(s => s.id !== id)
}

async function handleLoadDir() {
  await api.loadSkillsDirectory()
  skills.value = await api.listSkills()
}
</script>

<template>
  <div class="skill-market">
    <n-h2>Skill 市场</n-h2>
    <n-button @click="handleLoadDir" style="margin-bottom: 16px">从目录导入</n-button>

    <n-spin :show="loading">
      <n-grid :cols="2" :x-gap="12" :y-gap="12">
        <n-grid-item v-for="s in skills" :key="s.id">
          <n-card :title="s.title || s.name" size="small">
            <template #header-extra>
              <n-tag :type="s.efficiency > 0.6 ? 'success' : 'warning'" size="small">
                {{ (s.efficiency * 100).toFixed(0) }}%
              </n-tag>
            </template>
            <p>{{ s.content?.slice(0, 120) }}...</p>
            <template #footer>
              <n-space>
                <n-tag v-for="t in s.triggers" :key="t" size="small">{{ t }}</n-tag>
              </n-space>
              <n-button text type="error" size="small" @click="handleDelete(s.id)">删除</n-button>
            </template>
          </n-card>
        </n-grid-item>
      </n-grid>
    </n-spin>
  </div>
</template>

<style scoped>
.skill-market {
  padding: 24px;
  max-width: 900px;
  margin: 0 auto;
}
</style>
