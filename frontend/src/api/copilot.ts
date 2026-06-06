import { http } from './http'

// Copilot 使用新统一 JSON API；后端额外挂载旧 /copilot 路径供旧脚本和工具兼容。
export interface CopilotStatus {
  api_key_configured: boolean
  mode: string
  message: string
}

export interface CopilotModel {
  id: string
  name: string
}

export interface CopilotMeetingRef {
  meeting_no: string
  title: string
  meeting_date: string
  topic_count: number
}

export interface CopilotChatPayload {
  message: string
  meeting_no?: string
  topic_id?: number | null
  referenced_meetings?: string[]
  page_context?: string
  page_meeting_nos?: string[]
  model?: string
}

export async function getCopilotStatus() {
  const { data } = await http.get('/copilot/status')
  return data as CopilotStatus
}

export async function getCopilotModels() {
  const { data } = await http.get('/copilot/models')
  return data as { models: CopilotModel[]; default_model: string }
}

export async function searchCopilotMeetings(q = '') {
  const { data } = await http.get('/copilot/context/search', { params: { q } })
  return data as { results: CopilotMeetingRef[] }
}

export async function sendCopilotChat(payload: CopilotChatPayload) {
  const { data } = await http.post('/copilot/chat', payload)
  return data as { reply: string; mode: string }
}
