import { http } from './http'
import type { AuditLog } from './admin'

export interface AIPrompt {
  id: number
  name: string
  scope: string
  special_label?: string | null
  review_goal: string
  focus_points?: string | null
  knowledge_sources: string[]
  output_options: Record<string, boolean>
  is_active: boolean
  is_default: boolean
  created_by?: number | null
  updated_by?: number | null
  created_at: string
  updated_at: string
}

export interface AIKnowHow {
  id: number
  scope: string
  content: string
  created_by?: number | null
  updated_by?: number | null
  creator?: AIWorkshopUser | null
  updater?: AIWorkshopUser | null
  created_at: string
  updated_at: string
}

export interface AIWorkshopUser {
  id: number
  username: string
  display_name: string
}

export interface TopicMaterialReview {
  id: number
  topic_id: number
  source: string
  result: string
  score: number
  summary?: string | null
  issues?: string | null
  suggestions?: string | null
  reviewed_by?: number | null
  created_at: string
  knowhow_snapshot: Array<Record<string, unknown>>
}

export interface AIWorkshopState {
  prompts: AIPrompt[]
  knowhow: AIKnowHow[]
  scopes: string[]
  history: AuditLog[]
}

export interface AIPromptPayload {
  name: string
  scope: string
  special_label: string
  review_goal: string
  focus_points: string
  knowledge_sources: string[]
  output_options: Record<string, boolean>
  is_active: boolean
  is_default: boolean
}

export interface AIKnowHowPayload {
  scope: string
  content: string
}

export interface MaterialReviewPayload {
  result: string
  score: number
  summary: string
  issues: string
  suggestions: string
}

// AI Workshop 页面初始数据，统一由后端响应外壳拆包后返回业务 data。
export async function getAIWorkshop() {
  const { data } = await http.get('/ai-workshop')
  return data as AIWorkshopState
}

// Prompt 模板维护接口。
export async function createPrompt(payload: AIPromptPayload) {
  const { data } = await http.post('/ai-workshop/prompts', payload)
  return data as AIPrompt
}

export async function updatePrompt(promptId: number, payload: AIPromptPayload) {
  const { data } = await http.put(`/ai-workshop/prompts/${promptId}`, payload)
  return data as AIPrompt
}

export async function deletePrompt(promptId: number) {
  await http.delete(`/ai-workshop/prompts/${promptId}`)
}

// Know-how 沉淀维护接口。
export async function createKnowHow(payload: AIKnowHowPayload) {
  const { data } = await http.post('/ai-workshop/knowhow', payload)
  return data as AIKnowHow
}

export async function updateKnowHow(knowhowId: number, payload: AIKnowHowPayload) {
  const { data } = await http.put(`/ai-workshop/knowhow/${knowhowId}`, payload)
  return data as AIKnowHow
}

export async function deleteKnowHow(knowhowId: number) {
  await http.delete(`/ai-workshop/knowhow/${knowhowId}`)
}

// Topic 材料 Review 接口，用于会议详情页的人工/AI 审阅动作。
export async function listMaterialReviews(topicId: number) {
  const { data } = await http.get(`/topics/${topicId}/material-reviews`)
  return data as TopicMaterialReview[]
}

export async function createMaterialReview(topicId: number, payload: MaterialReviewPayload) {
  const { data } = await http.post(`/topics/${topicId}/material-reviews`, payload)
  return data as TopicMaterialReview
}

export async function createAIMaterialReview(topicId: number) {
  const { data } = await http.post(`/topics/${topicId}/material-reviews/ai`)
  return data as TopicMaterialReview
}
