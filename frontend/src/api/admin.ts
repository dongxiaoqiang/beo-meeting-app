import { http } from './http'
import type { UserProfile } from './auth'

// 管理端 API 契约集中在这里，页面只关心业务对象，不直接处理统一响应外壳。
export interface Group {
  id: number
  code: string
  name: string
  is_admin_group: boolean
  member_count?: number | null
}

export interface AuditLog {
  id: number
  user_id?: number | null
  username_snapshot?: string | null
  display_name_snapshot?: string | null
  role_snapshot?: string | null
  action: string
  target_type?: string | null
  target_id?: number | null
  target_label?: string | null
  request_method?: string | null
  request_path?: string | null
  ip_address?: string | null
  user_agent?: string | null
  metadata_json?: Record<string, unknown> | null
  created_at: string
}

export interface MeetingReadinessConfig {
  weights: {
    meeting_info: number
    topic_completeness: number
  }
  thresholds: ScoringThresholds
}

export interface TopicCompletenessRule {
  weights: {
    basic_info: number
    background_purpose: number
    attachment: number
    review: number
  }
  thresholds: ScoringThresholds
}

export interface ScoringThresholds {
  ready: number
  mostly_ready: number
  preparing: number
}

export interface TopicCompletenessConfig {
  rules: Record<string, TopicCompletenessRule>
}

export interface SystemConfig {
  meeting_readiness: MeetingReadinessConfig
  topic_completeness: TopicCompletenessConfig
  procurement_scopes: string[]
}

export interface ActivityTrend {
  date: string
  active_users: number
  operations: number
  active_percent: number
  operation_percent: number
  line_x: number
  line_y: number
  max_active: number
  max_operations: number
}

export interface ActivityUser {
  user_id: number
  username_snapshot?: string | null
  display_name_snapshot?: string | null
  role_snapshot?: string | null
  operation_count: number
  last_active: string
}

export interface ActivityModule {
  module: string
  click_count: number
  active_users: number
}

export interface ActivityFeature {
  feature_key: string
  feature_name: string
  module: string
  click_count: number
  active_users: number
}

export interface ActivityRoute {
  route_path: string
  click_count: number
  active_users: number
}

export interface ActivityRole {
  role: string
  click_count: number
  active_users: number
}

export interface ActivityHour {
  hour: number
  click_count: number
}

export interface ActivitySummary {
  dau: number
  mau: number
  total_active_users: number
  today_operations: number
  month_operations: number
  total_operations: number
  last_7_days_operations?: number
  last_7_days_active_users?: number
  daily_trends: ActivityTrend[]
  trend_totals: { active_users: number; operations: number; peak_date?: string | null }
  top_users: ActivityUser[]
  top_modules?: ActivityModule[]
  top_features?: ActivityFeature[]
  top_routes?: ActivityRoute[]
  role_distribution?: ActivityRole[]
  hourly_distribution?: ActivityHour[]
}

export interface AdminDashboard {
  meeting_count: number
  topic_count: number
  pending_count: number
  user_count: number
  operations: {
    upcoming_meetings: number
    meetings_without_time: number
    approval_backlog: number
    open_action_items: number
    overdue_action_items: number
  }
  activity: ActivitySummary
  recent_logs: AuditLog[]
}

export const emptyActivitySummary: ActivitySummary = {
  dau: 0,
  mau: 0,
  total_active_users: 0,
  today_operations: 0,
  month_operations: 0,
  total_operations: 0,
  last_7_days_operations: 0,
  last_7_days_active_users: 0,
  daily_trends: [],
  trend_totals: { active_users: 0, operations: 0, peak_date: null },
  top_users: [],
  top_modules: [],
  top_features: [],
  top_routes: [],
  role_distribution: [],
  hourly_distribution: []
}

export const emptyAdminDashboard: AdminDashboard = {
  meeting_count: 0,
  topic_count: 0,
  pending_count: 0,
  user_count: 0,
  operations: {
    upcoming_meetings: 0,
    meetings_without_time: 0,
    approval_backlog: 0,
    open_action_items: 0,
    overdue_action_items: 0
  },
  activity: emptyActivitySummary,
  recent_logs: []
}

function normalizeAdminDashboard(data: Partial<AdminDashboard> | null | undefined): AdminDashboard {
  // 管理首页属于导航入口页，接口升级或异常返回局部字段时也不能让整页崩掉。
  return {
    ...emptyAdminDashboard,
    ...(data || {}),
    operations: {
      ...emptyAdminDashboard.operations,
      ...(data?.operations || {})
    },
    activity: {
      ...emptyActivitySummary,
      ...(data?.activity || {}),
      trend_totals: {
        ...emptyActivitySummary.trend_totals,
        ...(data?.activity?.trend_totals || {})
      },
      daily_trends: data?.activity?.daily_trends || [],
      top_users: data?.activity?.top_users || [],
      top_modules: data?.activity?.top_modules || [],
      top_features: data?.activity?.top_features || [],
      top_routes: data?.activity?.top_routes || [],
      role_distribution: data?.activity?.role_distribution || [],
      hourly_distribution: data?.activity?.hourly_distribution || []
    },
    recent_logs: data?.recent_logs || []
  }
}

export async function getAdminDashboard() {
  const { data } = await http.get('/admin/dashboard')
  return normalizeAdminDashboard(data as Partial<AdminDashboard>)
}

export async function getAdminActivity() {
  const { data } = await http.get('/admin/activity')
  return data as ActivitySummary
}

export async function recordActivityEvent(payload: Record<string, unknown>) {
  const { data } = await http.post('/admin/activity/events', payload, {
    headers: { 'X-Silent-Loading': '1' }
  })
  return data as { id: number }
}

export async function queryUsersPage(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/admin/users/query', payload)
  return data as { items: UserProfile[]; total: number; page: number; page_size: number }
}

export async function createUser(payload: Record<string, unknown>) {
  const { data } = await http.post('/admin/users', payload)
  return data as UserProfile
}

export async function updateUser(userId: number, payload: Record<string, unknown>) {
  const { data } = await http.put(`/admin/users/${userId}`, payload)
  return data as UserProfile
}

export async function resetUserPassword(userId: number, password: string) {
  const { data } = await http.post(`/admin/users/${userId}/password`, { password })
  return data as UserProfile
}

export async function deleteUser(userId: number) {
  const { data } = await http.delete(`/admin/users/${userId}`)
  return data as { id: number; username: string }
}

export async function listGroups() {
  const { data } = await http.get('/admin/groups')
  return data as Group[]
}

export async function createGroup(payload: Record<string, unknown>) {
  const { data } = await http.post('/admin/groups', payload)
  return data as Group
}

export async function updateGroup(groupId: number, payload: Record<string, unknown>) {
  const { data } = await http.put(`/admin/groups/${groupId}`, payload)
  return data as Group
}

export async function deleteGroup(groupId: number) {
  const { data } = await http.delete(`/admin/groups/${groupId}`)
  return data as { id: number; name: string; member_count: number }
}

export async function queryAuditLogs(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/admin/audit-logs/query', payload)
  return data as { items: AuditLog[]; total: number; page: number; page_size: number }
}

export async function getSystemConfig() {
  const { data } = await http.get('/admin/config')
  return data as SystemConfig
}

export async function updateMeetingReadinessConfig(payload: MeetingReadinessConfig) {
  const { data } = await http.put('/admin/config/meeting-readiness', payload)
  return data as MeetingReadinessConfig
}

export async function updateTopicCompletenessConfig(scope: string, payload: TopicCompletenessRule) {
  const { data } = await http.put(`/admin/config/topic-completeness/${scope}`, payload)
  return data as TopicCompletenessConfig
}
