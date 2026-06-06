<template>
  <!-- Topic 草稿创建/编辑页，对应旧系统 topics/edit.html。 -->
  <section class="page draft-edit-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><Document /></el-icon> {{ isNew ? '新建 Topic' : form.title || 'Topic 详情' }}</h1>
        <p class="muted">
          <template v-if="isNew">先创建 Topic，可选择同步上传一份材料。</template>
          <template v-else>
            <span class="badge" :class="topic?.workflow_status">{{ topic ? workflowText(topic.workflow_status) : '-' }}</span>
            <span class="draft-header-meta">{{ targetMeetingText }}</span>
          </template>
        </p>
      </div>
      <RouterLink class="btn btn-secondary" to="/topics/drafts"><el-icon class="legacy-icon"><Back /></el-icon> 返回草稿箱</RouterLink>
    </div>

    <div v-if="topic?.review_comment" class="alert alert-info">审批意见：{{ topic.review_comment }}</div>
    <div v-if="!isNew && !editable" class="alert alert-warning topic-readonly-alert">
      当前 Topic 已处于“{{ topic ? workflowText(topic.workflow_status) : '-' }}”状态，基础信息和附件只读。
      <RouterLink v-if="topic?.target_meeting_no" :to="`/meetings/${topic.target_meeting_no}?topic_id=${topic.id}`">查看所在会议</RouterLink>
    </div>

    <div class="card draft-topic-card" :class="{ 'is-loading': loading, 'is-readonly': !isNew && !editable }">
      <div class="draft-topic-workspace">
        <div class="draft-topic-main">
          <form id="topic-editor-form" @submit.prevent="saveTopic('save')">
            <div class="card-title"><el-icon class="legacy-icon"><InfoFilled /></el-icon> Topic 信息</div>
            <div class="grid grid-3">
              <div class="form-group">
                <label>Topic 标题</label>
                <input v-model="form.title" :readonly="!editable" required />
              </div>
              <div class="form-group">
                <label>类别</label>
                <select v-model="form.category" :disabled="!editable">
                  <option v-for="option in topicCategoryOptions" :key="option" :value="option">{{ option }}</option>
                </select>
              </div>
              <div class="form-group">
                <label>采购方向</label>
                <select v-model="form.procurement_scope" :disabled="!editable">
                  <option v-for="option in procurementScopeOptions" :key="option" :value="option">{{ option }}</option>
                </select>
              </div>
              <div class="form-group">
                <label>汇报人</label>
                <input v-model="form.owner" :readonly="!editable" />
              </div>
              <div class="form-group">
                <label>汇报时长</label>
                <div class="duration-stepper duration-stepper-integrated" data-duration-stepper>
                  <button type="button" class="duration-stepper-button" :disabled="!editable" aria-label="减少 5 分钟" @click="adjustDuration(-5)">-</button>
                  <input v-model.number="form.duration_minutes" type="text" inputmode="numeric" pattern="[0-9]*" :readonly="!editable" aria-label="汇报时长分钟数" />
                  <button type="button" class="duration-stepper-button" :disabled="!editable" aria-label="增加 5 分钟" @click="adjustDuration(5)">+</button>
                  <span class="duration-stepper-unit">分钟</span>
                </div>
              </div>
              <div class="form-group">
                <label>申请加入会议</label>
                <select v-model="form.requested_meeting_id" :disabled="!editable">
                  <option :value="null">暂不选择</option>
                  <option v-for="row in meetings" :key="row.id" :value="row.id">
                    {{ row.meeting_no }} | {{ row.title }} | {{ row.meeting_date || '-' }}
                  </option>
                </select>
              </div>
              <div v-if="topic" class="form-group">
                <label>流程状态</label>
                <input :value="workflowText(topic.workflow_status)" readonly />
              </div>
            </div>
            <div class="grid grid-2">
              <div class="form-group">
                <label>背景</label>
                <textarea v-model="form.background" :readonly="!editable"></textarea>
              </div>
              <div class="form-group">
                <label>目的</label>
                <textarea v-model="form.purpose" :readonly="!editable"></textarea>
              </div>
            </div>
          </form>

          <section class="draft-main-section">
            <div class="draft-side-heading">
              <strong><el-icon class="legacy-icon"><Paperclip /></el-icon> Topic 附件</strong>
              <span v-if="topic" class="muted">{{ topic.attachments?.length || 0 }} 个</span>
            </div>
            <template v-if="isNew">
              <div class="form-group">
                <label>可选上传材料</label>
                <div class="draft-create-upload-row">
                  <input id="draft-initial-file" class="visually-hidden-file" type="file" @change="onInitialFileChange" />
                  <label class="file-upload-shell" for="draft-initial-file">
                    <span class="file-upload-button"><el-icon class="legacy-icon"><Upload /></el-icon> 上传</span>
                    <span class="file-upload-name">{{ initialFile?.name || '未选择任何文件' }}</span>
                  </label>
                </div>
              </div>
              <p class="muted draft-meta-line">不上传也可以创建 Topic；支持 PPT、Word、PDF、Excel、PNG、JPG。</p>
            </template>
            <template v-else-if="editable">
              <input id="draft-attachment-file" class="visually-hidden-file" type="file" @change="uploadSelectedAttachment" />
              <label class="file-upload-shell" for="draft-attachment-file">
                <span class="file-upload-button"><el-icon class="legacy-icon"><Upload /></el-icon> 上传</span>
                <span class="file-upload-name">选择文件后自动上传</span>
              </label>
            </template>

            <div v-if="topic" class="attachment-list">
              <div v-for="attachment in topic.attachments || []" :key="attachment.id" class="attachment-row draft-attachment-row">
                <div>
                  <strong>{{ attachment.original_filename }}</strong>
                  <div class="muted">{{ (attachment.effective_file_type || attachment.file_type || 'FILE').toUpperCase() }} | {{ fileSizeText(attachment.file_size) }}</div>
                </div>
                <div class="split-actions">
                  <button v-if="attachment.can_preview_inline" class="btn btn-outline btn-sm" type="button" @click="openPreview(attachment)">
                    <el-icon class="legacy-icon"><View /></el-icon> 预览
                  </button>
                  <a class="btn btn-sm" :href="attachmentDownloadUrl(attachment.id)" target="_blank"><el-icon class="legacy-icon"><Download /></el-icon> 下载</a>
                  <button v-if="editable" class="btn btn-secondary btn-sm" type="button" @click="removeAttachment(attachment.id)">
                    <el-icon class="legacy-icon"><Delete /></el-icon> 删除
                  </button>
                </div>
              </div>
              <div v-if="!(topic.attachments || []).length" class="draft-empty-state">还没有上传附件。</div>
            </div>
          </section>
        </div>

        <aside class="draft-topic-side">
          <section class="draft-action-panel">
            <div class="draft-side-heading">
              <strong><el-icon class="legacy-icon"><Lock /></el-icon> 流程状态</strong>
              <span class="badge" :class="topic?.workflow_status || 'draft'">{{ topic ? workflowText(topic.workflow_status) : '新建' }}</span>
            </div>
            <template v-if="isNew">
              <p class="muted draft-meta-line">创建 Topic 后可继续上传附件、授权查看并提交审批。</p>
              <button class="btn btn-success" type="submit" form="topic-editor-form"><el-icon class="legacy-icon"><Plus /></el-icon> 创建 Topic</button>
            </template>
            <template v-else-if="topic && editable">
              <div class="draft-completeness-summary">
                <div class="readiness-line">
                  <span class="agenda-readiness" :class="readinessClass(readiness.score || 0)">完善度 {{ readiness.score || 0 }}</span>
                </div>
                <div class="readiness-bar"><span :style="{ width: `${readiness.score || 0}%` }"></span></div>
                <p class="muted draft-meta-line">待补充：{{ missingText }}</p>
              </div>
              <p class="muted draft-meta-line">保存草稿可继续补充材料；提交审批会先保存当前信息。</p>
              <div class="draft-action-buttons">
                <button class="btn btn-success" type="button" :disabled="saving" @click="saveTopic('save')"><el-icon class="legacy-icon"><Check /></el-icon> 保存草稿</button>
                <button v-if="canSubmit" class="btn" type="button" :disabled="saving" @click="saveTopic('submit')"><el-icon class="legacy-icon"><Promotion /></el-icon> 提交审批</button>
                <RouterLink v-if="topic.workflow_status === 'approved' && topic.target_meeting_no" class="btn btn-outline" :to="`/meetings/${topic.target_meeting_no}?topic_id=${topic.id}`">
                  <el-icon class="legacy-icon"><Tickets /></el-icon> 查看会议
                </RouterLink>
              </div>
            </template>
            <template v-else-if="topic?.workflow_status === 'submitted' && topic.created_by === auth.user?.id">
              <p class="muted draft-meta-line">Topic 已提交审批，审批前可撤回修改。</p>
              <button class="btn btn-secondary" type="button" @click="withdrawCurrent"><el-icon class="legacy-icon"><Back /></el-icon> 撤回申请</button>
            </template>
            <template v-else-if="topic?.workflow_status === 'approved' && topic.target_meeting_no">
              <p class="readonly-state-copy">Topic 已进入会议议程，当前页面用于查看归档信息。</p>
              <RouterLink class="btn btn-outline" :to="`/meetings/${topic.target_meeting_no}?topic_id=${topic.id}`"><el-icon class="legacy-icon"><Tickets /></el-icon> 查看会议</RouterLink>
            </template>
            <p v-else class="readonly-state-copy">当前状态仅可查看，不能继续修改基础信息或材料。</p>
          </section>

          <section class="draft-side-section">
            <div class="draft-side-heading">
              <strong><el-icon class="legacy-icon"><Lock /></el-icon> 授权查看</strong>
              <span v-if="!isNew" class="muted">{{ shareState.shares.length }} 人</span>
            </div>
            <template v-if="isNew">
              <div class="draft-empty-state">创建 Topic 后可授权其他用户查看。</div>
            </template>
            <template v-else-if="shareState.can_manage">
              <p class="muted draft-meta-line">默认仅创建人和系统管理员可见。</p>
              <form class="draft-share-form" @submit.prevent="grantShare">
                <UserRemoteSelect v-model="shareUserId" empty-text="选择用户" :exclude-ids="sharedUserIds" />
                <button class="btn btn-sm" type="submit"><el-icon class="legacy-icon"><Plus /></el-icon> 授权</button>
              </form>
              <div class="attachment-list">
                <div v-for="share in shareState.shares" :key="share.user_id" class="attachment-row draft-attachment-row">
                  <div>
                    <strong>{{ share.user?.display_name || '-' }}</strong>
                    <div class="muted">{{ share.user?.username || '' }} | 授权时间 {{ formatDateTime(share.created_at) }}</div>
                  </div>
                  <button class="btn btn-secondary btn-sm" type="button" @click="revokeShare(share.user_id)"><el-icon class="legacy-icon"><Delete /></el-icon> 撤销</button>
                </div>
                <div v-if="!shareState.shares.length" class="draft-empty-state">尚未授权任何用户。</div>
              </div>
            </template>
            <div v-else class="draft-empty-state">你拥有查看权限。</div>
          </section>
        </aside>
      </div>
    </div>

    <div class="preview-modal" :class="{ open: previewDialog.open }" :aria-hidden="!previewDialog.open">
      <div class="preview-modal-backdrop" @click="closePreview"></div>
      <div class="preview-modal-dialog" role="dialog" aria-modal="true" aria-labelledby="draft-preview-title">
        <div class="preview-modal-header">
          <div>
            <div class="preview-modal-kicker">附件预览</div>
            <h2 id="draft-preview-title">{{ previewDialog.filename }}</h2>
          </div>
          <button class="btn btn-secondary btn-sm" type="button" @click="closePreview"><el-icon class="legacy-icon"><Close /></el-icon> 关闭</button>
        </div>
        <div class="preview-modal-body">
          <iframe :src="previewDialog.url" title="附件预览"></iframe>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Back, Check, Close, Delete, Document, Download, InfoFilled, Lock, Paperclip, Plus, Promotion, Tickets, Upload, View } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { attachmentDownloadUrl, deleteAttachment, getAttachmentPreviewUrl, uploadAttachment } from '../api/attachments'
import { listMeetingCandidates, type MeetingCandidate } from '../api/meetings'
import type { Attachment, Topic } from '../api/meetings'
import { createDraft, getTopic, revokeTopicShare, shareTopic, submitTopic, updateTopic, withdrawTopic, type TopicShareState } from '../api/topics'
import UserRemoteSelect from '../components/UserRemoteSelect.vue'
import { useAuthStore } from '../stores/auth'
import { formatDateTime, workflowText } from '../utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const loading = ref(false)
const saving = ref(false)
const topic = ref<Topic | null>(null)
const meetings = ref<MeetingCandidate[]>([])
const initialFile = ref<File | null>(null)
const shareUserId = ref<number | null>(null)
const readiness = reactive<Record<string, any>>({ score: 0, missing: [] })
const shareState = reactive<TopicShareState>({ shares: [], candidates: [], can_manage: false })
const previewDialog = reactive({ open: false, filename: '', url: '' })
const procurementScopeOptions = ['TPE', 'TPM', 'BEP', 'IDP']
const topicCategoryOptions = ['提案', '决策']
const form = reactive({
  title: '',
  category: '提案',
  procurement_scope: 'IDP',
  owner: '',
  background: '',
  purpose: '',
  duration_minutes: 15,
  requested_meeting_id: null as number | null,
  status: 'pending'
})

const isNew = computed(() => !route.params.topicId)
const editable = computed(() => {
  if (isNew.value) return true
  if (!topic.value) return false
  const owns = topic.value.created_by === auth.user?.id
  const admin = auth.user?.role === 'admin'
  return (owns || admin) && ['draft', 'rejected', 'withdrawn'].includes(topic.value.workflow_status)
})
const canSubmit = computed(() => Boolean(topic.value && topic.value.created_by === auth.user?.id && ['draft', 'rejected', 'withdrawn'].includes(topic.value.workflow_status)))
const targetMeetingText = computed(() => {
  if (topic.value?.target_meeting_no) return `目标会议 ${topic.value.target_meeting_no} | ${topic.value.target_meeting_title || ''}`.trim()
  if (topic.value?.requested_meeting_id || topic.value?.meeting_id) return '已选择目标会议'
  return '暂未选择目标会议'
})
const missingText = computed(() => {
  const missing = readiness.missing || []
  return Array.isArray(missing) && missing.length ? missing.join('、') : '无'
})
const sharedUserIds = computed(() => shareState.shares.map((share) => share.user_id))

function fillTopic(nextTopic: Topic) {
  topic.value = nextTopic
  Object.assign(form, {
    title: nextTopic.title,
    category: nextTopic.category || '提案',
    procurement_scope: nextTopic.procurement_scope || 'IDP',
    owner: nextTopic.owner || auth.user?.display_name || '',
    background: nextTopic.background || '',
    purpose: nextTopic.purpose || '',
    duration_minutes: nextTopic.duration_minutes || 15,
    requested_meeting_id: nextTopic.requested_meeting_id || null,
    status: nextTopic.status || 'pending'
  })
}

function applyShareState(nextState: TopicShareState) {
  shareState.shares = nextState.shares || []
  shareState.candidates = nextState.candidates || []
  shareState.can_manage = Boolean(nextState.can_manage)
}

function readinessClass(score: number) {
  return score >= 70 ? 'ready' : score >= 40 ? 'preparing' : 'risk'
}

function fileSizeText(size: number) {
  if (!size) return '-'
  return `${(size / 1024).toFixed(1)} KB`
}

function adjustDuration(delta: number) {
  form.duration_minutes = Math.min(180, Math.max(5, Number(form.duration_minutes || 15) + delta))
}

function onInitialFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  initialFile.value = input.files?.[0] || null
}

function payload() {
  return {
    title: form.title,
    category: form.category,
    procurement_scope: form.procurement_scope,
    owner: form.owner,
    background: form.background,
    purpose: form.purpose,
    duration_minutes: form.duration_minutes,
    requested_meeting_id: form.requested_meeting_id,
    status: form.status
  }
}

async function saveTopic(action: 'save' | 'submit') {
  saving.value = true
  try {
    let current = topic.value
    if (isNew.value) {
      current = await createDraft(payload())
      if (initialFile.value) await uploadAttachment(current.id, initialFile.value)
      ElMessage.success('Topic 已创建')
      await router.replace(`/topics/drafts/${current.id}/edit`)
      return
    }
    if (!current) return
    current = await updateTopic(current.id, payload())
    if (action === 'submit') {
      current = await submitTopic(current.id, form.requested_meeting_id)
      ElMessage.success('Topic 已提交')
    } else {
      ElMessage.success('Topic 已保存')
    }
    await loadTopic()
  } finally {
    saving.value = false
  }
}

async function withdrawCurrent() {
  if (!topic.value) return
  await withdrawTopic(topic.value.id)
  ElMessage.success('Topic 已撤回')
  await loadTopic()
}

async function uploadSelectedAttachment(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !topic.value) return
  await uploadAttachment(topic.value.id, file)
  ElMessage.success('附件已上传')
  input.value = ''
  await loadTopic()
}

async function removeAttachment(attachmentId: number) {
  await ElMessageBox.confirm('确认删除该附件？', '删除确认', { type: 'warning' })
  await deleteAttachment(attachmentId)
  ElMessage.success('附件已删除')
  await loadTopic()
}

async function openPreview(attachment: Attachment) {
  previewDialog.filename = attachment.original_filename
  previewDialog.url = await getAttachmentPreviewUrl(attachment.id)
  previewDialog.open = true
  document.body.classList.add('modal-open')
}

function closePreview() {
  previewDialog.open = false
  document.body.classList.remove('modal-open')
}

async function grantShare() {
  if (!topic.value || !shareUserId.value) return
  await shareTopic(topic.value.id, shareUserId.value)
  ElMessage.success('Topic 授权已保存')
  shareUserId.value = null
  await loadTopic()
}

async function revokeShare(userId: number) {
  if (!topic.value) return
  await revokeTopicShare(topic.value.id, userId)
  ElMessage.success('Topic 授权已撤销')
  await loadTopic()
}

async function loadMeetings() {
  meetings.value = await listMeetingCandidates(200)
}

async function loadTopic() {
  if (isNew.value) {
    topic.value = null
    Object.assign(form, { owner: auth.user?.display_name || '' })
    return
  }
  loading.value = true
  try {
    const detail = await getTopic(Number(route.params.topicId))
    fillTopic(detail.topic)
    Object.assign(readiness, detail.readiness || { score: 0, missing: [] })
    applyShareState(detail.share_state)
  } finally {
    loading.value = false
  }
}

watch(() => route.params.topicId, loadTopic)

onMounted(async () => {
  await Promise.all([loadMeetings(), loadTopic()])
})
</script>
