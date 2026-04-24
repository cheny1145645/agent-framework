/**
 * Slash 命令系统
 * 支持本地命令和服务器端命令
 */

export interface SlashCommand {
  key: string
  title: string
  description: string
  executeLocal: boolean
  icon?: string
}

export interface ParsedSlashCommand {
  command: SlashCommand
  args: string
}

const LOCAL_COMMANDS: SlashCommand[] = [
  {
    key: 'new',
    title: '新对话',
    description: '创建新对话',
    executeLocal: true,
    icon: '➕',
  },
  {
    key: 'reset',
    title: '重置会话',
    description: '清除当前会话历史',
    executeLocal: true,
    icon: '🔄',
  },
  {
    key: 'clear',
    title: '清空消息',
    description: '清空当前对话的所有消息',
    executeLocal: true,
    icon: '🗑️',
  },
  {
    key: 'stop',
    title: '停止生成',
    description: '中止当前 AI 生成',
    executeLocal: true,
    icon: '⏹️',
  },
  {
    key: 'focus',
    title: '专注模式',
    description: '切换专注模式',
    executeLocal: true,
    icon: '🎯',
  },
  {
    key: 'model',
    title: '切换模型',
    description: '切换使用的 AI 模型',
    executeLocal: false,
    icon: '🤖',
  },
  {
    key: 'tools',
    title: '工具列表',
    description: '显示可用工具列表',
    executeLocal: true,
    icon: '🔧',
  },
  {
    key: 'export',
    title: '导出对话',
    description: '导出当前对话为 Markdown',
    executeLocal: true,
    icon: '📤',
  },
]

export function parseSlashCommand(input: string): ParsedSlashCommand | null {
  const trimmed = input.trim()
  if (!trimmed.startsWith('/')) {
    return null
  }

  const parts = trimmed.slice(1).split(/\s+/)
  const commandKey = parts[0].toLowerCase()
  const args = parts.slice(1).join(' ')

  const command = LOCAL_COMMANDS.find((c) => c.key === commandKey)
  if (!command) {
    return null
  }

  return { command, args }
}

export function getSlashCommands(): SlashCommand[] {
  return [...LOCAL_COMMANDS]
}

export function filterSlashCommands(query: string): SlashCommand[] {
  const q = query.toLowerCase()
  if (!q) return LOCAL_COMMANDS
  return LOCAL_COMMANDS.filter(
    (cmd) =>
      cmd.key.includes(q) ||
      cmd.title.includes(q) ||
      cmd.description.includes(q)
  )
}

export function isStopCommand(input: string): boolean {
  const normalized = input.trim().toLowerCase()
  return ['stop', 'esc', 'abort', '/stop', 'exit'].includes(normalized)
}

export function isNewChatCommand(input: string): boolean {
  const normalized = input.trim().toLowerCase()
  return ['/new', '/reset'].includes(normalized) ||
    normalized.startsWith('/new ') ||
    normalized.startsWith('/reset ')
}
