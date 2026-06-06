import { http } from './http'

// 通用用户选项 API，供行动项负责人、通知收件人等业务表单复用。
export interface UserOption {
  id: number
  username: string
  display_name: string
  email?: string | null
  dept?: string | null
  group_name?: string | null
}

export interface UserOptionQuery {
  q?: string
  limit?: number
  ids?: number[]
}

export async function listUserOptions(params: UserOptionQuery = {}) {
  // ids 用于编辑页已选值回显；后端会把这些用户额外合并到候选结果中。
  const { data } = await http.get('/users/options', {
    params: {
      q: params.q || '',
      limit: params.limit || 30,
      ids: params.ids?.length ? params.ids.join(',') : ''
    }
  })
  return data as UserOption[]
}
