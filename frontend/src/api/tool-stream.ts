/**
 * 工具调用流管理 - 实时展示工具执行状态
 */

export interface ToolCall {
  id: string
  name: string
  args?: Record<string, unknown>
  result?: string
  error?: string
  status: 'pending' | 'running' | 'done' | 'error'
  duration_ms?: number
  startedAt: number
  updatedAt: number
}

export interface ToolStreamEntry {
  toolCallId: string
  runId: string
  name: string
  args?: unknown
  output?: string
  phase?: 'start' | 'update' | 'result'
  startedAt: number
  updatedAt: number
}

const TOOL_STREAM_LIMIT = 50

export function createToolStreamManager() {
  const toolStreamById = new Map<string, ToolStreamEntry>()
  const toolStreamOrder: string[] = []

  return {
    toolStreamById,
    toolStreamOrder,

    addToolCall(entry: ToolStreamEntry) {
      toolStreamById.set(entry.toolCallId, entry)
      toolStreamOrder.push(entry.toolCallId)
      this.trim()
    },

    updateToolCall(toolCallId: string, updates: Partial<ToolStreamEntry>) {
      const entry = toolStreamById.get(toolCallId)
      if (entry) {
        Object.assign(entry, updates, { updatedAt: Date.now() })
      }
    },

    getToolCalls(): ToolStreamEntry[] {
      return toolStreamOrder.map((id) => toolStreamById.get(id)!).filter(Boolean)
    },

    getToolCall(id: string): ToolStreamEntry | undefined {
      return toolStreamById.get(id)
    },

    trim() {
      if (toolStreamOrder.length <= TOOL_STREAM_LIMIT) return
      const overflow = toolStreamOrder.length - TOOL_STREAM_LIMIT
      const removed = toolStreamOrder.splice(0, overflow)
      for (const id of removed) {
        toolStreamById.delete(id)
      }
    },

    reset() {
      toolStreamById.clear()
      toolStreamOrder.length = 0
    },
  }
}

// 工具输出格式化
export function formatToolOutput(value: unknown): string | null {
  if (value === null || value === undefined) return null
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (typeof value === 'string') return value

  // 尝试解析 content 数组
  if (typeof value === 'object' && 'content' in value && Array.isArray((value as any).content)) {
    const texts = (value as any).content
      .filter((item: any) => item?.type === 'text' && typeof item.text === 'string')
      .map((item: any) => item.text)
    if (texts.length > 0) return texts.join('\n')
  }

  // 尝试解析 text 字段
  if (typeof value === 'object' && 'text' in value) {
    return String((value as any).text)
  }

  // JSON 序列化
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

// 工具调用卡片转换为统一格式
export function toToolCall(entry: ToolStreamEntry): ToolCall {
  const isDone = entry.phase === 'result' || (entry.output && entry.output.length > 0)
  return {
    id: entry.toolCallId,
    name: entry.name,
    args: entry.args as Record<string, unknown> | undefined,
    result: entry.output,
    status: isDone ? 'done' : 'running',
    duration_ms: entry.updatedAt - entry.startedAt,
    startedAt: entry.startedAt,
    updatedAt: entry.updatedAt,
  }
}
