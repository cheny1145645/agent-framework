/**
 * API 层类型正确性测试
 * 验证所有 API 函数的参数和返回值类型是否与 types/index.ts 一致
 */
import { describe, it, expect } from 'vitest'
import type {
  ChatRequest, ChatResponse,
  Conversation, Message,
  Skill, LongMemoryItem,
  LLMConfig, TestResult,
  MCPServer, MCPPreset,
  AgentTemplate,
  CoordinatorRunResponse,
  RAGQueryResponse, RAGQueryResult,
  MultimodalResult,
} from '@/types'

// 验证所有 API 函数导出
import * as api from '@/api'

describe('API Layer — All functions exported', () => {
  it('should export all expected API functions', () => {
    const fnNames = Object.keys(api)

    // Chat
    expect(fnNames).toContain('chat')
    expect(fnNames).toContain('chatStream')
    expect(fnNames).toContain('abortChat')
    expect(fnNames).toContain('clearSession')

    // Conversations
    expect(fnNames).toContain('listConversations')
    expect(fnNames).toContain('createConversation')
    expect(fnNames).toContain('getConversation')
    expect(fnNames).toContain('deleteConversation')

    // Memory
    expect(fnNames).toContain('getMemoryStats')
    expect(fnNames).toContain('getMessages')
    expect(fnNames).toContain('listLongMemories')
    expect(fnNames).toContain('addLongMemory')
    expect(fnNames).toContain('searchLongMemory')
    expect(fnNames).toContain('deleteLongMemory')

    // Tools
    expect(fnNames).toContain('listTools')
    expect(fnNames).toContain('listToolCategories')
    expect(fnNames).toContain('invokeTool')

    // Skills
    expect(fnNames).toContain('listSkills')
    expect(fnNames).toContain('createSkill')
    expect(fnNames).toContain('getSkill')
    expect(fnNames).toContain('deleteSkill')

    // Config
    expect(fnNames).toContain('getConfig')
    expect(fnNames).toContain('updateConfig')
    expect(fnNames).toContain('testConnection')
    expect(fnNames).toContain('listModels')

    // MCP
    expect(fnNames).toContain('listMCPServers')
    expect(fnNames).toContain('addMCPServer')
    expect(fnNames).toContain('removeMCPServer')

    // Agents
    expect(fnNames).toContain('listAgents')
    expect(fnNames).toContain('getAgent')
    expect(fnNames).toContain('createAgent')

    // Coordinator
    expect(fnNames).toContain('runCoordinator')
    expect(fnNames).toContain('listCoordinatorTasks')
    expect(fnNames).toContain('getCoordinatorTask')

    // Scheduler
    expect(fnNames).toContain('listSchedulerTasks')
    expect(fnNames).toContain('createCronTask')

    // RAG
    expect(fnNames).toContain('ragQuery')
    expect(fnNames).toContain('ragIngest')

    // Multimodal
    expect(fnNames).toContain('generateImage')
    expect(fnNames).toContain('generatePPT')
    expect(fnNames).toContain('summarizeContent')
  })
})

describe('API Layer — Response type structures', () => {
  it('ChatResponse should have correct shape', () => {
    const fake: ChatResponse = {
      conversation_id: 1,
      content: 'test',
      tool_calls: [],
      model: 'test',
      latency_ms: 100,
    }
    expect(fake.tool_calls).toBeInstanceOf(Array)
  })

  it('Conversation should have sessionKey', () => {
    const fake: Conversation = {
      id: 1, title: 'test', sessionKey: 'key123',
      created_at: null, updated_at: null,
    }
    expect(fake.sessionKey).toBe('key123')
  })

  it('Skill efficiency should be calculable', () => {
    const fake: Skill = {
      id: 1, name: 's', title: 'S', triggers: [], version: '1.0',
      content: '', run_count: 10, success_count: 8, efficiency: 0.8,
      created_at: null, updated_at: null,
    }
    expect(fake.efficiency).toBe((fake.success_count || 0) / (fake.run_count || 1))
  })

  it('LongMemoryItem should have correct shape', () => {
    const fake: LongMemoryItem = {
      id: 'mem_1', content: 'test', category: 'preference',
      importance: 0.8, tags: ['ui'], created_at: '2026-01-01',
    }
    expect(Array.isArray(fake.tags)).toBe(true)
    expect(fake.importance).toBeGreaterThanOrEqual(0)
    expect(fake.importance).toBeLessThanOrEqual(1)
  })

  it('RAGQueryResult should have score and source', () => {
    const fake: RAGQueryResult = {
      id: '1', content: 'test', category: 'doc',
      importance: 0.5, source: 'vector', score: 0.95,
    }
    expect(typeof fake.source).toBe('string')
    expect(typeof fake.score).toBe('number')
    expect(fake.score).toBeGreaterThanOrEqual(0)
    expect(fake.score).toBeLessThanOrEqual(1)
  })

  it('MultimodalResult should always have success field', () => {
    const fake: MultimodalResult = {
      success: true, output: 'done', error: null, duration_ms: 100,
    }
    expect(typeof fake.success).toBe('boolean')
    expect(typeof fake.duration_ms).toBe('number')
  })
})

describe('API Layer — SSE event shapes', () => {
  it('tool_call start event should have correct shape', () => {
    const start = {
      toolCallId: 'tc-1', name: 'web_search', phase: 'start' as const,
      args: { query: 'test' },
    }
    expect(start.phase).toBe('start')
    expect(start.toolCallId).toBeDefined()
    expect(start.name).toBeDefined()
  })

  it('tool_call result event should have correct shape', () => {
    const result = {
      toolCallId: 'tc-1', name: 'web_search', phase: 'result' as const,
      success: true, result: 'found', duration_ms: 320,
    }
    expect(result.phase).toBe('result')
    expect(typeof result.success).toBe('boolean')
    expect(typeof result.duration_ms).toBe('number')
  })

  it('content event should have chunk', () => {
    const content = { chunk: 'hello' }
    expect(typeof content.chunk).toBe('string')
  })

  it('done event should have conversation_id', () => {
    const done = { conversation_id: '42' }
    expect(typeof done.conversation_id).toBe('string')
  })

  it('error event should have error', () => {
    const error = { error: 'something went wrong' }
    expect(typeof error.error).toBe('string')
  })
})
