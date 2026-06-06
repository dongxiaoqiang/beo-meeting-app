import { http } from './http'

// 会议相关 API 覆盖列表、详情、创建编辑、删除、会议内 Topic 和会议纪要。
export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

function normalizePageResult<T>(data: unknown, fallbackPageSize = 10): PageResult<T> {
  // 开发环境前后端热更新可能不同步；这里兼容旧数组返回，避免页面分页区出现空值。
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

export interface Attachment {
  id: number
  topic_id: number
  original_filename: string
  stored_filename: string
  file_type: string
  file_size: number
  uploaded_by?: number | null
  uploaded_at: string
  can_preview_inline: boolean
  effective_file_type: string
}

export interface Meeting {
  id: number
  meeting_no: string
  title: string
  meeting_date: string
  planned_start_at?: string | null
  planned_end_at?: string | null
  actual_start_at?: string | null
  actual_end_at?: string | null
  timezone: string
  meeting_method?: string | null
  room?: string | null
  material_deadline_at?: string | null
  review_deadline_at?: string | null
  agenda_lock_deadline_at?: string | null
  agenda_locked_at?: string | null
  agenda_lock_at?: string | null
  host_dept?: string | null
  location_text: string
  host_text: string
  location?: string
  host?: string
  status: string
  created_by?: number | null
  host_user_id?: number | null
  organizer_user_id?: number | null
  recorder_user_id?: number | null
  participant_user_ids?: number[]
  participant_users?: Array<{
    id: number
    username: string
    display_name: string
    email?: string | null
    dept?: string | null
    group_name?: string | null
  }>
  created_at: string
  updated_at: string
}

export interface MeetingPermissions {
  can_view: boolean
  can_review: boolean
  can_manage: boolean
  can_manage_agenda: boolean
  can_control_live: boolean
  can_edit_minutes: boolean
  can_manage_followup: boolean
  can_view_followup: boolean
  can_view_own_topics: boolean
  is_participant: boolean
  participant_after_finish: boolean
  is_finished: boolean
  role_labels: string[]
}

export interface MeetingMinutes {
  id: number
  meeting_id: number
  summary?: string | null
  decisions?: string | null
  action_items?: string | null
  created_by?: number | null
  created_at: string
  updated_at: string
}

export interface MeetingLiveState {
  meeting_id: number
  current_topic_id?: number | null
  running: number
  timer_started_at?: string | null
  timer_paused_remaining_seconds?: number | null
  updated_by?: number | null
  updated_at: string
}

export interface TopicDecision {
  id: number
  meeting_id: number
  topic_id?: number | null
  decision_type: string
  content: string
  result: string
  created_by?: number | null
  created_at: string
}

export interface MeetingActionItem {
  id: number
  meeting_id: number
  topic_id?: number | null
  title: string
  description?: string | null
  owner?: string | null
  owner_user_id?: number | null
  due_at?: string | null
  status: string
  closed_at?: string | null
  created_by?: number | null
  created_at: string
  updated_at: string
}

export interface Topic {
  id: number
  created_by?: number | null
  title: string
  category?: string
  procurement_scope: string
  owner?: string
  background?: string
  purpose?: string
  duration_minutes: number
  actual_started_at?: string | null
  actual_finished_at?: string | null
  actual_duration_seconds?: number | null
  overrun_seconds?: number
  status: string
  workflow_status: string
  requested_meeting_id?: number | null
  meeting_id?: number | null
  present_order: number
  review_comment?: string | null
  submitted_at?: string | null
  reviewed_at?: string | null
  created_at?: string
  updated_at?: string
  creator_name?: string | null
  target_meeting_no?: string | null
  target_meeting_title?: string | null
  readiness?: Record<string, any> | null
  attachments?: Attachment[]
}

export interface MeetingListRow {
  meeting: Meeting
  readiness: Record<string, any>
  permissions: MeetingPermissions
}

export interface MeetingCandidate {
  id: number
  meeting_no: string
  title: string
  meeting_date?: string | null
  status: string
}

export async function queryMeetingPage(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/meetings/query', payload)
  return normalizePageResult<MeetingListRow>(data, Number(payload.page_size || 10))
}

export async function listMeetingCandidates(limit = 200) {
  const { data } = await http.get('/meetings/candidates', { params: { limit } })
  return data as MeetingCandidate[]
}

export interface MyMeetingRow {
  meeting: Meeting
  readiness: Record<string, any>
  permissions: MeetingPermissions
  role_labels: string[]
  my_topic_count: number
  my_action_item_count: number
  pending_action_item_count: number
  my_action_items: Array<MeetingActionItem & { meeting_no: string; meeting_title: string; meeting_status: string; meeting_finished: boolean }>
}

export async function queryMyMeetingPage(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/meetings/my/query', payload)
  return normalizePageResult<MyMeetingRow>(data, Number(payload.page_size || 10))
}

export async function getMeetingOptions() {
  const { data } = await http.get('/meetings/options')
  return data as { rooms: string[]; hosters: string[] }
}

export async function getMeeting(meetingNo: string) {
  const { data } = await http.get(`/meetings/${meetingNo}`)
  return data as {
    meeting: Meeting
    topics: Topic[]
    pending_topics: Topic[]
    minutes?: MeetingMinutes | null
    live_state?: MeetingLiveState | null
    action_items: MeetingActionItem[]
    decisions: TopicDecision[]
    readiness: Record<string, any>
    permissions: MeetingPermissions
    topic_readiness: Record<number, Record<string, any>>
  }
}

export async function createMeeting(payload: Record<string, unknown>) {
  const { data } = await http.post('/meetings', payload)
  return data as Meeting
}

export async function updateMeeting(meetingNo: string, payload: Record<string, unknown>) {
  const { data } = await http.put(`/meetings/${meetingNo}`, payload)
  return data as Meeting
}

export async function updateMeetingStatusAction(meetingNo: string, action: string) {
  const { data } = await http.post(`/meetings/${meetingNo}/status-action`, { action })
  return data as Meeting
}

export async function deleteMeeting(meetingNo: string) {
  const { data } = await http.delete(`/meetings/${meetingNo}`)
  return data as { id: number; label: string }
}

export async function createTopicInMeeting(meetingNo: string, payload: Record<string, unknown>) {
  const { data } = await http.post(`/meetings/${meetingNo}/topics`, payload)
  return data as Topic
}

export async function saveMeetingMinutes(meetingNo: string, payload: Record<string, string>) {
  const { data } = await http.put(`/meetings/${meetingNo}/minutes`, payload)
  return data as MeetingMinutes
}

export async function updateMeetingLiveState(meetingNo: string, payload: Record<string, unknown>) {
  const { data } = await http.put(`/meetings/${meetingNo}/live`, payload)
  return data as MeetingLiveState
}

export async function getMeetingLiveState(meetingNo: string) {
  const { data } = await http.get(`/meetings/${meetingNo}/live`)
  return data as MeetingLiveState
}

export async function createTopicDecision(meetingNo: string, payload: Record<string, unknown>) {
  const { data } = await http.post(`/meetings/${meetingNo}/decisions`, payload)
  return data as TopicDecision
}

export async function createMeetingActionItem(meetingNo: string, payload: Record<string, unknown>) {
  const { data } = await http.post(`/meetings/${meetingNo}/action-items`, payload)
  return data as MeetingActionItem
}

export async function updateMeetingActionItem(meetingNo: string, itemId: number, payload: Record<string, unknown>) {
  const { data } = await http.put(`/meetings/${meetingNo}/action-items/${itemId}`, payload)
  return data as MeetingActionItem
}

export async function updateMyActionItemStatus(meetingNo: string, itemId: number, status: string) {
  const { data } = await http.patch(`/meetings/${meetingNo}/action-items/${itemId}/status`, { status })
  return data as MeetingActionItem
}
