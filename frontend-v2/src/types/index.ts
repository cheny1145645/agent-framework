/**
 * OmniAgent 前后端共享类型定义
 * 【唯一真理之源】后端 schemas.py 的 TypeScript 镜像
 * 前后端必须从此文件引用字段名，禁止凭空编造
 */

// ======================== Chat ========================

export interface ChatRequest {
  message: string
  conversation_id?: number | string | null
  stream?: boolean
  use_tools?: boolean
  enable_skills?: boolean
}

export interface ToolCall {
  name: string
  arguments: Record<string, unknown>
  output: string
  success: boolean
  duration_ms: number
}

export interface ChatResponse {
  conversation_id: number
  content: string
  tool_calls: ToolCall[]
  model: string
  latency_ms: number
  skill_hint?: string | null
}

// ======================== SSE Events ========================

export type SSEEventType =
  | 'conversation'
  | 'skill_hint'
  | 'long_memory'
  | 'tool_call'
  | 'content'
  | 'skill_created'
  | 'done'
  | 'aborted'
  | 'error'

export interface SSEConversationEvent {
  id: string
}

export interface SSEContextEvent {
  context: string
}

export interface SSEToolCallEvent {
  toolCallId: string
  name: string
  phase: 'start' | 'result'
  args?: Record<string, unknown>
  result?: string
  success?: boolean
  error?: string
  duration_ms?: number
}

export interface SSEContentEvent {
  chunk: string
}

export interface SSESkillCreatedEvent {
  skill: string
}

export interface SSEDoneEvent {
  conversation_id: string
}

export interface SSEErrorEvent {
  error: string
}

export interface SSEAbortedEvent {
  reason: string
}

// ======================== Conversation ========================

export interface ConversationCreate {
  title?: string | null
}

export interface Conversation {
  id: number
  title: string
  sessionKey: string | null
  created_at: string | null
  updated_at: string | null
}

// ======================== Message ========================

export interface Message {
  id: number
  role: 'user' | 'assistant'
  content: string
  tool_calls: ToolCall[] | null
  model: string | null
  latency_ms: number | null
  created_at: string
}

// ======================== Tool ========================

export interface ToolDefinition {
  name: string
  description: string
  parameters: Record<string, unknown>
}

export interface ToolInvokeRequest {
  name: string
  arguments: Record<string, unknown>
}

export interface ToolInvokeResponse {
  name: string
  arguments: Record<string, unknown>
  success: boolean
  output: string
  error: string | null
  duration_ms: number
}

// ======================== Skill ========================

export interface SkillCreate {
  name: string
  title?: string
  triggers?: string[]
  content: string
  version?: string
}

export interface Skill {
  id: number
  name: string
  title: string
  triggers: string[]
  version: string
  content: string
  run_count: number
  success_count: number
  efficiency: number
  created_at: string | null
  updated_at: string | null
}

// ======================== Memory ========================

export interface LongMemoryItem {
  id: string
  content: string
  category: string
  importance: number
  tags: string[]
  created_at: string
}

export interface LongMemoryCreate {
  content: string
  category?: string
  importance?: number
  tags?: string[]
}

export interface LongMemorySearch {
  query: string
  top_k?: number
  category?: string | null
}

// ======================== Config ========================

export interface LLMConfig {
  provider: string
  base_url: string
  model: string
  api_key: string
  timeout: number
  gateway_url: string
  api_base: string
  gateway_token: string
}

export interface LLMConfigPayload {
  provider?: string
  base_url?: string
  model?: string
  api_key?: string
  timeout?: number
}

export interface ModelInfo {
  id: string
  name: string
}

export interface TestResult {
  ok: boolean
  message: string
}

// ======================== MCP ========================

export interface MCPServerAdd {
  name: string
  command: string
  args?: string[]
  env?: Record<string, string> | null
}

export interface MCPServer {
  name: string
  command: string
  args: string[]
  env?: Record<string, string> | null
  status?: 'connected' | 'disconnected'
}

export interface MCPPreset {
  name: string
  display_name: string
  description: string
  requires_api_key: boolean
  api_key_hint?: string
  is_installed: boolean
  install_command: string
  env_fields: string[]
}

// ======================== Agent Template ========================

export interface AgentTemplate {
  id: string
  name: string
  display_name: string
  description: string
  role: string
  system_prompt: string
  blocked_tools: string[]
  allowed_tools: string[]
  max_iterations: number
  temperature: number
  is_builtin: boolean
}

export interface AgentTemplateCreate {
  name: string
  display_name: string
  description: string
  role: string
  system_prompt: string
  blocked_tools?: string[]
  allowed_tools?: string[]
  max_iterations?: number
  temperature?: number
}

export interface AgentTemplateUpdate {
  display_name?: string
  description?: string
  system_prompt?: string
  blocked_tools?: string[]
  allowed_tools?: string[]
  max_iterations?: number
  temperature?: number
}

// ======================== Coordinator ========================

export interface CoordinatorRunRequest {
  user_goal: string
  team_name?: string
  parent_agent_id?: string
}

export interface CoordinatorRunResponse {
  task_id: string
  status: 'running' | 'completed' | 'failed'
  current_stage: 'research' | 'synthesize' | 'implement' | 'verify' | 'done'
  message: string
}

export interface CoordinatorTask {
  id: string
  status: string
  current_stage: string
  user_goal: string
  stage_results: StageResult[]
  final_output: string
  created_at: string
}

export interface StageResult {
  stage: string
  agent_id: string
  success: boolean
  summary: string
  error: string | null
  started_at: string
  completed_at: string
}

// ======================== Scheduler ========================

export interface CronTaskCreate {
  name: string
  description?: string
  cron_expr: string
  action_type?: string
  action_config?: Record<string, unknown>
}

export interface IntervalTaskCreate {
  name: string
  description?: string
  interval_seconds: number
  action_type?: string
  action_config?: Record<string, unknown>
}

export interface OnceTaskCreate {
  name: string
  description?: string
  run_at: string // ISO 8601
  action_type?: string
  action_config?: Record<string, unknown>
}

export interface SchedulerAgent {
  worker_id: string
  status: string
  description?: string
  model?: string
}

// ======================== RAG ========================

export interface RAGQueryRequest {
  query: string
  top_k?: number
  use_rerank?: boolean
  use_bm25?: boolean
  use_vector?: boolean
  vector_weight?: number
  bm25_weight?: number
}

export interface RAGQueryResult {
  id: string
  content: string
  category: string
  importance: number
  source: string
  score: number
}

export interface RAGQueryResponse {
  results: RAGQueryResult[]
  query: string
  total: number
  method: string
}

export interface RAGIngestRequest {
  content: string
  category?: string
  importance?: number
  tags?: string[]
}

// ======================== Multimodal ========================

export interface ImageGenRequest {
  prompt: string
  size?: string
  style?: string
  n?: number
  output_dir?: string | null
}

export interface PPTRequest {
  title: string
  subtitle?: string | null
  slides: { title: string; content: string }[]
  theme?: string
  output_path?: string | null
}

export interface WordRequest {
  title: string
  content: string
  author?: string | null
  output_path?: string | null
}

export interface ExcelRequest {
  title: string
  headers: string[]
  rows: string[][]
  sheet_name?: string
  output_path?: string | null
}

export interface ResearchRequest {
  topic: string
  depth?: string
  angles?: string[] | null
  output_format?: string
  save_to_file?: string | null
}

export interface CompareRequest {
  subjects: string[]
  criteria: string[]
  output_format?: string
}

export interface FactCheckRequest {
  statement: string
  search_count?: number
}

export interface SummaryRequest {
  content: string
  max_points?: number
  format?: string
}

export interface MultimodalResult {
  success: boolean
  output: string
  error: string | null
  duration_ms: number
}
