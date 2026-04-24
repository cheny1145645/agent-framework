<template>
  <div class="page">
    <h1>设置</h1>

    <div class="settings-sections">
      <!-- Gateway / API 配置 -->
      <div class="settings-card">
        <h2>Gateway / API 配置</h2>

        <div class="form-row">
          <label>WebSocket 地址</label>
          <n-input v-model:value="form.gatewayUrl" placeholder="ws://localhost:8000/gateway" />
          <span class="hint">后端 Gateway WebSocket 服务地址，默认为本机</span>
        </div>

        <div class="form-row">
          <label>API Base 地址</label>
          <n-input v-model:value="form.apiBase" placeholder="http://localhost:8000" />
          <span class="hint">后端 HTTP API 基础地址</span>
        </div>

        <div class="form-row">
          <label>认证 Token</label>
          <n-input v-model:value="form.gatewayToken" type="password" placeholder="可选，留空则无认证" show-password-on="click" />
          <span class="hint">Gateway 连接认证令牌（可选）</span>
        </div>

        <div class="btn-row">
          <n-button type="primary" @click="saveGateway" :loading="savingGateway">
            保存连接配置
          </n-button>
          <n-button @click="testGateway" :loading="testingGateway">
            测试连接
          </n-button>
        </div>

        <div class="test-result" v-if="gatewayResult">
          <span :class="gatewayResult.ok ? 'ok' : 'fail'">
            {{ gatewayResult.ok ? '✓ ' : '✗ ' }} {{ gatewayResult.message }}
          </span>
        </div>
      </div>

      <!-- LLM 配置 -->
      <div class="settings-card">
        <h2>LLM 配置</h2>

        <!-- Provider 选择 -->
        <div class="form-row">
          <label>服务商</label>
          <n-radio-group v-model:value="form.provider" name="provider">
            <n-radio value="ollama">Ollama（本地模型）</n-radio>
            <n-radio value="ark">APi / 字节豆包（云端 DeepSeek 等）</n-radio>
          </n-radio-group>
        </div>

        <!-- Ollama 专用 -->
        <template v-if="form.provider === 'ollama'">
          <div class="form-row">
            <label>API 地址</label>
            <n-input v-model:value="form.base_url" placeholder="http://localhost:11434" />
          </div>
          <div class="form-row">
            <label>模型名称</label>
            <n-select
              v-model:value="form.model"
              :options="ollamaModels"
              placeholder="先点击「获取模型」拉取列表"
              filterable
              clearable
            />
            <n-button size="small" @click="loadModels" :loading="loadingModels" style="margin-top:6px">
              获取模型
            </n-button>
          </div>
        </template>

        <!-- APi / Ark 专用 -->
        <template v-else>
          <div class="form-row">
            <label>API Endpoint</label>
            <n-input v-model:value="form.base_url" placeholder="https://ark.cn-beijing.volces.com/api/v3" />
          </div>
          <div class="form-row">
            <label>模型</label>
            <n-select
              v-model:value="form.model"
              :options="arkModels"
              placeholder="选择或输入模型 ID"
              filterable
              clearable
            />
          </div>
          <div class="form-row">
            <label>API Key</label>
            <n-input
              v-model:value="form.api_key"
              type="password"
              placeholder="ark-xxxx-xxxx-xxxx"
              show-password-on="click"
            />
          </div>
        </template>

        <!-- 超时（通用） -->
        <div class="form-row">
          <label>超时时间（秒）</label>
          <n-input-number v-model:value="form.timeout" :min="10" :max="600" />
        </div>

        <!-- 操作按钮 -->
        <div class="btn-row">
          <n-button type="primary" @click="saveConfig" :loading="saving">
            保存配置
          </n-button>
          <n-button @click="testConnection" :loading="testing">
            测试连接
          </n-button>
        </div>

        <div class="test-result" v-if="testResult">
          <span :class="testResult.ok ? 'ok' : 'fail'">
            {{ testResult.ok ? '✓ ' : '✗ ' }} {{ testResult.message }}
          </span>
        </div>
      </div>

      <!-- 内置工具 -->
      <div class="settings-card">
        <h2>内置工具</h2>
        <div class="tools-list">
          <div v-for="tool in tools" :key="tool.name" class="tool-item">
            <div class="tool-name">{{ tool.name }}</div>
            <div class="tool-desc">{{ tool.description }}</div>
          </div>
        </div>
      </div>

      <!-- MCP Server 配置 -->
      <div class="settings-card">
        <h2>MCP Server</h2>
        <div class="mcp-header">
          <span class="hint">通过 MCP 协议扩展 Agent 工具能力（Model Context Protocol）</span>
          <n-button size="small" @click="showAddMcp = true">+ 添加 Server</n-button>
        </div>

        <!-- 添加表单 -->
        <div v-if="showAddMcp" class="mcp-add-form">
          <div class="form-row">
            <label>名称</label>
            <n-input v-model:value="mcpForm.name" placeholder="my-server" />
          </div>
          <div class="form-row">
            <label>命令</label>
            <n-input v-model:value="mcpForm.command" placeholder="npx 或 python" />
          </div>
          <div class="form-row">
            <label>参数</label>
            <n-input v-model:value="mcpForm.argsStr" placeholder="-m mcp_server 或 @scope/package" />
            <span class="hint">多个参数用空格分隔</span>
          </div>
          <div class="btn-row">
            <n-button type="primary" size="small" @click="addMcpServer" :loading="addingMcp">添加</n-button>
            <n-button size="small" @click="showAddMcp = false">取消</n-button>
            <n-button size="small" @click="testMcpServer" :loading="testingMcp">测试连接</n-button>
          </div>
          <div class="test-result" v-if="mcpTestResult">
            <span :class="mcpTestResult.ok ? 'ok' : 'fail'">
              {{ mcpTestResult.ok ? '✓ ' : '✗ ' }} {{ mcpTestResult.message }}
            </span>
          </div>
        </div>

        <!-- Server 列表 -->
        <div class="mcp-list">
          <div v-for="server in mcpServers" :key="server.name" class="mcp-item">
            <div class="mcp-info">
              <div class="mcp-name">
                <span>{{ server.name }}</span>
                <span :class="server.connected ? 'badge-ok' : 'badge-off'">
                  {{ server.connected ? '已连接' : '未连接' }}
                </span>
              </div>
              <div class="mcp-cmd">{{ server.command }} {{ (server.args || []).join(' ') }}</div>
              <div class="mcp-tools" v-if="server.tool_count > 0">
                {{ server.tool_count }} 个工具
              </div>
            </div>
            <div class="mcp-actions">
              <n-button size="tiny" @click="removeMcpServer(server.name)">删除</n-button>
            </div>
          </div>
          <div v-if="!mcpServers.length && !showAddMcp" class="mcp-empty">
            暂无已配置的 MCP Server
          </div>
        </div>
      </div>

      <!-- 关于 -->
      <div class="settings-card">
        <h2>关于 OmniAgent</h2>
        <div class="about-info">
          <p>版本：<strong>0.1.0</strong></p>
          <p>融合 OpenClaw + Hermes + WorkBuddy 的自研 Agent 框架</p>
          <p class="about-tech">Python FastAPI + Vue 3 + Naive UI + SQLite</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { NRadioGroup, NRadio, NSelect, NInputNumber, NButton, NInput, useMessage } from 'naive-ui'
import { toolsApi, mcpApi } from '../api'

const message = useMessage()

const form = reactive({
  // Gateway 配置
  gatewayUrl: 'ws://localhost:8000/gateway',
  apiBase: 'http://localhost:8000',
  gatewayToken: '',
  // LLM 配置
  provider: 'ark',
  base_url: '',
  model: '',
  api_key: '',
  timeout: 120,
})

const ollamaModels = ref<{ label: string; value: string }[]>([])
const arkModels = ref<{ label: string; value: string }[]>([])

const tools = ref<any[]>([])
const saving = ref(false)
const savingGateway = ref(false)
const testing = ref(false)
const testingGateway = ref(false)
const loadingModels = ref(false)
const testResult = ref<{ ok: boolean; message: string } | null>(null)
const gatewayResult = ref<{ ok: boolean; message: string } | null>(null)

// MCP Server 状态
const mcpServers = ref<any[]>([])
const showAddMcp = ref(false)
const addingMcp = ref(false)
const testingMcp = ref(false)
const mcpTestResult = ref<{ ok: boolean; message: string } | null>(null)
const mcpForm = reactive({
  name: '',
  command: '',
  argsStr: '',
})

const API_BASE = '/api'

async function loadConfig() {
  try {
    const res = await fetch(`${API_BASE}/config`)
    const data = await res.json()

    // Gateway 配置
    form.gatewayUrl = data.gateway_url || 'ws://localhost:8000/gateway'
    form.apiBase = data.api_base || 'http://localhost:8000'
    form.gatewayToken = data.gateway_token || ''

    // LLM 配置
    form.provider = data.provider || 'ollama'
    form.base_url = data.base_url || ''
    form.model = data.model || ''
    form.api_key = data.api_key || ''   // 已脱敏，*** 不会实际发送
    form.timeout = data.timeout || 120

    // 如果有已选模型，加载对应列表
    if (form.provider === 'ark') {
      loadArkModels()
    } else {
      loadModels()
    }
  } catch (e) {
    message.error('加载配置失败')
  }
}

async function saveConfig() {
  saving.value = true
  testResult.value = null
  try {
    // api_key 为 *** 时不上传
    const payload: any = {
      provider: form.provider,
      base_url: form.base_url,
      model: form.model,
      timeout: form.timeout,
    }
    if (form.api_key && !form.api_key.includes('***')) {
      payload.api_key = form.api_key
    }

    const res = await fetch(`${API_BASE}/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    const data = await res.json()
    if (data.status === 'ok') {
      message.success('配置已保存，切换立即生效')
      testResult.value = { ok: true, message: '保存成功，下次对话自动使用新配置' }
    } else {
      message.error('保存失败: ' + JSON.stringify(data))
    }
  } catch (e: any) {
    message.error('保存失败: ' + e.message)
  } finally {
    saving.value = false
  }
}

async function testConnection() {
  testing.value = true
  testResult.value = null
  try {
    const res = await fetch(`${API_BASE}/config/test`)
    const data = await res.json()
    testResult.value = { ok: data.ok, message: data.message }
  } catch (e: any) {
    testResult.value = { ok: false, message: e.message }
  } finally {
    testing.value = false
  }
}

async function saveGateway() {
  savingGateway.value = true
  gatewayResult.value = null
  try {
    const res = await fetch(`${API_BASE}/config/gateway`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        gateway_url: form.gatewayUrl,
        api_base: form.apiBase,
        gateway_token: form.gatewayToken,
      }),
    })
    const data = await res.json()
    if (data.status === 'ok') {
      message.success('Gateway 配置已保存，页面将自动重连')
      gatewayResult.value = { ok: true, message: '保存成功，请刷新页面或等待自动重连' }
    } else {
      message.error('保存失败: ' + JSON.stringify(data))
    }
  } catch (e: any) {
    message.error('保存失败: ' + e.message)
  } finally {
    savingGateway.value = false
  }
}

async function testGateway() {
  testingGateway.value = true
  gatewayResult.value = null
  try {
    // 先测试 HTTP API
    const apiRes = await fetch(`${form.apiBase}/health`)
    if (!apiRes.ok) {
      gatewayResult.value = { ok: false, message: `API 连接失败 (${apiRes.status})` }
      return
    }

    // 再测试 WebSocket Gateway
    return new Promise<void>((resolve) => {
      const ws = new WebSocket(form.gatewayUrl)
      ws.onopen = () => {
        ws.close()
        gatewayResult.value = { ok: true, message: 'Gateway WebSocket 连接成功' }
        testingGateway.value = false
        resolve()
      }
      ws.onerror = () => {
        gatewayResult.value = { ok: false, message: 'Gateway WebSocket 连接失败' }
        testingGateway.value = false
        resolve()
      }
      ws.onclose = () => {
        if (!gatewayResult.value) {
          gatewayResult.value = { ok: false, message: 'Gateway 连接已关闭' }
          testingGateway.value = false
          resolve()
        }
      }
      // 5秒超时
      setTimeout(() => {
        if (testingGateway.value) {
          ws.close()
          gatewayResult.value = { ok: false, message: 'Gateway 连接超时' }
          testingGateway.value = false
          resolve()
        }
      }, 5000)
    })
  } catch (e: any) {
    gatewayResult.value = { ok: false, message: e.message }
    testingGateway.value = false
  }
}

async function loadModels() {
  loadingModels.value = true
  try {
    const res = await fetch(`${API_BASE}/config/models`)
    const data = await res.json()
    if (data.provider === 'ark') {
      arkModels.value = data.models.map((m: any) => ({ label: m.name, value: m.id }))
    } else {
      ollamaModels.value = data.models.map((m: any) => ({ label: m.id, value: m.id }))
    }
  } catch (e) {
    // ignore
  } finally {
    loadingModels.value = false
  }
}

function loadArkModels() {
  arkModels.value = [
    { label: 'DeepSeek V3 (最新)', value: 'deepseek-v3-2-251201' },
    { label: 'DeepSeek R1 (推理)', value: 'deepseek-r1-250113' },
  ]
}

async function loadTools() {
  try {
    const res = await toolsApi.list()
    tools.value = res.data.tools || []
  } catch (e) {
    // ignore
  }
}

async function loadMcpServers() {
  try {
    const res = await mcpApi.list()
    mcpServers.value = res.data.servers || []
  } catch (e) {
    // ignore
  }
}

async function addMcpServer() {
  if (!mcpForm.name || !mcpForm.command) {
    message.warning('名称和命令不能为空')
    return
  }
  addingMcp.value = true
  try {
    const args = mcpForm.argsStr.trim() ? mcpForm.argsStr.trim().split(/\s+/) : []
    await mcpApi.add({ name: mcpForm.name, command: mcpForm.command, args })
    message.success('MCP Server 添加成功')
    mcpForm.name = ''
    mcpForm.command = ''
    mcpForm.argsStr = ''
    showAddMcp.value = false
    await loadMcpServers()
  } catch (e: any) {
    message.error('添加失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    addingMcp.value = false
  }
}

async function removeMcpServer(name: string) {
  if (!confirm(`确定删除 MCP Server「${name}」？`)) return
  try {
    await mcpApi.remove(name)
    message.success('已删除')
    await loadMcpServers()
  } catch (e: any) {
    message.error('删除失败: ' + (e.response?.data?.detail || e.message))
  }
}

async function testMcpServer() {
  if (!mcpForm.command) {
    message.warning('请先填写命令')
    return
  }
  testingMcp.value = true
  mcpTestResult.value = null
  try {
    const args = mcpForm.argsStr.trim() ? mcpForm.argsStr.trim().split(/\s+/) : []
    const res = await mcpApi.test({ command: mcpForm.command, args })
    const data = res.data
    if (data.success) {
      mcpTestResult.value = { ok: true, message: `连接成功，提供 ${(data.tools || []).length } 个工具` }
    } else {
      mcpTestResult.value = { ok: false, message: data.error || '连接失败' }
    }
  } catch (e: any) {
    mcpTestResult.value = { ok: false, message: e.message }
  } finally {
    testingMcp.value = false
  }
}

onMounted(() => {
  loadConfig()
  loadTools()
  loadMcpServers()
})
</script>

<style scoped>
.page {
  padding: 32px;
  max-width: 800px;
  font-family: 'Inter', sans-serif;
}

h1 {
  font-size: 24px;
  font-weight: 700;
  color: #fff;
  margin-bottom: 32px;
  letter-spacing: -0.02em;
}

.settings-sections {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.settings-card {
  background: #0d0d12;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  padding: 24px;
}

.settings-card h2 {
  font-size: 15px;
  font-weight: 600;
  color: #fff;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.form-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 16px;
}

label {
  font-size: 13px;
  color: #8a8aa3;
}

.hint {
  font-size: 11px;
  color: #5a5a78;
  margin-top: 2px;
}

.btn-row {
  display: flex;
  gap: 12px;
  margin-bottom: 12px;
}

.test-result {
  margin-top: 4px;
  font-size: 14px;
}

.ok { color: #22c55e; }
.fail { color: #f87171; }

.tools-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tool-item {
  padding: 12px 16px;
  background: rgba(255, 255, 255, 0.03);
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.05);
  transition: border-color 0.15s;
}

.tool-item:hover {
  border-color: rgba(34, 197, 94, 0.2);
}

.tool-name {
  font-size: 13px;
  font-weight: 600;
  color: #22c55e;
  font-family: 'JetBrains Mono', monospace;
  margin-bottom: 4px;
}

.tool-desc {
  font-size: 12px;
  color: #8a8aa3;
}

.about-info p {
  font-size: 13px;
  color: #8a8aa3;
  margin-bottom: 8px;
}

.about-info strong {
  color: #22c55e;
}

.about-tech {
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px !important;
}

/* MCP Server */
.mcp-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.mcp-add-form {
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 16px;
}

.mcp-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.mcp-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 8px;
  transition: border-color 0.15s;
}

.mcp-item:hover {
  border-color: rgba(34, 197, 94, 0.2);
}

.mcp-info {
  flex: 1;
  min-width: 0;
}

.mcp-name {
  font-size: 13px;
  font-weight: 600;
  color: #fff;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.mcp-cmd {
  font-size: 11px;
  color: #8a8aa3;
  font-family: 'JetBrains Mono', monospace;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.mcp-tools {
  font-size: 11px;
  color: #22c55e;
  margin-top: 2px;
}

.mcp-actions {
  flex-shrink: 0;
  margin-left: 12px;
}

.mcp-empty {
  font-size: 12px;
  color: #3a3a58;
  text-align: center;
  padding: 16px;
}

.badge-ok {
  font-size: 10px;
  background: rgba(34, 197, 94, 0.12);
  color: #22c55e;
  padding: 1px 6px;
  border-radius: 4px;
  font-weight: 400;
}

.badge-off {
  font-size: 10px;
  background: rgba(255, 255, 255, 0.06);
  color: #5a5a78;
  padding: 1px 6px;
  border-radius: 4px;
  font-weight: 400;
}
</style>
