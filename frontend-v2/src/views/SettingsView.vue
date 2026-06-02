<template>
  <div class="settings-view">
    <h2>⚙️ 系统配置</h2>

    <n-card title="LLM 配置" class="section">
      <n-form :model="config" label-placement="left" label-width="100" require-mark-placement="left">
        <n-form-item label="Provider">
          <n-select v-model:value="config.provider" :options="providers" />
        </n-form-item>
        <n-form-item label="Base URL">
          <n-input v-model:value="config.base_url" />
        </n-form-item>
        <n-form-item label="Model">
          <n-input v-model:value="config.model" />
        </n-form-item>
        <n-form-item label="API Key">
          <n-input v-model:value="config.api_key" type="password" show-password-on="click" />
        </n-form-item>
        <n-form-item label="Timeout">
          <n-input-number v-model:value="config.timeout" :min="10" :max="600" />
        </n-form-item>
      </n-form>
      <template #action>
        <n-space>
          <n-button @click="testConn" :loading="testing">测试连接</n-button>
          <n-button type="primary" @click="saveConfig" :loading="saving">保存</n-button>
        </n-space>
      </template>
    </n-card>

    <n-card title="可用模型" class="section" v-if="models.length">
      <n-tag v-for="m in models" :key="m.id" style="margin:4px">{{ m.name }}</n-tag>
    </n-card>

    <n-card title="搜索配置" class="section">
      <n-form label-placement="left" label-width="120">
        <n-form-item label="Exa API Key">
          <n-input-group>
            <n-input v-model:value="exaKey" type="password" show-password-on="click" />
            <n-button type="primary" @click="saveExaKey">保存</n-button>
          </n-input-group>
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="testSearch" :loading="searchTesting">测试搜索</n-button>
      </template>
    </n-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useMessage } from 'naive-ui'
import {
  getConfig, updateConfig, testConnection, listModels,
  getSearchStatus, getExaKey, setExaKey, testSearch as apiTestSearch,
} from '@/api'
import type { LLMConfig, ModelInfo } from '@/types'

const message = useMessage()

const config = ref<LLMConfig>({
  provider: 'ollama',
  base_url: 'http://localhost:11434/v1',
  model: '',
  api_key: '',
  timeout: 120,
  gateway_url: '',
  api_base: '',
  gateway_token: '',
})

const providers = [
  { label: 'Ollama', value: 'ollama' },
  { label: 'OpenAI', value: 'openai' },
  { label: 'Ark (火山方舟)', value: 'ark' },
  { label: '硅基流动', value: 'siliconflow' },
]

const models = ref<ModelInfo[]>([])
const testing = ref(false)
const saving = ref(false)

const exaKey = ref('')
const searchTesting = ref(false)

onMounted(async () => {
  try {
    const cfg = await getConfig()
    config.value = { ...config.value, ...cfg }
  } catch { /* ignore */ }
  try {
    const result = await listModels()
    models.value = result.models || []
  } catch { /* ignore */ }
  try {
    const key = await getExaKey()
    exaKey.value = key || ''
  } catch { /* ignore */ }
})

async function saveConfig() {
  saving.value = true
  try {
    await updateConfig({
      provider: config.value.provider,
      base_url: config.value.base_url,
      model: config.value.model,
      api_key: config.value.api_key,
      timeout: config.value.timeout,
    })
    message.success('配置已保存')
  } catch (e: any) {
    message.error(e.message || '保存失败')
  } finally {
    saving.value = false
  }
}

async function testConn() {
  testing.value = true
  try {
    const result = await testConnection()
    message.success(result.message)
  } catch (e: any) {
    message.error(e.message || '连接测试失败')
  } finally {
    testing.value = false
  }
}

async function saveExaKey() {
  try {
    await setExaKey(exaKey.value)
    message.success('Exa Key 已保存')
  } catch (e: any) {
    message.error(e.message || '保存失败')
  }
}

async function testSearch() {
  searchTesting.value = true
  try {
    await apiTestSearch()
    message.success('搜索测试完成')
  } catch (e: any) {
    message.error(e.message || '搜索测试失败')
  } finally {
    searchTesting.value = false
  }
}
</script>

<style scoped>
.settings-view {
  max-width: 800px;
  margin: 0 auto;
  padding: 24px;
}
.settings-view h2 {
  font-size: 20px;
  font-weight: 700;
  margin-bottom: 20px;
}
.section {
  margin-bottom: 20px;
}
</style>