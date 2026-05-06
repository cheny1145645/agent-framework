import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        // 排除 SSE 流式接口，让它直连后端（避免 Vite proxy 缓冲 SSE）
        bypass(req) {
          if (req.url?.includes('/chat/stream') || req.url?.includes('/chat/abort')) {
            return false // 跳过 proxy，直连 target
          }
        },
      },
      '/gateway': {
        target: 'http://localhost:8000',
        ws: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
  },
})
