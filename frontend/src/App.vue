<script setup lang="ts">
import { darkTheme, zhCN, dateZhCN } from 'naive-ui'
import { ref } from 'vue'
import Sidebar from './components/Sidebar.vue'

const isDark = ref(true)
</script>

<template>
  <n-config-provider :theme="isDark ? darkTheme : null" :locale="zhCN" :date-locale="dateZhCN">
    <n-message-provider>
      <n-layout class="app-layout">
        <Sidebar />
        <n-layout-content class="main-content">
          <router-view />
        </n-layout-content>
      </n-layout>
    </n-message-provider>
  </n-config-provider>
</template>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}
html, body, #app {
  height: 100%;
  font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
.app-layout {
  height: 100vh;
  display: flex;
}
.main-content {
  flex: 1;
  overflow: hidden;
}
</style>
