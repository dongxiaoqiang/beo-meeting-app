import { http } from './http'
import type { Topic } from './meetings'
import type { UserProfile } from './auth'

// Topic API 覆盖草稿箱、审批、共享和工作流动作，复刻旧系统 Topic 生命周期。
export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

function normalizePageResult<T>(data: unknown, fallbackPageSize = 10): PageResult<T> {
  // 兼容旧数组返回，确保页面分页组件始终拿到完整结构。
  if (Array.isArray(data)) {
    return { items: data as T[], total: data.length, page: 1, page_size: fallbackPageSize }
  }
  const pageData = (data || {}) as Partial<PageResult<T>>
  const items = Array.isArray(pageData.items) ? pageData.items : []
  return {
    items,
    total: Number(pageData.total ?? items.length),
    page: Number(pageData.page ?? 1),
    page_size: Number(pageData.page_size ?? fallbackPageSize)
  }
}

export interface TopicApproval extends Topic {
  requester_name?: string | null
  requested_meeting_no?: string | null
  requested_meeting_title?: string | null
}

export interface TopicShare {
  topic_id: number
  user_id: number
  granted_by?: number | null
  created_at: string
  user?: UserProfile | null
}

export interface TopicShareState {
  shares: TopicShare[]
  candidates: UserProfile[]
  can_manage: boolean
}

export interface DraftOptions {
  creator_options: string[]
  target_meeting_options: string[]
}

export interface TopicDetailState {
  topic: Topic
  readiness: Record<string, any>
  share_state: TopicShareState
}

export async function queryDraftsPage(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/topics/drafts/query', payload)
  return normalizePageResult<Topic>(data, Number(payload.page_size || 10))
}

export async function getDraftOptions() {
  const { data } = await http.get('/topics/drafts/options')
  return data as DraftOptions
}

export async function queryApprovalsPage(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/topics/approvals/query', payload)
  return normalizePageResult<TopicApproval>(data, Number(payload.page_size || 10))
}

export async function getTopic(topicId: number) {
  const { data } = await http.get(`/topics/${topicId}`)
  return data as TopicDetailState
}

export async function createDraft(payload: Record<string, unknown>) {
  const { data } = await http.post('/topics/drafts', payload)
  return data as Topic
}

export async function updateTopic(topicId: number, payload: Record<string, unknown>) {
  const { data } = await http.put(`/topics/${topicId}`, payload)
  return data as Topic
}

export async function deleteTopic(topicId: number) {
  const { data } = await http.delete(`/topics/${topicId}`)
  return data as { id: number; title: string }
}

export async function submitTopic(topicId: number, requestedMeetingId?: number | null) {
  const { data } = await http.post(`/topics/${topicId}/submit`, { requested_meeting_id: requestedMeetingId ?? null })
  return data as Topic
}

export async function withdrawTopic(topicId: number) {
  const { data } = await http.post(`/topics/${topicId}/withdraw`)
  return data as Topic
}

export async function getTopicShares(topicId: number) {
  const { data } = await http.get(`/topics/${topicId}/shares`)
  return data as TopicShareState
}

export async function shareTopic(topicId: number, userId: number) {
  const { data } = await http.post(`/topics/${topicId}/shares`, { user_id: userId })
  return data as TopicShare
}

export async function revokeTopicShare(topicId: number, userId: number) {
  const { data } = await http.delete(`/topics/${topicId}/shares/${userId}`)
  return data
}

export async function approveTopic(topicId: number, reviewComment: string, meetingId?: number | null) {
  const { data } = await http.post(`/topics/${topicId}/approve`, {
    review_comment: reviewComment,
    meeting_id: meetingId ?? null
  })
  return data as Topic
}

export async function rejectTopic(topicId: number, reviewComment: string) {
  const { data } = await http.post(`/topics/${topicId}/reject`, { review_comment: reviewComment })
  return data as Topic
}
