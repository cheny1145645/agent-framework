import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { Message, ToolCall, Conversation } from '@/types'
import * as api from '@/api'

export const useChatStore = defineStore('chat', () => {
  // ── State ──
  const conversations = ref<Conversation[]>([])
  const activeConvId = ref<number | null>(null)
  const messages = ref<Message[]>([])
  const isStreaming = ref(false)
  const streamingContent = ref('')
  const toolCallsInFlight = ref<Map<string, { name: string; args: Record<string, unknown>; status: 'running' | 'done'; result?: string; error?: string }>>(new Map())

  // ── Actions ──
  async function loadConversations() {
    conversations.value = await api.listConversations()
  }

  async function createConversation(title?: string): Promise<Conversation> {
    const conv = await api.createConversation({ title })
    conversations.value.unshift(conv)
    return conv
  }

  async function switchConversation(convId: number) {
    activeConvId.value = convId
    messages.value = await api.getMessages(convId)
  }

  async function deleteConversation(convId: number) {
    await api.deleteConversation(convId)
    conversations.value = conversations.value.filter(c => c.id !== convId)
    if (activeConvId.value === convId) {
      activeConvId.value = null
      messages.value = []
    }
  }

  /** 发送消息并处理 SSE 流 */
  async function sendMessage(text: string) {
    if (isStreaming.value) return

    // 确保有活跃会话
    let convId = activeConvId.value
    if (!convId) {
      const conv = await createConversation(text.slice(0, 30))
      convId = conv.id
      activeConvId.value = convId
    }

    // 添加用户消息到本地
    messages.value.push({
      id: Date.now(),
      role: 'user',
      content: text,
      tool_calls: null,
      model: null,
      latency_ms: null,
      created_at: new Date().toISOString(),
    })

    // 开始流式
    isStreaming.value = true
    streamingContent.value = ''
    toolCallsInFlight.value = new Map()

    const assistantMsg: Message = {
      id: Date.now() + 1,
      role: 'assistant',
      content: '',
      tool_calls: [],
      model: null,
      latency_ms: null,
      created_at: new Date().toISOString(),
    }
    messages.value.push(assistantMsg)

    try {
      const response = await api.chatStream({
        message: text,
        conversation_id: convId,
        stream: true,
        use_tools: true,
      })

      if (!response.ok) throw new Error(`HTTP ${response.status}`)

      const reader = response.body?.getReader()
      if (!reader) throw new Error('No response body')

      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (!line.trim()) continue
          if (!line.startsWith('data: ')) continue

          // 有的 SSE 格式是 "event: xxx\ndata: xxx"
          const dataStr = line.replace('data: ', '')
          try {
            const parsed = JSON.parse(dataStr)
            handleSSEEvent(parsed, assistantMsg, convId)
          } catch {
            // 可能是多行事件，忽略解析失败的行
          }
        }
      }
    } catch (e: any) {
      assistantMsg.content = `[错误] ${e.message}`
    } finally {
      isStreaming.value = false
      // 重新加载消息历史以获取持久化后的准确数据
      if (convId) {
        try {
          messages.value = await api.getMessages(convId)
        } catch { /* ignore */ }
      }
    }
  }

  function handleSSEEvent(event: any, assistantMsg: Message, convId: number) {
    // SSE 可能有两层嵌套：外层 {event, data} 或扁平直接传
    const etype = event.event || event.type
    const edata = event.data || event

    switch (etype) {
      case 'conversation':
        if (edata?.id) {
          activeConvId.value = Number(edata.id)
        }
        break

      case 'tool_call': {
        const tc = edata
        if (tc?.phase === 'start') {
          toolCallsInFlight.value.set(tc.toolCallId, {
            name: tc.name,
            args: tc.args || {},
            status: 'running',
          })
        } else if (tc?.phase === 'result') {
          const existing = toolCallsInFlight.value.get(tc.toolCallId)
          if (existing) {
            existing.status = 'done'
            existing.result = tc.result
            existing.error = tc.error
          }
          // 记录到 assistant 消息
          assistantMsg.tool_calls = assistantMsg.tool_calls || []
          assistantMsg.tool_calls.push({
            name: tc.name || existing?.name || '',
            arguments: existing?.args || {},
            output: tc.result || tc.error || '',
            success: tc.success ?? true,
            duration_ms: tc.duration_ms || 0,
          })
        }
        break
      }

      case 'content':
        if (edata?.chunk) {
          streamingContent.value += edata.chunk
          assistantMsg.content = streamingContent.value
        }
        break

      case 'done':
        // 完成
        break

      case 'error':
        assistantMsg.content = `[错误] ${edata?.error || '未知错误'}`
        break

      case 'aborted':
        assistantMsg.content += '\n\n[已中止]'
        break
    }
  }

  /** 中止当前对话 */
  async function abortChat() {
    const conv = conversations.value.find(c => c.id === activeConvId.value)
    if (conv?.sessionKey) {
      await api.abortChat(conv.sessionKey)
    }
    isStreaming.value = false
  }

  return {
    conversations,
    activeConvId,
    messages,
    isStreaming,
    streamingContent,
    toolCallsInFlight,
    loadConversations,
    createConversation,
    switchConversation,
    deleteConversation,
    sendMessage,
    abortChat,
  }
})
