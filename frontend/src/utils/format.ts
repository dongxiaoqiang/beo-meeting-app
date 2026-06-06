// 页面展示层格式化工具，集中维护状态文案和审计动作中文名称。
const actionLabels: Record<string, string> = {
  login: '登录',
  logout: '登出',
  create_meeting: '创建会议',
  update_meeting: '更新会议',
  delete_meeting: '删除会议',
  create_topic: '创建 Topic',
  create_topic_draft: '创建 Topic',
  create_meeting_topic: '创建 Topic',
  update_topic: '更新 Topic',
  delete_topic: '删除 Topic',
  submit_topic: '提交 Topic',
  withdraw_topic: '撤回 Topic',
  approve_topic: '通过 Topic',
  reject_topic: '驳回 Topic',
  share_topic: '共享 Topic',
  revoke_topic_share: '撤销 Topic 共享',
  reorder_topic: '调整 Topic 顺序',
  update_agenda: '更新会议议程',
  upload_attachment: '上传附件',
  delete_attachment: '删除附件',
  download_attachment: '下载附件',
  preview_attachment: '预览附件',
  review_material: '材料 Review',
  update_minutes: '保存会议纪要',
  update_live_state: '更新会中状态',
  create_topic_decision: '记录 Topic 决议',
  create_action_item: '创建行动项',
  update_action_item: '更新行动项',
  update_my_action_item_status: '更新我的行动项状态',
  create_user: '创建用户',
  update_user: '更新用户',
  delete_user: '删除用户',
  reset_user_password: '重置密码',
  reset_password: '重置密码',
  create_group: '创建用户组',
  update_group: '更新用户组',
  delete_group: '删除用户组',
  update_config: '更新系统配置',
  create_knowhow: '新增 know-how',
  update_knowhow: '更新 know-how',
  delete_knowhow: '删除 know-how',
  create_ai_prompt: '新增 AI 提示词模板',
  update_ai_prompt: '更新 AI 提示词模板',
  delete_ai_prompt: '删除 AI 提示词模板'
}

export function actionText(action: string) {
  return actionLabels[action] || action
}

const chinaTimeZone = 'Asia/Shanghai'

function pad(input: number | string) {
  return String(input).padStart(2, '0')
}

function naiveDateTimeParts(value: string) {
  if (/(?:z|[+-]\d{2}:?\d{2})$/i.test(value)) return null
  const match = value.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}):(\d{2}))?/)
  if (!match) return null
  return {
    year: match[1],
    month: match[2],
    day: match[3],
    hour: match[4] || '00',
    minute: match[5] || '00'
  }
}

function chinaDateParts(date: Date) {
  const parts = new Intl.DateTimeFormat('zh-CN', {
    timeZone: chinaTimeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false
  }).formatToParts(date)
  const valueOf = (type: string) => parts.find((part) => part.type === type)?.value || ''
  return {
    year: valueOf('year'),
    month: valueOf('month'),
    day: valueOf('day'),
    hour: valueOf('hour') === '24' ? '00' : valueOf('hour'),
    minute: valueOf('minute')
  }
}

export function formatDateTime(value?: string | null) {
  if (!value) return '-'
  const naiveParts = naiveDateTimeParts(value)
  if (naiveParts) {
    return `${naiveParts.year}-${naiveParts.month}-${naiveParts.day} ${naiveParts.hour}:${naiveParts.minute}`
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const parts = chinaDateParts(date)
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}`
}

export function statusText(value?: string) {
  return ({
    draft: '草稿',
    preparing: '准备中',
    agenda_locked: '议程已锁定',
    in_progress: '会议中',
    completed: '已完成',
    cancelled: '已取消'
  } as Record<string, string>)[value || ''] || value || '-'
}

export function workflowText(value?: string) {
  return ({ draft: '草稿', submitted: '已提交', approved: '已通过', rejected: '已驳回', withdrawn: '已撤回' } as Record<string, string>)[value || ''] || value || '-'
}

export function topicStatusText(value?: string) {
  const normalized = value === 'done' || value === 'closed' ? 'presented' : value
  return ({
    pending: '待准备',
    ready: '已就绪',
    scheduled: '已排程',
    presenting: '汇报中',
    presented: '已汇报',
    follow_up: '待跟踪',
    closed: '已关闭',
    skipped: '已跳过'
  } as Record<string, string>)[normalized || ''] || normalized || '-'
}

export function formatDate(value?: string | null) {
  if (!value) return '-'
  const naiveParts = naiveDateTimeParts(value)
  if (naiveParts) {
    return `${naiveParts.year}-${naiveParts.month}-${naiveParts.day}`
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const parts = chinaDateParts(date)
  return `${parts.year}-${parts.month}-${parts.day}`
}

export function formatTime(value?: string | null) {
  if (!value) return '-'
  const naiveParts = naiveDateTimeParts(value)
  if (naiveParts) {
    return `${naiveParts.hour}:${naiveParts.minute}`
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const parts = chinaDateParts(date)
  return `${parts.hour}:${parts.minute}`
}

export function meetingTimeText(meeting?: { meeting_date?: string; planned_start_at?: string | null; planned_end_at?: string | null } | null) {
  if (!meeting) return '-'
  if (meeting.planned_start_at) {
    const end = meeting.planned_end_at ? `-${formatTime(meeting.planned_end_at)}` : ''
    return `${formatDate(meeting.planned_start_at)} ${formatTime(meeting.planned_start_at)}${end}`
  }
  return meeting.meeting_date || '-'
}

export function actionStatusText(value?: string) {
  return ({ todo: '待处理', doing: '进行中', done: '已完成', overdue: '已逾期', closed: '已关闭' } as Record<string, string>)[value || ''] || value || '-'
}
