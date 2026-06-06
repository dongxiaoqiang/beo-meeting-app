import { http } from './http'

// 登录和个人中心 API，Token 写入由 Pinia Store 统一处理。
export interface LoginPayload {
  username: string
  password: string
}

export interface UserProfile {
  id: number
  username: string
  display_name: string
  email?: string | null
  dept?: string | null
  role: string
  enabled: boolean
  group?: { id: number; code: string; name: string; is_admin_group: boolean } | null
}

export async function login(payload: LoginPayload) {
  const { data } = await http.post('/auth/login', payload)
  return data as { access_token: string; user: UserProfile }
}

export async function currentUser() {
  const { data } = await http.get('/auth/me')
  return data as UserProfile
}

export async function updateProfile(payload: { display_name: string; email: string; dept: string }) {
  const { data } = await http.put('/auth/profile', payload)
  return data as UserProfile
}

export async function changePassword(payload: { old_password: string; new_password: string; confirm_password: string }) {
  const { data } = await http.post('/auth/change-password', payload)
  return data
}
