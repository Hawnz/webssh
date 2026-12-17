import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    vue(),
    vueDevTools(),
  ],
  server: {

    // 👇 配置代理
    proxy: {
      '/api': {
        target: 'http://localhost:8000', // 后端地址
        changeOrigin: true, // 修改请求头中的 origin
        secure: false,      // 允许 HTTPS（如果后端是 HTTPS 则设为 true）
        rewrite: (path) => path.replace(/^\/api/, '/api') // 可选：重写路径
      },
      '/ws': {
        target: 'ws://localhost:8000', // 注意：这里是 ws:// 或 wss://
        changeOrigin: true,
        ws: true // 🔥 关键：开启 WebSocket 代理
      }
    }
  },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    },
  },
})
