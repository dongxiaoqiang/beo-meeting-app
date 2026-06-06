import { http } from './http'
import type { Attachment } from './meetings'

// 附件 API 统一处理上传、预览、下载和删除，页面不拼接后端真实存储路径。
export async function uploadAttachment(topicId: number, file: File) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await http.post(`/topics/${topicId}/attachments`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  })
  return data as Attachment
}

export function attachmentDownloadUrl(attachmentId: number) {
  return `/api/attachments/${attachmentId}/download?access_token=${encodeURIComponent(localStorage.getItem('beo_access_token') || '')}`
}

export function attachmentPreviewUrl(attachmentId: number) {
  return `/api/attachments/${attachmentId}/preview?access_token=${encodeURIComponent(localStorage.getItem('beo_access_token') || '')}`
}

export async function getAttachmentPreviewUrl(attachmentId: number) {
  // kkFileView 预览地址由后端生成，前端不暴露 public_base_url、访问参数和文件名编码细节。
  const token = localStorage.getItem('beo_access_token') || ''
  const { data } = await http.get(`/attachments/${attachmentId}/preview-url`, { params: { access_token: token } })
  return (data as { preview_url: string }).preview_url
}

export async function deleteAttachment(attachmentId: number) {
  await http.delete(`/attachments/${attachmentId}`)
}
