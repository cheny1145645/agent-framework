import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { LLMConfig, ModelInfo } from '@/types'
import * as api from '@/api'

export const useConfigStore = defineStore('config', () => {
  const config = ref<LLMConfig | null>(null)
  const models = ref<ModelInfo[]>([])
  const testOk = ref<boolean | null>(null)
  const testMsg = ref('')

  async function loadConfig() {
    config.value = await api.getConfig()
  }

  async function saveConfig(payload: Record<string, any>) {
    await api.updateConfig(payload)
    await loadConfig()
  }

  async function testConn() {
    const result = await api.testConnection()
    testOk.value = result.ok
    testMsg.value = result.message
    return result
  }

  async function loadModels() {
    const result = await api.listModels()
    models.value = result.models || []
    return result
  }

  return { config, models, testOk, testMsg, loadConfig, saveConfig, testConn, loadModels }
})
