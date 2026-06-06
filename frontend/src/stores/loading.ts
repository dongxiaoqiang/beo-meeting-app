import { defineStore } from 'pinia'

// 全局接口 Loading 状态。使用计数器支持并发请求，避免多个请求同时结束时提前关闭转圈。
export const useLoadingStore = defineStore('loading', {
  state: () => ({
    pendingCount: 0
  }),
  getters: {
    isLoading: (state) => state.pendingCount > 0
  },
  actions: {
    start() {
      this.pendingCount += 1
    },
    finish() {
      this.pendingCount = Math.max(0, this.pendingCount - 1)
    },
    reset() {
      this.pendingCount = 0
    }
  }
})
