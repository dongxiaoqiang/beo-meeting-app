import { http } from './http'

// 站内通知 API：页面只关心已读状态和跳转链接，统一响应拆包仍由 http 拦截器处理。
export interface EmailNotificationDelivery {
  id: number
  recipient?: string | null
  status: 'pending' | 'sent' | 'skipped' | 'failed' | string
  provider_message_id?: string | null
  error_message?: string | null
  sent_at?: string | null
  created_at: string
}

export interface NotificationItem {
  id: number
  user_id: number
  title: string
  content?: string | null
  category: string
  target_type?: string | null
  target_id?: number | null
  target_label?: string | null
  link?: string | null
  read_at?: string | null
  created_at: string
  email_deliveries?: EmailNotificationDelivery[]
}

export interface NotificationPage {
  items: NotificationItem[]
  total: number
  page: number
  page_size: number
  unread_count: number
}

export async function queryNotifications(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/notifications/query', payload)
  const items = Array.isArray(data?.items) ? data.items : []
  return {
    items,
    total: Number(data?.total ?? items.length),
    page: Number(data?.page ?? payload.page ?? 1),
    page_size: Number(data?.page_size ?? payload.page_size ?? 10),
    unread_count: Number(data?.unread_count ?? 0)
  } as NotificationPage
}

export async function getUnreadCount() {
  const { data } = await http.get('/notifications/unread-count', { headers: { 'X-Silent-Loading': '1' } })
  return data as { unread_count: number }
}

export async function markNotificationRead(notificationId: number) {
  const { data } = await http.put(`/notifications/${notificationId}/read`)
  return data as NotificationItem
}

export async function markAllNotificationsRead() {
  const { data } = await http.put('/notifications/read-all')
  return data as { updated: number }
}

export async function generateActionItemReminders() {
  const { data } = await http.post('/notifications/action-item-reminders')
  return data as { created: number }
}

export async function generateMeetingReminders() {
  const { data } = await http.post('/notifications/meeting-reminders')
  return data as { created: number }
}
