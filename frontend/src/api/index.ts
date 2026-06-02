/**
 * OmniAgent API 调用层
 * 所有前端 HTTP 请求必须通过此文件的方法发送
 * 禁止在组件中直接调 axios
 */
import axios, { type AxiosInstance } from 'axios'
import type {
  ChatRequest, ChatResponse,
  Conversation, ConversationCreate,
  Message,
  ToolDefinition, ToolInvokeRequest, ToolInvokeResponse,
  Skill, SkillCreate,
  LongMemoryItem, LongMemoryCreate, LongMemorySearch,
  LLMConfig, LLMConfigPayload, ModelInfo, TestResult,
  MCPServer, MCPServerAdd, MCPPreset,
  AgentTemplate, AgentTemplateCreate, AgentTemplateUpdate,
  CronTaskCreate, IntervalTaskCreate, OnceTaskCreate, SchedulerAgent,
  CoordinatorRunRequest, CoordinatorRunResponse, CoordinatorTask,
  RAGQueryRequest, RAGQueryResponse, RAGIngestRequest,
  ImageGenRequest, PPTRequest, WordRequest, ExcelRequest,
  ResearchRequest, CompareRequest, FactCheckRequest, SummaryRequest,
  MultimodalResult,
} from '../types'

// ── Axios 实例 ──────────────────────────────────────────────
const BASE_URL = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

const api: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 300000, // 5分钟，长任务需要
  headers: { 'Content-Type': 'application/json' },
})

// ── Chat ────────────────────────────────────────────────────

/** 同步对话 */
export async function chat(req: ChatRequest): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>('/chat', req)
  return data
}

/** SSE 流式对话 — 返回 ReadableStream */
export function chatStream(req: ChatRequest): Promise<Response> {
  return fetch(`${BASE_URL}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
}

/** 中止对话 */
export async function abortChat(sessionKey: string, runId?: string) {
  const { data } = await api.post('/chat/abort', { sessionKey, runId })
  return data
}

/** 清除会话短期记忆 */
export async function clearSession(convId: string) {
  const { data } = await api.delete(`/chat/session/${convId}`)
  return data
}

// ── Conversations ───────────────────────────────────────────

export async function listConversations(): Promise<Conversation[]> {
  const { data } = await api.get<Conversation[]>('/conversations')
  return data
}

export async function createConversation(body?: ConversationCreate): Promise<Conversation> {
  const { data } = await api.post<Conversation>('/conversations', body || {})
  return data
}

export async function getConversation(convId: string): Promise<Conversation> {
  const { data } = await api.get<Conversation>(`/conversations/${convId}`)
  return data
}

export async function deleteConversation(convId: string) {
  const { data } = await api.delete(`/conversations/${convId}`)
  return data
}

// ── Memory ──────────────────────────────────────────────────

export async function getMemoryStats() {
  const { data } = await api.get('/memory/stats')
  return data
}

export async function getMessages(convId: string | number, limit = 50): Promise<Message[]> {
  const { data } = await api.get<Message[]>(`/memory/conversations/${convId}/messages`, {
    params: { limit },
  })
  return data
}

export async function listLongMemories(category?: string, limit = 100): Promise<LongMemoryItem[]> {
  const { data } = await api.get<LongMemoryItem[]>('/memory/long/', {
    params: { category, limit },
  })
  return data
}

export async function addLongMemory(body: LongMemoryCreate) {
  const { data } = await api.post('/memory/long/', body)
  return data
}

export async function searchLongMemory(body: LongMemorySearch): Promise<LongMemoryItem[]> {
  const { data } = await api.post<LongMemoryItem[]>('/memory/long/search', body)
  return data
}

export async function deleteLongMemory(memId: string) {
  const { data } = await api.delete(`/memory/long/${memId}`)
  return data
}

export async function getLongMemoryStats() {
  const { data } = await api.get('/memory/long/stats')
  return data
}

// ── Tools ───────────────────────────────────────────────────

export async function listTools(category?: string): Promise<{ tools: ToolDefinition[] }> {
  const { data } = await api.get('/tools', { params: category ? { category } : {} })
  return data
}

export async function listToolCategories(): Promise<{ categories: Record<string, ToolDefinition[]> }> {
  const { data } = await api.get('/tools/categories')
  return data
}

export async function invokeTool(body: ToolInvokeRequest): Promise<ToolInvokeResponse> {
  const { data } = await api.post<ToolInvokeResponse>('/tools/invoke', body)
  return data
}

// ── Skills ──────────────────────────────────────────────────

export async function listSkills(): Promise<Skill[]> {
  const { data } = await api.get<Skill[]>('/skills')
  return data
}

export async function createSkill(body: SkillCreate): Promise<Skill> {
  const { data } = await api.post<Skill>('/skills', body)
  return data
}

export async function getSkill(skillId: number): Promise<Skill> {
  const { data } = await api.get<Skill>(`/skills/${skillId}`)
  return data
}

export async function deleteSkill(skillId: number) {
  const { data } = await api.delete(`/skills/${skillId}`)
  return data
}

export async function loadSkillsDirectory() {
  const { data } = await api.post('/skills/load-directory')
  return data
}

// ── Config ──────────────────────────────────────────────────

export async function getConfig(): Promise<LLMConfig> {
  const { data } = await api.get<LLMConfig>('/config')
  return data
}

export async function updateConfig(body: LLMConfigPayload) {
  const { data } = await api.post('/config', body)
  return data
}

export async function testConnection(): Promise<TestResult> {
  const { data } = await api.get<TestResult>('/config/test')
  return data
}

export async function listModels(): Promise<{ provider: string; models: ModelInfo[] }> {
  const { data } = await api.get('/config/models')
  return data
}

// ── Search Config ───────────────────────────────────────────

export async function getSearchStatus() {
  const { data } = await api.get('/search-config/status')
  return data
}

export async function setExaKey(key: string) {
  const { data } = await api.post('/search-config/exa-key', { key })
  return data
}

export async function getExaKey() {
  const { data } = await api.get('/search-config/exa-key')
  return data
}

export async function testSearch() {
  const { data } = await api.post('/search-config/test')
  return data
}

// ── Agent Templates ─────────────────────────────────────────

export async function listAgents(): Promise<{ agents: AgentTemplate[] }> {
  const { data } = await api.get('/agents/')
  return data
}

export async function getAgent(name: string): Promise<AgentTemplate> {
  const { data } = await api.get<AgentTemplate>(`/agents/${name}`)
  return data
}

export async function createAgent(body: AgentTemplateCreate) {
  const { data } = await api.post('/agents/', body)
  return data
}

export async function updateAgent(id: string, body: AgentTemplateUpdate) {
  const { data } = await api.put(`/agents/${id}`, body)
  return data
}

export async function deleteAgent(id: string) {
  const { data } = await api.delete(`/agents/${id}`)
  return data
}

// ── Coordinator ─────────────────────────────────────────────

export async function runCoordinator(req: CoordinatorRunRequest): Promise<CoordinatorRunResponse> {
  const { data } = await api.post<CoordinatorRunResponse>('/coordinator/run', req)
  return data
}

export async function listCoordinatorTasks() {
  const { data } = await api.get('/coordinator/tasks')
  return data
}

export async function getCoordinatorTask(taskId: string): Promise<CoordinatorTask> {
  const { data } = await api.get<CoordinatorTask>(`/coordinator/${taskId}`)
  return data
}

// ── Scheduler ───────────────────────────────────────────────

export async function listSchedulerTasks() {
  const { data } = await api.get('/scheduler/tasks')
  return data
}

export async function createCronTask(body: CronTaskCreate) {
  const { data } = await api.post('/scheduler/tasks/cron', body)
  return data
}

export async function createIntervalTask(body: IntervalTaskCreate) {
  const { data } = await api.post('/scheduler/tasks/interval', body)
  return data
}

export async function createOnceTask(body: OnceTaskCreate) {
  const { data } = await api.post('/scheduler/tasks/once', body)
  return data
}

export async function deleteSchedulerTask(taskId: string) {
  const { data } = await api.delete(`/scheduler/tasks/${taskId}`)
  return data
}

export async function runTaskNow(taskId: string) {
  const { data } = await api.post(`/scheduler/tasks/${taskId}/run`)
  return data
}

export async function pauseTask(taskId: string) {
  const { data } = await api.post(`/scheduler/tasks/${taskId}/pause`)
  return data
}

export async function resumeTask(taskId: string) {
  const { data } = await api.post(`/scheduler/tasks/${taskId}/resume`)
  return data
}

// ── Scheduler Agents ────────────────────────────────────────

export async function listSchedulerAgents(): Promise<{ workers: SchedulerAgent[] }> {
  const { data } = await api.get('/scheduler/agents')
  return data
}

export async function spawnAgent(description: string, model?: string) {
  const { data } = await api.post('/scheduler/agents', { description, model })
  return data
}

export async function assignTask(workerId: string, description: string, priority = 0) {
  const { data } = await api.post('/scheduler/agents/tasks', { worker_id: workerId, description, priority })
  return data
}

export async function getAgentTask(taskId: string) {
  const { data } = await api.get(`/scheduler/agents/tasks/${taskId}`)
  return data
}

export async function getMessagesHistory(limit = 100) {
  const { data } = await api.get('/scheduler/messages', { params: { limit } })
  return data
}

// ── MCP ─────────────────────────────────────────────────────

export async function listMCPServers(): Promise<{ servers: MCPServer[]; config: MCPServer[] }> {
  const { data } = await api.get('/mcp/servers')
  return data
}

export async function addMCPServer(body: MCPServerAdd) {
  const { data } = await api.post('/mcp/servers', body)
  return data
}

export async function updateMCPServer(name: string, body: Partial<MCPServerAdd>) {
  const { data } = await api.patch(`/mcp/servers/${name}`, body)
  return data
}

export async function removeMCPServer(name: string) {
  const { data } = await api.delete(`/mcp/servers/${name}`)
  return data
}

export async function testMCPServer(body: MCPServerAdd) {
  const { data } = await api.post('/mcp/servers/test', body)
  return data
}

export async function listMCPTools() {
  const { data } = await api.get('/mcp/tools')
  return data
}

export async function listMCPPresets(): Promise<{ presets: MCPPreset[] }> {
  const { data } = await api.get('/mcp/presets')
  return data
}

export async function getMCPPreset(name: string): Promise<MCPPreset> {
  const { data } = await api.get<MCPPreset>(`/mcp/presets/${name}`)
  return data
}

export async function installMCPPreset(name: string, env: Record<string, string> = {}) {
  const { data } = await api.post(`/mcp/presets/${name}`, { env })
  return data
}

// ── RAG ─────────────────────────────────────────────────────

export async function ragQuery(req: RAGQueryRequest): Promise<RAGQueryResponse> {
  const { data } = await api.post<RAGQueryResponse>('/rag/query', req)
  return data
}

export async function ragIngest(req: RAGIngestRequest) {
  const { data } = await api.post('/rag/ingest', req)
  return data
}

export async function ragStats() {
  const { data } = await api.get('/rag/stats')
  return data
}

// ── Multimodal ──────────────────────────────────────────────

export async function listCapabilities() {
  const { data } = await api.get('/multimodal/capabilities')
  return data
}

export async function generateImage(req: ImageGenRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/image/generate', req)
  return data
}

export async function generatePPT(req: PPTRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/document/ppt', req)
  return data
}

export async function generateWord(req: WordRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/document/word', req)
  return data
}

export async function generateExcel(req: ExcelRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/document/excel', req)
  return data
}

export async function deepResearch(req: ResearchRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/research/deep', req)
  return data
}

export async function compareAnalysis(req: CompareRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/research/compare', req)
  return data
}

export async function factCheck(req: FactCheckRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/research/fact-check', req)
  return data
}

export async function multimodalCoordinate(req: { request: string; task_types?: string[]; params?: Record<string, unknown> }): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/coordinate', req)
  return data
}

export async function summarizeContent(req: SummaryRequest): Promise<MultimodalResult> {
  const { data } = await api.post<MultimodalResult>('/multimodal/summary', req)
  return data
}
