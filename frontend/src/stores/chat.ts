import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { chatApi, convApi, memoryApi, getGatewayClient, initGatewayClient } from '../api'
import { createToolStreamManager, toToolCall, formatToolOutput } from '../api/tool-stream'
import type { ToolStreamEntry } from '../api/tool-stream'

export interface Message {
  id: string
  role: 'user' | 'assistant' | 'system' | 'tool'
  content: string
  tool_calls: ToolCall[]
  model?: string
  latency_ms?: number
  streaming?: boolean
  timestamp?: number
}

export interface ToolCall {
  id: string
  name: string
  arguments: Record<string, unknown>
  result?: string
  error?: string
  status: 'pending' | 'running' | 'done' | 'error'
  duration_ms?: number
}

export interface ChatQueueItem {
  id: string
  text: string
  createdAt: number
}

export interface Conversation {
  id: number
  title: string
  sessionKey: string
  updatedAt?: number
}

export const useChatStore = defineStore('chat', () => {
  // ==================== 连接状态 ====================
  const connected = ref(false)
  const gatewayUrl = ref('ws://localhost:8000/gateway')
  const gatewayToken = ref('')

  // ==================== 会话状态 ====================
  const conversationId = ref<number | null>(null)
  const sessionKey = ref<string>('main')
  const conversations = ref<Conversation[]>([])
  const messages = ref<Message[]>([])
  const chatQueue = ref<ChatQueueItem[]>([])

  // ==================== 消息状态 ====================
  const isStreaming = ref(false)
  const streamingContent = ref('')
  const chatRunId = ref<string | null>(null)
  const chatStreamStartedAt = ref<number | null>(null)
  const lastError = ref<string | null>(null)

  // ==================== 工具调用状态 ====================
  const toolStream = createToolStreamManager()
  const toolCallInProgress = ref<ToolCall | null>(null)
  const activeToolCalls = computed(() => {
    return toolStream.getToolCalls().map(toToolCall)
  })

  // ==================== 初始化 ====================
  async function init() {
    // 加载会话列表
    try {
      const res = await convApi.list()
      // 后端返回 list，直接取 res.data；兼容 {data: [...]} 包装格式
      const list = Array.isArray(res.data) ? res.data : (res.data?.data ?? [])
      conversations.value = list

      if (list.length > 0) {
        await loadConversation(list[0].id)
      } else {
        // 列表为空，直接创建默认会话（不依赖后端返回）
        await createConversation('新对话')
      }
    } catch (err) {
      console.error('[Chat] Init failed:', err)
      lastError.value = `初始化失败: ${err}`
      // 即使后端不可用，也要创建默认会话，确保 UI 不出现"空列表+有气泡"的不一致状态
      await createConversation('新对话')
    }

    // 初始化 Gateway 连接
    initGateway()
  }

  function initGateway() {
    const client = initGatewayClient(gatewayUrl.value, gatewayToken.value)
    window.addEventListener('gateway:event', handleGatewayEvent as EventListener)
  }

  function destroyGateway() {
    window.removeEventListener('gateway:event', handleGatewayEvent as EventListener)
    const client = getGatewayClient()
    client?.stop()
  }

  function handleGatewayEvent(event: CustomEvent) {
    const evt = event.detail
    if (evt.event === 'chat.event') {
      handleChatEvent(evt.payload)
    } else if (evt.event === 'tool.event') {
      handleToolEvent(evt.payload)
    } else if (evt.event === 'chat.abort') {
      handleAbortEvent()
    }
  }

  function handleChatEvent(payload: any) {
    const { state, runId, message } = payload

    if (state === 'delta' && message?.text) {
      streamingContent.value += message.text
    } else if (state === 'final') {
      // 消息完成
      const finalMessage: Message = {
        id: runId || `msg-${Date.now()}`,
        role: 'assistant',
        content: streamingContent.value || message?.text || '',
        tool_calls: activeToolCalls.value,
        model: message?.model,
        streaming: false,
        timestamp: Date.now(),
      }
      messages.value.push(finalMessage)
      streamingContent.value = ''
      isStreaming.value = false
      chatRunId.value = null
      chatStreamStartedAt.value = null
    } else if (state === 'aborted') {
      // 中止
      const abortedMessage: Message = {
        id: runId || `msg-${Date.now()}`,
        role: 'assistant',
        content: streamingContent.value || '[已中止]',
        tool_calls: activeToolCalls.value,
        streaming: false,
        timestamp: Date.now(),
      }
      messages.value.push(abortedMessage)
      streamingContent.value = ''
      isStreaming.value = false
      chatRunId.value = null
    } else if (state === 'error') {
      lastError.value = payload.errorMessage || 'Chat error'
      isStreaming.value = false
    }
  }

  function handleToolEvent(payload: any) {
    const { toolCallId, name, phase, args, result, partialResult } = payload

    if (phase === 'start') {
      const entry: ToolStreamEntry = {
        toolCallId,
        runId: chatRunId.value || '',
        name,
        args,
        startedAt: Date.now(),
        updatedAt: Date.now(),
      }
      toolStream.addToolCall(entry)
      toolCallInProgress.value = toToolCall(entry)
    } else if (phase === 'update') {
      const output = formatToolOutput(partialResult)
      toolStream.updateToolCall(toolCallId, { output })
      const entry = toolStream.getToolCall(toolCallId)
      if (entry) {
        toolCallInProgress.value = toToolCall(entry)
      }
    } else if (phase === 'result') {
      const output = formatToolOutput(result)
      toolStream.updateToolCall(toolCallId, { output })
      const entry = toolStream.getToolCall(toolCallId)
      if (entry) {
        toolCallInProgress.value = toToolCall(entry)
      }
    }
  }

  function handleAbortEvent() {
    isStreaming.value = false
    streamingContent.value = ''
    chatRunId.value = null
  }

  // ==================== 会话管理 ====================
  async function createConversation(title?: string) {
    const res = await convApi.create(title)
    const newConv: Conversation = {
      id: res.data.id,
      title: title || res.data.title || '新对话',
      sessionKey: res.data.sessionKey || `conv-${res.data.id}`,
    }
    conversations.value.unshift(newConv)
    messages.value = []
    conversationId.value = res.data.id
    sessionKey.value = newConv.sessionKey
    return res.data.id
  }

  async function loadConversation(id: number) {
    conversationId.value = id
    const conv = conversations.value.find((c) => c.id === id)
    if (conv) {
      sessionKey.value = conv.sessionKey
    }

    // 清空当前消息
    messages.value = []
    streamingContent.value = ''
    isStreaming.value = false
    toolStream.reset()

    // 加载历史消息（从 /memory/conversations/{id}/messages）
    try {
      const res = await memoryApi.messages(id)
      // 后端返回 list 或 {data: [...]} 两种格式兼容
      const msgs = Array.isArray(res.data) ? res.data : (res.data?.data ?? [])
      if (msgs.length > 0) {
        messages.value = msgs
      }
    } catch (err) {
      console.error('[Chat] Load conversation failed:', err)
    }
  }

  // ==================== 消息发送 ====================
  async function sendMessage(content: string) {
    if (isStreaming.value) return

    const trimmed = content.trim()
    if (!trimmed) return

    // 如果没有会话，先创建一个
    if (!conversationId.value) {
      await createConversation()
    }

    isStreaming.value = true
    streamingContent.value = ''
    chatStreamStartedAt.value = Date.now()
    chatRunId.value = `run-${Date.now()}`

    // 添加用户消息
    const userMessage: Message = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: trimmed,
      tool_calls: [],
      timestamp: Date.now(),
    }
    messages.value.push(userMessage)

    // 重置工具流
    toolStream.reset()

    try {
      // 尝试使用 Gateway 协议
      const client = getGatewayClient()
      if (client?.connected) {
        await chatApi.sendViaGateway(trimmed, sessionKey.value)
      } else {
        // 回退到 HTTP Stream
        await sendMessageViaHttp(trimmed)
      }
    } catch (err) {
      console.error('[Chat] Send failed:', err)
      lastError.value = `发送失败: ${err}`
      isStreaming.value = false
    }
  }

  async function sendMessageViaHttp(content: string) {
    const response = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: content,
        conversation_id: conversationId.value,
        stream: true,
      }),
    })

    if (!response.ok) {
      const errText = await response.text().catch(() => response.statusText)
      throw new Error(`HTTP ${response.status}: ${errText}`)
    }

    const reader = response.body?.getReader()
    if (!reader) {
      isStreaming.value = false
      chatRunId.value = null
      streamingContent.value = ''
      return
    }

    const decoder = new TextDecoder()
    let currentEvent = ''
    let currentData = ''

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) break

      const text = decoder.decode(value, { stream: true })
      const lines = text.split('\n')

      for (const line of lines) {
        if (line.startsWith('event:')) {
          currentEvent = line.slice(6).trim()
        } else if (line.startsWith('data:')) {
          currentData = line.slice(5).trim()
          try {
            const data = JSON.parse(currentData)
            if (currentEvent === 'conversation') {
              // 后端新建了会话，更新前端 ID
              if (data.id) conversationId.value = Number(data.id)
            } else if (currentEvent === 'tool_call') {
              handleToolEvent({ ...data, phase: data.phase || 'result' })
            } else if (currentEvent === 'content') {
              streamingContent.value += data.chunk
            } else if (currentEvent === 'done') {
              const finalMessage: Message = {
                id: chatRunId.value || `msg-${Date.now()}`,
                role: 'assistant',
                content: streamingContent.value,
                tool_calls: activeToolCalls.value,
                streaming: false,
                timestamp: Date.now(),
              }
              messages.value.push(finalMessage)
              streamingContent.value = ''
              isStreaming.value = false
              chatRunId.value = null
            }
          } catch {
            // 跳过解析错误
          }
          currentEvent = ''
          currentData = ''
        }
      }
      }
    } finally {
      reader.cancel().catch(() => {})
    }

    // 确保消息完成
    if (isStreaming.value && streamingContent.value) {
      const finalMessage: Message = {
        id: chatRunId.value || `msg-${Date.now()}`,
        role: 'assistant',
        content: streamingContent.value,
        tool_calls: activeToolCalls.value,
        streaming: false,
        timestamp: Date.now(),
      }
      messages.value.push(finalMessage)
      streamingContent.value = ''
      isStreaming.value = false
      chatRunId.value = null
    }
  }

  async function abortChat() {
    if (!isStreaming.value) return

    try {
      const client = getGatewayClient()
      if (client?.connected) {
        await chatApi.abort(sessionKey.value, chatRunId.value || undefined)
      } else {
        await fetch('/api/chat/abort', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_key: sessionKey.value, run_id: chatRunId.value }),
        })
      }
    } catch (err) {
      console.error('[Chat] Abort failed:', err)
    }

    isStreaming.value = false
    streamingContent.value = ''
    chatRunId.value = null
  }

  async function clearSession() {
    if (!conversationId.value) return

    try {
      await chatApi.clearSession(conversationId.value)
      messages.value = []
      toolStream.reset()
    } catch (err) {
      console.error('[Chat] Clear session failed:', err)
    }
  }

  // ==================== 工具调用 ====================
  async function invokeTool(name: string, args: Record<string, unknown>) {
    const toolCallId = `tool-${crypto.randomUUID?.() || Date.now()}-${Math.random().toString(36).slice(2)}`

    // 添加工具调用卡片
    const entry: ToolStreamEntry = {
      toolCallId,
      runId: chatRunId.value || '',
      name,
      args,
      startedAt: Date.now(),
      updatedAt: Date.now(),
    }
    toolStream.addToolCall(entry)

    try {
      const client = getGatewayClient()
      if (client?.connected) {
        const result = await client.request('tools.invoke', { name, arguments: args })
        toolStream.updateToolCall(toolCallId, {
          output: formatToolOutput(result) || undefined,
        })
      } else {
        const res = await fetch('/api/tools/invoke', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, arguments: args }),
        })
        const result = await res.json()
        toolStream.updateToolCall(toolCallId, {
          output: formatToolOutput(result) || undefined,
        })
      }
    } catch (err) {
      toolStream.updateToolCall(toolCallId, {
        phase: 'error',
        error: String(err),
        output: undefined,
      })
    }

    const updatedEntry = toolStream.getToolCall(toolCallId)
    return updatedEntry ? toToolCall(updatedEntry) : null
  }

  // ==================== 返回 ====================
  return {
    // 状态
    connected,
    gatewayUrl,
    gatewayToken,
    conversationId,
    sessionKey,
    conversations,
    messages,
    chatQueue,
    isStreaming,
    streamingContent,
    chatRunId,
    chatStreamStartedAt,
    lastError,
    toolCallInProgress,
    activeToolCalls,

    // 方法
    init,
    initGateway,
    destroyGateway,
    createConversation,
    loadConversation,
    sendMessage,
    abortChat,
    clearSession,
    invokeTool,
  }
})
