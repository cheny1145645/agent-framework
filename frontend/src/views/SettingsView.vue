<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useConfigStore } from '@/stores/config'

const store = useConfigStore()

const provider = ref('')
const baseUrl = ref('')
const model = ref('')
const apiKey = ref('')
const timeout = ref(120)

onMounted(async () => {
  await store.loadConfig()
  if (store.config) {
    provider.value = store.config.provider
    baseUrl.value = store.config.base_url
    model.value = store.config.model
    timeout.value = store.config.timeout
  }
})

async function handleSave() {
  await store.saveConfig({
    provider: provider.value || undefined,
    base_url: baseUrl.value || undefined,
    model: model.value || undefined,
    api_key: apiKey.value || undefined,
    timeout: timeout.value || undefined,
  })
  apiKey.value = ''
}

async function handleTest() {
  await store.testConn()
}

async function handleLoadModels() {
  await store.loadModels()
}
</script>

<template>
  <div class="settings-view">
    <n-h2>LLM 配置</n-h2>

    <n-form label-placement="left" label-width="120">
      <n-form-item label="Provider">
        <n-select
          v-model:value="provider"
          :options="[
            { label: 'Ollama (本地)', value: 'ollama' },
            { label: '火山方舟 Ark', value: 'ark' },
            { label: 'OpenAI 兼容', value: 'openai' },
            { label: '硅基流动', value: 'siliconflow' },
          ]"
        />
      </n-form-item>

      <n-form-item label="Base URL">
        <n-input v-model:value="baseUrl" placeholder="http://localhost:11434/v1" />
      </n-form-item>

      <n-form-item label="Model">
        <n-input v-model:value="model" placeholder="qwen2.5:7b" />
      </n-form-item>

      <n-form-item label="API Key">
        <n-input v-model:value="apiKey" type="password" placeholder="输入新 Key（留空不修改）" />
      </n-form-item>

      <n-form-item label="Timeout (秒)">
        <n-input-number v-model:value="timeout" :min="10" :max="600" />
      </n-form-item>

      <n-form-item>
        <n-space>
          <n-button type="primary" @click="handleSave">保存配置</n-button>
          <n-button @click="handleTest">测试连接</n-button>
          <n-button @click="handleLoadModels">加载模型列表</n-button>
        </n-space>
      </n-form-item>
    </n-form>

    <!-- 测试结果 -->
    <n-alert v-if="store.testOk !== null" :type="store.testOk ? 'success' : 'error'" style="margin-top: 16px">
      {{ store.testMsg }}
    </n-alert>

    <!-- 模型列表 -->
    <div v-if="store.models.length > 0" style="margin-top: 24px">
      <n-h3>可用模型</n-h3>
      <n-table :data="store.models" :columns="[
        { title: 'ID', key: 'id', render: (row: any) => row.id || row.name },
        { title: '名称', key: 'name' }
      ]" size="small" :max-height="300" />
    </div>
  </div>
</template>

<style scoped>
.settings-view {
  padding: 24px;
  max-width: 700px;
  margin: 0 auto;
}
</style>
