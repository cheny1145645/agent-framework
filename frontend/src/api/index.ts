import axios from 'axios'
import { GatewayClient } from './gateway'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

// ==================== Gateway Client ====================
let gatewayClient: GatewayClient | null = null

export function getGatewayClient(): GatewayClient | null {
  return gatewayClient
}

export function initGatewayClient(url: string, token?: string): GatewayClient {
  if (gatewayClient) {
    gatewayClient.stop()
  }
  gatewayClient = new GatewayClient({
    url,
    token,
    onHello: (hello) => {
      console.log('[Gateway] Connected:', hello)
    },
    onEvent: (evt) => {
      // 事件会在 chat store 中处理
      window.dispatchEvent(new CustomEvent('gateway:event', { detail: evt }))
    },
    onClose: (info) => {
      console.log('[Gateway] Closed:', info)
    },
  })
  try {
    gatewayClient.start()
  } catch (err) {
    console.error('[Gateway] Failed to start:', err)
  }
  return gatewayClient
}

// ==================== Chat API ====================
export const chatApi = {
  send: (message: string, conversationId?: number) =>
    api.post('/chat', { message, conversation_id: conversationId, stream: false }),

  sendStream: (message: string, conversationId?: number) =>
    api.post('/chat/stream', { message, conversation_id: conversationId, stream: true }, {
      responseType: 'stream',
    }),

  clearSession: (conversationId: number) =>
    api.delete(`/chat/session/${conversationId}`),

  // Gateway 协议调用
  sendViaGateway: async (message: string, sessionKey: string) => {
    if (!gatewayClient?.connected) {
      throw new Error('Gateway not connected')
    }
    return gatewayClient.request('chat.send', {
      sessionKey,
      message,
      deliver: false,
    })
  },

  getHistory: async (sessionKey: string, limit = 200) => {
    if (!gatewayClient?.connected) {
      throw new Error('Gateway not connected')
    }
    return gatewayClient.request<{ messages?: any[] }>('chat.history', {
      sessionKey,
      limit,
    })
  },

  abort: async (sessionKey: string, runId?: string) => {
    if (!gatewayClient?.connected) {
      throw new Error('Gateway not connected')
    }
    return gatewayClient.request('chat.abort', {
      sessionKey,
      runId,
    })
  },
}

// ==================== Conversations API ====================
export const convApi = {
  list: () => api.get('/conversations'),
  create: (title?: string) => api.post('/conversations', { title }),
  get: (id: number) => api.get(`/conversations/${id}`),
  delete: (id: number) => api.delete(`/conversations/${id}`),
}

// ==================== Memory API ====================
export const memoryApi = {
  stats: () => api.get('/memory/stats'),
  messages: (convId: number, limit = 50) =>
    api.get(`/memory/conversations/${convId}/messages`, { params: { limit } }),
  // 长期记忆
  longStats: () => api.get('/memory/long/stats'),
  longList: (params?: { category?: string; limit?: number }) =>
    api.get('/memory/long', { params }),
  longSearch: (query: string, topK = 5, category?: string) =>
    api.post('/memory/long/search', { query, top_k: topK, category }),
  longAdd: (data: { content: string; category?: string; importance?: number; tags?: string[] }) =>
    api.post('/memory/long', data),
  longDelete: (id: string) => api.delete(`/memory/long/${id}`),
}

// ==================== Tools API ====================
export const toolsApi = {
  list: () => api.get('/tools'),
  invoke: (name: string, args: Record<string, unknown>) =>
    api.post('/tools/invoke', { name, arguments: args }),
  // Gateway 协议调用
  listViaGateway: async () => {
    if (!gatewayClient?.connected) {
      throw new Error('Gateway not connected')
    }
    return gatewayClient.request('tools.list', {})
  },
}

// ==================== Skills API ====================
export const skillsApi = {
  list: () => api.get('/skills'),
  get: (id: number) => api.get(`/skills/${id}`),
  create: (data: { name: string; title: string; triggers: string[]; content: string }) =>
    api.post('/skills', data),
  loadDirectory: () => api.post('/skills/load-directory'),
  delete: (id: number) => api.delete(`/skills/${id}`),
}

// ==================== Agents API ====================
// 注意：后端路径是 /scheduler/agents，非 /agents
export const agentsApi = {
  list: () => api.get('/scheduler/agents'),
  get: (id: string) => api.get(`/scheduler/agents/${id}`),
  create: (data: { name: string; model?: string }) => api.post('/scheduler/agents', data),
  update: (id: string, data: any) => api.patch(`/scheduler/agents/${id}`, data),
  delete: (id: string) => api.delete(`/scheduler/agents/${id}`),
  sendTask: (data: any) => api.post('/scheduler/agents/tasks', data),
}

// ==================== Sessions API ====================
// 注意：后端无 /sessions 路由，使用 /conversations 替代
export const sessionsApi = {
  list: (params?: { limit?: number; agentId?: string }) =>
    api.get('/conversations', { params }),
  get: (key: string) => api.get(`/conversations/${encodeURIComponent(key)}`),
  reset: (key: string) => api.post(`/conversations/${encodeURIComponent(key)}`),
}

// ==================== Scheduler API ====================
// 注意：后端路径是 /scheduler/tasks，非 /scheduler/jobs
export const schedulerApi = {
  list: () => api.get('/scheduler/tasks'),
  create: (data: any) => api.post('/scheduler/tasks/cron', data),
  createInterval: (data: any) => api.post('/scheduler/tasks/interval', data),
  createOnce: (data: any) => api.post('/scheduler/tasks/once', data),
  delete: (taskId: string) => api.delete(`/scheduler/tasks/${encodeURIComponent(taskId)}`),
  pause: (taskId: string) => api.post(`/scheduler/tasks/${encodeURIComponent(taskId)}/pause`),
  resume: (taskId: string) => api.post(`/scheduler/tasks/${encodeURIComponent(taskId)}/resume`),
  runNow: (taskId: string) => api.post(`/scheduler/tasks/${encodeURIComponent(taskId)}/run`),
}

// ==================== Health API ====================
export const healthApi = {
  status: () => api.get('/health'),
  config: () => api.get('/config'),
  updateConfig: (config: any) => api.post('/config', config),
}

// ==================== MCP API ====================
export const mcpApi = {
  list: () => api.get('/mcp/servers'),
  add: (data: { name: string; command: string; args: string[]; env?: Record<string, string> }) =>
    api.post('/mcp/servers', data),
  update: (name: string, data: { command?: string; args?: string[]; env?: Record<string, string> }) =>
    api.patch(`/mcp/servers/${name}`, data),
  remove: (name: string) => api.delete(`/mcp/servers/${name}`),
  test: (data: { command: string; args: string[]; env?: Record<string, string> }) =>
    api.post('/mcp/servers/test', data),
  tools: () => api.get('/mcp/tools'),
}

export default api
