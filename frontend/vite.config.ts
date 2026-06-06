import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  base: '/beo/',
  plugins: [vue()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          // 第三方大依赖拆包，避免业务页面首屏被 Element Plus 等库整体拖大。
          if (id.includes('node_modules')) {
            if (id.includes('element-plus') || id.includes('@element-plus')) return 'vendor-element'
            if (id.includes('vue') || id.includes('pinia') || id.includes('vue-router')) return 'vendor-vue'
            if (id.includes('axios') || id.includes('@vueuse')) return 'vendor-utils'
            return 'vendor'
          }
          // 业务页面按域拆包，配合路由懒加载降低会议列表首屏加载压力。
          if (id.includes('/src/views/Admin') || id.includes('/src/views/AuditLogs') || id.includes('/src/views/SystemConfig')) return 'admin'
          if (id.includes('/src/views/AIWorkshop')) return 'ai-workshop'
          if (id.includes('/src/views/Meeting') || id.includes('/src/views/MyMeetings')) return 'meetings'
          if (id.includes('/src/views/Topic')) return 'topics'
          if (id.includes('/src/views/Agenda')) return 'agenda'
        }
      }
    }
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:5000',
      '/copilot': 'http://127.0.0.1:5000'
    }
  }
})
