<script setup lang="ts">
import { useRoute } from 'vue-router'

const route = useRoute()

const menuOptions = [
  { label: '对话', key: 'chat', path: '/' },
  { label: '会话', key: 'conversations', path: '/conversations' },
  { label: 'Skill 市场', key: 'skills', path: '/skills' },
  { label: '记忆', key: 'memory', path: '/memory' },
  { label: '工作区', key: 'workspace', path: '/workspace' },
  { label: '任务', key: 'tasks', path: '/tasks' },
  { label: '设置', key: 'settings', path: '/settings' },
]

function activeKey(): string {
  const name = route.name as string
  return name || 'chat'
}
</script>

<template>
  <n-layout-sider
    bordered
    collapse-mode="width"
    :collapsed-width="64"
    :width="200"
    class="sidebar"
  >
    <div class="logo">
      <span class="logo-icon">⚡</span>
      <span class="logo-text">OmniAgent</span>
    </div>
    <n-menu
      :value="activeKey()"
      :options="menuOptions"
      @update:value="(_: string, item: any) => $router.push(item.path)"
    />
  </n-layout-sider>
</template>

<style scoped>
.sidebar {
  height: 100vh;
  display: flex;
  flex-direction: column;
}
.logo {
  padding: 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  border-bottom: 1px solid var(--n-border-color);
}
.logo-icon {
  font-size: 24px;
}
.logo-text {
  font-size: 18px;
  font-weight: 700;
}
</style>
