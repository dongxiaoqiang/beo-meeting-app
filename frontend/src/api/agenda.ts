import { http } from './http'
import type { Meeting, PageResult } from './meetings'

// 议程编排 API，对应旧系统 /agenda 和 /agenda/<meeting_no> 两个页面。
export interface AgendaIndexRow {
  meeting: Meeting
  bound_count: number
  pool_count: number
}

export interface AgendaTopic {
  id: number
  title: string
  category: string
  procurement_scope: string
  owner: string
  background_len: number
  purpose_len: number
  duration_minutes: number
  attachment_count: number
  kind: 'target' | 'open' | 'other'
  workflow_status: string
  present_order: number
  requester: string
  submitted_at?: string | null
  planned_start_at?: string | null
  planned_end_at?: string | null
  readiness: { score: number; missing: string[]; review_passed: boolean }
}

export interface AgendaBoard {
  meeting: {
    meeting_no: string
    title: string
    status: string
    editable: boolean
    updated_at: string
    planned_start_at?: string | null
    planned_end_at?: string | null
    agenda_lock_deadline_at?: string | null
    agenda_locked_at?: string | null
    agenda_lock_at?: string | null
  }
  left_pool: AgendaTopic[]
  right_column: AgendaTopic[]
}

function normalizePageResult<T>(data: unknown, fallbackPageSize = 10): PageResult<T> {
  // 开发期间前后端可能热更新不同步；兼容旧数组返回，避免页面分页结构崩掉。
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

export async function queryAgendaRows(payload: { filters: Record<string, unknown>; page: number; page_size: number }) {
  const { data } = await http.post('/agenda/query', payload)
  return normalizePageResult<AgendaIndexRow>(data, Number(payload.page_size || 10))
}

export async function getAgendaBoard(meetingNo: string) {
  const { data } = await http.get(`/agenda/${meetingNo}`)
  return data as AgendaBoard
}

export async function updateAgenda(meetingNo: string, payload: Record<string, unknown>) {
  const { data } = await http.patch(`/agenda/${meetingNo}`, payload)
  return data as { ok: boolean; updated_at: string; approved_ids: number[]; unbound_ids: number[]; final_order: number[]; skipped: any[] }
}
