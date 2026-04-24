import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

export interface AppSettings {
  // 主题
  theme: 'dark' | 'light' | 'auto'
  borderRadius: number

  // Gateway 配置
  gatewayUrl: string
  gatewayToken: string

  // 聊天配置
  chatFocusMode: boolean
  streamOutput: boolean

  // 工具配置
  autoInvokeTools: boolean
  showToolResults: boolean

  // 模型配置
  defaultModel: string
  temperature: number
  maxTokens: number
}

const DEFAULT_SETTINGS: AppSettings = {
  theme: 'dark',
  borderRadius: 8,
  gatewayUrl: 'ws://localhost:8000/gateway',
  gatewayToken: '',
  chatFocusMode: false,
  streamOutput: true,
  autoInvokeTools: true,
  showToolResults: true,
  defaultModel: 'gpt-4',
  temperature: 0.7,
  maxTokens: 4096,
}

const STORAGE_KEY = 'omniagent-settings'

export const useSettingsStore = defineStore('settings', () => {
  // 加载保存的设置
  const loadSettings = (): AppSettings => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY)
      if (saved) {
        return { ...DEFAULT_SETTINGS, ...JSON.parse(saved) }
      }
    } catch (e) {
      console.error('[Settings] Load failed:', e)
    }
    return { ...DEFAULT_SETTINGS }
  }

  const saveSettings = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings.value))
    } catch (e: unknown) {
      // QuotaExceededError: localStorage已满
      if (e instanceof DOMException && e.name === 'QuotaExceededError') {
        console.error('[Settings] Storage full, clearing old data')
        localStorage.removeItem(STORAGE_KEY)
        try {
          localStorage.setItem(STORAGE_KEY, JSON.stringify(settings.value))
        } catch {
          console.error('[Settings] Still failed after clear')
        }
      }
    }
  }

  const settings = ref<AppSettings>(loadSettings())

  // 监听变化并保存
  watch(
    settings,
    () => {
      saveSettings()
    },
    { deep: true }
  )

  function updateSettings(partial: Partial<AppSettings>) {
    Object.assign(settings.value, partial)
  }

  function resetSettings() {
    settings.value = { ...DEFAULT_SETTINGS }
  }

  function applyTheme() {
    const { theme } = settings.value
    const root = document.documentElement

    if (theme === 'auto') {
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      root.setAttribute('data-theme', prefersDark ? 'dark' : 'light')
    } else {
      root.setAttribute('data-theme', theme)
    }
  }

  function applyBorderRadius() {
    const { borderRadius } = settings.value
    document.documentElement.style.setProperty('--border-radius', `${borderRadius}px`)
  }

  return {
    settings,
    updateSettings,
    resetSettings,
    applyTheme,
    applyBorderRadius,
  }
})
