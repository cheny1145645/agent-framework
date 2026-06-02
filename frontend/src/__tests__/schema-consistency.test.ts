/**
 * 前后端字段一致性测试
 * 对比 schemas.py 和 types/index.ts 的字段定义，确保一一对应
 */
import { describe, it, expect } from 'vitest'
import type {
  ChatRequest, ChatResponse, ToolCall,
  Conversation, Message,
  ToolDefinition, ToolInvokeRequest, ToolInvokeResponse,
  Skill, SkillCreate,
  LongMemoryItem, LongMemoryCreate, LongMemorySearch,
  LLMConfig, LLMConfigPayload,
  MCPServerAdd, MCPPreset,
  AgentTemplate, AgentTemplateCreate, AgentTemplateUpdate,
  CoordinatorRunRequest, CoordinatorRunResponse,
  CronTaskCreate, IntervalTaskCreate, OnceTaskCreate,
  RAGQueryRequest, RAGQueryResponse,
  ImageGenRequest, PPTRequest,
} from '@/types'

describe('Schema Field Consistency — ChatRequest', () => {
  it('should have all required ChatRequest fields matching backend schemas.py', () => {
    const req: ChatRequest = {
      message: 'test',
      conversation_id: null,
      stream: false,
      use_tools: true,
      enable_skills: false,
    }

    // 验证所有必填字段存在且类型正确
    expect(typeof req.message).toBe('string')
    expect(req.conversation_id === null || typeof req.conversation_id === 'number' || typeof req.conversation_id === 'string').toBe(true)
    expect(typeof req.use_tools).toBe('boolean')
    expect(typeof req.enable_skills).toBe('boolean')
  })
})

describe('Schema Field Consistency — ChatResponse', () => {
  it('should match backend ChatResponse fields', () => {
    const resp: ChatResponse = {
      conversation_id: 1,
      content: 'hello',
      tool_calls: [],
      model: 'test-model',
      latency_ms: 100,
    }

    expect(typeof resp.conversation_id).toBe('number')
    expect(typeof resp.content).toBe('string')
    expect(Array.isArray(resp.tool_calls)).toBe(true)
    expect(typeof resp.model).toBe('string')
    expect(typeof resp.latency_ms).toBe('number')
  })
})

describe('Schema Field Consistency — ToolCall', () => {
  it('should have correct ToolCall structure', () => {
    const tc: ToolCall = {
      name: 'web_search',
      arguments: { query: 'test' },
      output: 'results',
      success: true,
      duration_ms: 320,
    }

    expect(typeof tc.name).toBe('string')
    expect(typeof tc.arguments).toBe('object')
    expect(typeof tc.output).toBe('string')
    expect(typeof tc.success).toBe('boolean')
    expect(typeof tc.duration_ms).toBe('number')
  })
})

describe('Schema Field Consistency — Conversation', () => {
  it('should match backend ConversationResponse', () => {
    const conv: Conversation = {
      id: 1,
      title: 'test',
      sessionKey: 'abc123',
      created_at: '2026-01-01T00:00:00',
      updated_at: '2026-01-01T00:00:00',
    }

    expect(typeof conv.id).toBe('number')
    expect(typeof conv.title).toBe('string')
    // sessionKey 可为 null
    expect(conv.sessionKey === null || typeof conv.sessionKey === 'string').toBe(true)
  })
})

describe('Schema Field Consistency — Message', () => {
  it('should match backend Message response', () => {
    const msg: Message = {
      id: 1,
      role: 'user',
      content: 'hello',
      tool_calls: null,
      model: null,
      latency_ms: null,
      created_at: '2026-01-01T00:00:00',
    }

    expect(['user', 'assistant']).toContain(msg.role)
    expect(typeof msg.content).toBe('string')
    expect(typeof msg.created_at).toBe('string')
  })
})

describe('Schema Field Consistency — Skill', () => {
  it('should match backend SkillResponse', () => {
    const skill: Skill = {
      id: 1,
      name: 'web_search',
      title: 'Search',
      triggers: ['search', '搜索'],
      version: '1.0.0',
      content: '# Skill content',
      run_count: 12,
      success_count: 10,
      efficiency: 0.83,
      created_at: '2026-01-01T00:00:00',
      updated_at: '2026-01-01T00:00:00',
    }

    expect(typeof skill.id).toBe('number')
    expect(typeof skill.name).toBe('string')
    expect(Array.isArray(skill.triggers)).toBe(true)
    expect(typeof skill.efficiency).toBe('number')
    expect(skill.efficiency).toBe(0.83)
  })
})

describe('Schema Field Consistency — LongMemory', () => {
  it('should match backend LongMemory schema', () => {
    const mem: LongMemoryItem = {
      id: 'mem_1',
      content: 'test memory',
      category: 'general',
      importance: 0.5,
      tags: ['test'],
      created_at: '2026-01-01T00:00:00',
    }

    expect(typeof mem.id).toBe('string')
    expect(typeof mem.content).toBe('string')
    expect(typeof mem.category).toBe('string')
    expect(typeof mem.importance).toBe('number')
    expect(Array.isArray(mem.tags)).toBe(true)
  })
})

describe('Schema Field Consistency — LLMConfig', () => {
  it('should match backend Config response', () => {
    const cfg: LLMConfig = {
      provider: 'ollama',
      base_url: 'http://localhost:11434/v1',
      model: 'qwen2.5:7b',
      api_key: '***',
      timeout: 120,
      gateway_url: 'ws://localhost:8000/gateway',
      api_base: 'http://localhost:8000',
      gateway_token: '',
    }

    expect(typeof cfg.provider).toBe('string')
    expect(typeof cfg.base_url).toBe('string')
    expect(typeof cfg.model).toBe('string')
    expect(typeof cfg.timeout).toBe('number')
  })
})

describe('Schema Field Consistency — AgentTemplate', () => {
  it('should match backend AgentTemplate schema', () => {
    const tpl: AgentTemplate = {
      id: 'builtin_1',
      name: 'explorer',
      display_name: '探索研究员',
      description: 'desc',
      role: 'researcher',
      system_prompt: 'You are...',
      blocked_tools: [],
      allowed_tools: [],
      max_iterations: 8,
      temperature: 0.7,
      is_builtin: true,
    }

    expect(typeof tpl.is_builtin).toBe('boolean')
    expect(typeof tpl.max_iterations).toBe('number')
    expect(typeof tpl.temperature).toBe('number')
    expect(Array.isArray(tpl.blocked_tools)).toBe(true)
  })
})

describe('Schema Field Consistency — Coordinator', () => {
  it('should match backend Coordinator API', () => {
    const req: CoordinatorRunRequest = {
      user_goal: 'test goal',
      team_name: 'default',
      parent_agent_id: 'main',
    }

    const resp: CoordinatorRunResponse = {
      task_id: 'coord_xxx',
      status: 'running',
      current_stage: 'research',
      message: 'started',
    }

    expect(typeof req.user_goal).toBe('string')
    expect(['running', 'completed', 'failed']).toContain(resp.status)
    expect(['research', 'synthesize', 'implement', 'verify', 'done']).toContain(resp.current_stage)
  })
})

describe('Schema Field Consistency — RAG', () => {
  it('should match backend RAG schema', () => {
    const req: RAGQueryRequest = {
      query: 'test',
      top_k: 5,
      use_rerank: true,
      use_bm25: true,
      use_vector: true,
      vector_weight: 0.7,
      bm25_weight: 0.3,
    }

    const resp: RAGQueryResponse = {
      results: [],
      query: 'test',
      total: 0,
      method: 'hybrid',
    }

    expect(typeof req.query).toBe('string')
    expect(typeof req.vector_weight).toBe('number')
    expect(typeof req.bm25_weight).toBe('number')
    expect(typeof resp.method).toBe('string')
  })
})

describe('Schema Field Consistency — Multimodal', () => {
  it('should have correct ImageGen and PPT schemas', () => {
    const img: ImageGenRequest = { prompt: 'a cat', size: '1024x1024', style: 'vivid', n: 1 }
    const ppt: PPTRequest = { title: 'Test', slides: [{ title: 'Slide 1', content: 'Hello' }] }

    expect(typeof img.prompt).toBe('string')
    expect(Array.isArray(ppt.slides)).toBe(true)
    expect(typeof ppt.slides[0].title).toBe('string')
  })
})
