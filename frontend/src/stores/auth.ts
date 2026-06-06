import { defineStore } from 'pinia'
import { currentUser, login, type UserProfile } from '../api/auth'

// 登录态 Store 统一管理 Token、当前用户和旧系统角色权限判断。
export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('beo_access_token') || '',
    user: null as UserProfile | null
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.token && state.user),
    canManageMeetings: (state) => {
      const groupCode = state.user?.group?.code
      return state.user?.role === 'admin' || groupCode === 'crm'
    },
    canManageUsers: (state) => {
      return state.user?.role === 'admin' || state.user?.role === 'group_leader'
    },
    canManageAI: (state) => {
      const groupCode = state.user?.group?.code?.toLowerCase()
      return state.user?.role === 'admin' || groupCode === 'crm' || ['tpe', 'tpm', 'bep', 'idp'].includes(groupCode || '')
    }
  },
  actions: {
    async login(username: string, password: string) {
      const result = await login({ username, password })
      this.token = result.access_token
      this.user = result.user
      localStorage.setItem('beo_access_token', this.token)
    },
    async loadMe() {
      if (!this.token) return
      this.user = await currentUser()
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('beo_access_token')
    }
  }
})
