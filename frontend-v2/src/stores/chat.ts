import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import {
  chat as apiChat,
  chatStream,
  abortChat,
  getMessages,
} from '@/api'
import type {
  ChatResponse,
  ToolCall,
  SSEToolCallEvent,
  Message,
} from '@/types'

export interface StreamingToolCall {
  toolCallId: string
  name: string
  args: Record<string, unknown>
  output: string
  success: boolean
  duration_ms: number
  loading: boolean
}

export const useChatStore = defineStore('chat', () => {
  const conversationId = ref<number | string | null>(null)
  const messages = ref<Message[]>([])
  const streamingContent = ref('')
  const isStreaming = ref(false)
  const streamingToolCalls = ref<StreamingToolCall[]>([])
  const abortController = ref<AbortController | null>(null)
  const error = ref<string | null>(null)

  const hasActiveStream = computed(() => isStreaming.value)

  function addUserMessage(content: string) {
    messages.value.push({
      id: Date.now(),
      role: 'user',
      content,
      tool_calls: null,
      model: null,
      latency_ms: null,
      created_at: new Date().toISOString(),
    })
  }

  function addAssistantMessage(response: ChatResponse) {
    messages.value.push({
      id: Date.now(),
      role: 'assistant',
      content: response.content,
      tool_calls: response.tool_calls,
      model: response.model,
      latency_ms: response.latency_ms,
      created_at: new Date().toISOString(),
    })
  }

  async function sendMessage(message: string, convId?: number | string | null) {
    error.value = null
    addUserMessage(message)

    const request = {
      message,
      conversation_id: convId ?? conversationId.value,
      stream: true,
      use_tools: true,
    }

    const controller = new AbortController()
    abortController.value = controller

    try {
      const response = await chatStream(request)
      const aborted = await processSSEStream(response, controller)
      if (aborted) return
    } catch (e: any) {
      if (e.name === 'AbortError') {
        streamingContent.value += '\n\n[对话已中止]'
      } else {
        error.value = e.message || '请求失败'
        streamingContent.value = `\n\n[错误: ${error.value}]`
      }
    } finally {
      finalizeStreaming()
    }
  }

  async function processSSEStream(response: Response, controller: AbortController): Promise<boolean> {
    // eslint-disable-next-line @typescript-eslint/no-non-null-assertion
    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    streamingContent.value = ''
    streamingToolCalls.value = []
    isStreaming.value = true

    while (true) {
      if (controller.signal.aborted) {
        reader.cancel()
        return true
      }

      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (controller.signal.aborted) {
          reader.cancel()
          return true
        }
        if (line.startsWith('event: ')) {
          const eventType = line.slice(7)
          if (eventType === 'done') {
            reader.cancel()
            flushAssistantMessage()
            return false
          }
          if (eventType === 'aborted') {
            reader.cancel()
            streamingContent.value += '\n\n[对话已中止]'
            return true
          }
          if (eventType === 'error') {
            reader.cancel()
            return false
          }
        }
        if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6))
            handleSSEEvent(data)
          } catch {
            // skip unparseable
          }
        }
      }
    }
    flushAssistantMessage()
    return false
  }

  function handleSSEEvent(data: any) {
    // conversation event
    if (data.id && !data.chunk && !data.name && !data.error && !data.reason) {
      conversationId.value = data.id
      return
    }

    // content event
    if (data.chunk !== undefined) {
      streamingContent.value += data.chunk
      return
    }

    // tool_call event
    if (data.name && data.phase) {
      const tc = data as SSEToolCallEvent
      if (tc.phase === 'start') {
        streamingToolCalls.value.push({
          toolCallId: tc.toolCallId,
          name: tc.name,
          args: tc.args || {},
          output: '',
          success: false,
          duration_ms: 0,
          loading: true,
        })
      } else if (tc.phase === 'result') {
        const existing = streamingToolCalls.value.find(t => t.toolCallId === tc.toolCallId)
        if (existing) {
          existing.loading = false
          existing.output = tc.result || ''
          existing.success = tc.success ?? false
          existing.duration_ms = tc.duration_ms ?? 0
        }
      }
      return
    }

    // error event
    if (data.error) {
      error.value = data.error
    }
  }

  function flushAssistantMessage() {
    const content = streamingContent.value
    const tc = [...streamingToolCalls.value]
    if (!content && tc.length === 0) return

    const toolCalls: ToolCall[] = tc.map(t => ({
      name: t.name,
      arguments: t.args,
      output: t.output,
      success: t.success,
      duration_ms: t.duration_ms,
    }))

    messages.value.push({
      id: Date.now(),
      role: 'assistant',
      content,
      tool_calls: toolCalls.length > 0 ? toolCalls : null,
      model: null,
      latency_ms: null,
      created_at: new Date().toISOString(),
    })
  }

  function finalizeStreaming() {
    flushAssistantMessage()
    streamingContent.value = ''
    streamingToolCalls.value = []
    isStreaming.value = false
    abortController.value = null
  }

  async function stopStreaming() {
    if (abortController.value) {
      abortController.value.abort()
      if (conversationId.value) {
        try {
          await abortChat(String(conversationId.value))
        } catch { /* ignore */ }
      }
    }
  }

  async function loadMessages(convId: number | string) {
    conversationId.value = convId
    try {
      const msgs = await getMessages(convId, 100)
      messages.value = msgs
    } catch (e) {
      error.value = '加载消息失败'
    }
  }

  function reset() {
    conversationId.value = null
    messages.value = []
    streamingContent.value = ''
    streamingToolCalls.value = []
    isStreaming.value = false
    abortController.value = null
    error.value = null
  }

  return {
    conversationId,
    messages,
    streamingContent,
    streamingToolCalls,
    isStreaming,
    error,
    hasActiveStream,
    sendMessage,
    stopStreaming,
    loadMessages,
    reset,
  }
})