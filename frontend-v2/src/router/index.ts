import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      redirect: '/chat',
    },
    {
      path: '/chat',
      name: 'Chat',
      component: () => import('@/views/ChatView.vue'),
    },
    {
      path: '/conversations',
      name: 'Conversations',
      component: () => import('@/views/ConversationsView.vue'),
    },
    {
      path: '/chat/:id',
      name: 'ChatConversation',
      component: () => import('@/views/ChatView.vue'),
    },
    {
      path: '/tools',
      name: 'Tools',
      component: () => import('@/views/ToolsView.vue'),
    },
    {
      path: '/skills',
      name: 'Skills',
      component: () => import('@/views/SkillsView.vue'),
    },
    {
      path: '/memory',
      name: 'Memory',
      component: () => import('@/views/MemoryView.vue'),
    },
    {
      path: '/config',
      name: 'Config',
      component: () => import('@/views/SettingsView.vue'),
    },
    {
      path: '/mcp',
      name: 'MCP',
      component: () => import('@/views/MCPView.vue'),
    },
    {
      path: '/agents',
      name: 'Agents',
      component: () => import('@/views/AgentsView.vue'),
    },
    {
      path: '/coordinator',
      name: 'Coordinator',
      component: () => import('@/views/CoordinatorView.vue'),
    },
    {
      path: '/scheduler',
      name: 'Scheduler',
      component: () => import('@/views/SchedulerView.vue'),
    },
    {
      path: '/rag',
      name: 'RAG',
      component: () => import('@/views/RAGView.vue'),
    },
    {
      path: '/multimodal',
      name: 'Multimodal',
      component: () => import('@/views/MultimodalView.vue'),
    },
  ],
})

export default router