import axios from 'axios'
import { ElMessage } from 'element-plus'
import { useLoadingStore } from '../stores/loading'

interface ApiEnvelope<T = unknown> {
  success: boolean
  code: string
  message: string
  data: T
}

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 30000
})

// 所有 API 请求统一从 localStorage 读取 Token，避免每个 API 方法重复处理认证头。
http.interceptors.request.use((config) => {
  if (!config.headers?.['X-Silent-Loading']) {
    useLoadingStore().start()
  }
  const token = localStorage.getItem('beo_access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => {
    if (!response.config.headers?.['X-Silent-Loading']) {
      useLoadingStore().finish()
    }
    const envelope = response.data as ApiEnvelope
    if (envelope && typeof envelope === 'object' && 'success' in envelope) {
      if (!envelope.success) {
        ElMessage.error(envelope.message || '请求失败')
        return Promise.reject(envelope)
      }
      response.data = envelope.data
    }
    return response
  },
  (error) => {
    if (!error.config?.headers?.['X-Silent-Loading']) {
      useLoadingStore().finish()
    }
    const envelope = error.response?.data as ApiEnvelope | undefined
    const message = envelope?.message || error.response?.data?.detail || error.message || '请求失败'
    ElMessage.error(message)
    if (error.response?.status === 401) {
      localStorage.removeItem('beo_access_token')
      if (!window.location.pathname.endsWith('/login')) {
        window.location.href = '/beo/login'
      }
    }
    return Promise.reject(error)
  }
)
