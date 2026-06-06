<template>
  <!-- 会中模式页：围绕“材料展示 + 计时提醒 + 现场记录”组织主持人工作台。 -->
  <section class="page live-meeting-page" :class="{ 'is-loading': loading }">
    <div
      v-if="presentation.open"
      ref="presentationEl"
      class="material-presentation"
      :class="[timerToneClass, { 'controls-hidden': !presentationControlsVisible && !presentationTimerVisible && !presentationNoteOpen }]"
      role="dialog"
      aria-modal="true"
      aria-label="材料全屏汇报"
      @mousemove="showPresentationControls"
      @click="showPresentationControls"
    >
      <div class="presentation-topic-chip" :class="{ hidden: !presentationControlsVisible }">
        <span>{{ detail?.meeting.meeting_no || '-' }} · Topic {{ currentTopic?.present_order || '-' }}</span>
        <strong>{{ currentTopic?.title || '请选择 Topic' }}</strong>
        <small>{{ currentTopic?.owner || '未指定汇报人' }} · {{ currentTopic?.duration_minutes || 15 }} 分钟</small>
      </div>

      <div class="presentation-timer-floating" :class="[timerToneClass, { running: isTimerRunning, hidden: !presentationTimerVisible }]">
        <span>{{ timerHint }}</span>
        <strong>{{ timerText }}</strong>
        <div class="live-timer-progress">
          <i :style="{ width: `${timerProgressPercent}%` }"></i>
        </div>
      </div>

      <div class="presentation-floating-actions" :class="{ hidden: !presentationControlsVisible }">
        <button class="btn btn-outline btn-sm" type="button" :disabled="!previousAttachment" @click="presentAttachment(previousAttachment)">上一份</button>
        <button class="btn btn-outline btn-sm" type="button" :disabled="!nextAttachment" @click="presentAttachment(nextAttachment)">下一份</button>
        <a v-if="presentation.downloadUrl" class="btn btn-sm" :href="presentation.downloadUrl" target="_blank" rel="noreferrer">下载</a>
        <button v-if="canOperateLive && !shouldShowActualDuration" class="btn btn-outline btn-sm" type="button" @click="toggleTimerFromPresentation">{{ isTimerRunning ? '暂停' : '开始' }}</button>
        <button v-if="canOperateLive && currentTopic && !shouldShowActualDuration" class="btn btn-success btn-sm" type="button" :disabled="!canFinishCurrentTopic" @click="finishCurrentTopic">完成</button>
        <button class="btn btn-secondary btn-sm" type="button" @click="closePresentation()">退出</button>
      </div>

      <main class="material-presentation-stage">
        <template v-if="presentation.previewUrl">
          <iframe :src="presentation.previewUrl" title="材料全屏汇报"></iframe>
        </template>
        <div v-else class="topic-presentation-fallback">
          <span class="badge">{{ currentTopic?.category || '提案' }} · {{ currentTopic?.procurement_scope || 'IDP' }}</span>
          <h2>{{ currentTopic?.title || '暂无 Topic' }}</h2>
          <dl>
            <dt>背景</dt>
            <dd>{{ currentTopic?.background || '-' }}</dd>
            <dt>目的</dt>
            <dd>{{ currentTopic?.purpose || '-' }}</dd>
            <dt>材料状态</dt>
            <dd>{{ currentTopicReadinessText }}</dd>
          </dl>
        </div>
      </main>

      <button
        v-if="canOperateLive"
        class="presentation-note-toggle"
        :class="{ active: presentationNoteOpen }"
        type="button"
        @click="togglePresentationDrawer"
      >
        <span>现场记录</span>
        <strong>{{ currentDecisions.length + currentActionItems.length }}</strong>
      </button>

      <aside v-if="canOperateLive && presentationNoteOpen" class="presentation-note-drawer" aria-label="材料全屏现场记录">
        <div class="presentation-note-head">
          <strong>当前 Topic 记录</strong>
          <button class="icon-btn" type="button" title="关闭记录面板" @click="togglePresentationDrawer">×</button>
        </div>
        <div class="presentation-note-tabs">
          <button class="btn btn-outline btn-sm" type="button" :class="{ active: presentationNoteMode === 'decision' }" @click="togglePresentationNote('decision')">记决议</button>
          <button class="btn btn-outline btn-sm" type="button" :class="{ active: presentationNoteMode === 'action' }" @click="togglePresentationNote('action')">建行动项</button>
          <button class="btn btn-outline btn-sm" type="button" :class="{ active: presentationNoteMode === 'minutes' }" @click="togglePresentationNote('minutes')">补纪要</button>
        </div>
        <form v-if="presentationNoteMode === 'decision'" class="presentation-note-form" @submit.prevent="saveDecision">
          <select v-model="decisionForm.result">
            <option value="recorded">记录</option>
            <option value="approved">通过</option>
            <option value="rejected">驳回</option>
            <option value="pending">待补充</option>
          </select>
          <textarea v-model="decisionForm.content" placeholder="记录当前材料对应的现场决议"></textarea>
          <button class="btn btn-success btn-sm" type="submit">保存决议</button>
        </form>
        <form v-if="presentationNoteMode === 'action'" class="presentation-note-form" @submit.prevent="saveActionItem">
          <input v-model="actionForm.title" placeholder="行动项标题" />
          <UserRemoteSelect v-model="actionForm.owner_user_id" empty-text="负责人" @selected="syncActionOwnerFromSelected" />
          <input v-model="actionForm.due_at" type="datetime-local" />
          <textarea v-model="actionForm.description" placeholder="行动说明"></textarea>
          <button class="btn btn-success btn-sm" type="submit">创建行动项</button>
        </form>
        <form v-if="presentationNoteMode === 'minutes'" class="presentation-note-form" @submit.prevent="saveMinutes">
          <textarea v-model="minutesForm.summary" placeholder="现场纪要补充"></textarea>
          <button class="btn btn-success btn-sm" type="submit">保存纪要</button>
        </form>
      </aside>
    </div>

    <div class="card live-header-card">
      <div class="page-header" style="margin-bottom: 0;">
        <div>
          <h1>
            <el-icon class="legacy-icon icon-title"><Calendar /></el-icon>
            {{ detail?.meeting.meeting_no || '会中模式' }}
            <span v-if="detail?.meeting.status" class="badge" :class="detail.meeting.status">{{ statusText(detail.meeting.status) }}</span>
          </h1>
          <p class="muted">{{ detail?.meeting.title || '-' }} | {{ meetingTimeText(detail?.meeting) }} | {{ detail?.meeting.location_text || '-' }}</p>
        </div>
        <div v-if="canControlLive" class="page-header-actions">
          <button v-if="detail?.meeting.status === 'agenda_locked'" class="btn btn-success" type="button" @click="runMeetingAction('start_meeting')">开始会议</button>
          <button v-if="detail?.meeting.status === 'in_progress'" class="btn btn-outline" type="button" @click="runMeetingAction('end_meeting')">结束会议</button>
          <button class="btn btn-outline" type="button" @click="startPresentation()">材料全屏</button>
          <RouterLink class="btn btn-secondary" :to="`/meetings/${meetingNo}`">返回详情</RouterLink>
        </div>
        <div v-else class="page-header-actions">
          <RouterLink class="btn btn-secondary" :to="`/meetings/${meetingNo}`">返回详情</RouterLink>
        </div>
      </div>
      <div v-if="detail?.meeting.participant_users?.length" class="meeting-participant-strip">
        <span class="muted">参会人</span>
        <span v-for="user in detail.meeting.participant_users" :key="user.id" class="scope-chip">{{ participantLabel(user) }}</span>
      </div>
    </div>

    <div class="live-layout">
      <aside class="card live-agenda-card">
        <div class="card-title-action">
          <div class="card-title"><el-icon class="legacy-icon"><List /></el-icon> 议程</div>
          <span class="badge">{{ topics.length }} 个</span>
        </div>
        <button
          v-for="topic in topics"
          :key="topic.id"
          class="live-agenda-topic"
          :class="{ active: currentTopic?.id === topic.id, presenting: topic.status === 'presenting' }"
          type="button"
          @click="selectTopic(topic)"
        >
          <span class="live-topic-order">{{ topic.present_order || '-' }}</span>
          <span class="agenda-topic-text">
            <strong>{{ topic.title }}</strong>
            <small>{{ topic.owner || '-' }} · {{ topic.duration_minutes }} 分钟 · {{ topicStatusText(topic.status) }}</small>
          </span>
        </button>
      </aside>

      <main class="card live-main-card">
        <div v-if="currentTopic" class="live-topic-main">
          <div class="live-command-panel" :class="timerToneClass">
            <div class="live-topic-heading">
              <div>
                <h2>{{ currentTopic.title }}</h2>
                <p class="muted">{{ currentTopic.category || '提案' }} · {{ currentTopic.procurement_scope || 'IDP' }} · {{ currentTopic.owner || '未指定汇报人' }}</p>
              </div>
              <div class="live-timer-box">
                <span>{{ timerHint }}</span>
                <strong>{{ timerText }}</strong>
                <div class="live-timer-progress">
                  <i :style="{ width: `${timerProgressPercent}%` }"></i>
                </div>
              </div>
            </div>
            <div v-if="canOperateLive && !shouldShowActualDuration" class="live-actions">
              <button class="btn btn-success" type="button" @click="startCurrentTopic">开始/继续 Topic</button>
              <button class="btn btn-secondary" type="button" @click="pauseTopic">暂停</button>
              <button class="btn btn-outline" type="button" @click="resetCurrentTopicTimer">重置时间</button>
              <button class="btn btn-success" type="button" :disabled="!canFinishCurrentTopic" @click="finishCurrentTopic">完成汇报</button>
              <button class="btn btn-secondary" type="button" @click="updateLive('skip_topic', currentTopic.id)">跳过</button>
            </div>
          </div>

          <section class="live-presentation-workspace">
            <div class="live-material-toolbar">
              <div>
                <div class="card-title">汇报材料</div>
                <p class="muted">选择材料后可在下方预览，也可进入材料全屏汇报。</p>
              </div>
              <div class="split-actions">
                <button class="btn btn-outline btn-sm" type="button" @click="startPresentation()">无材料汇报</button>
                <button class="btn btn-success btn-sm" type="button" :disabled="!selectedMaterial" @click="startPresentation(selectedMaterial)">材料全屏</button>
              </div>
            </div>
            <div v-if="currentAttachments.length" class="live-material-strip">
              <button
                v-for="attachment in currentAttachments"
                :key="attachment.id"
                class="live-material-card"
                :class="{ active: selectedMaterial?.id === attachment.id, disabled: !attachment.can_preview_inline }"
                type="button"
                @click="chooseMaterial(attachment)"
              >
                <span>{{ (attachment.effective_file_type || attachment.file_type || 'FILE').toUpperCase() }}</span>
                <strong>{{ attachment.original_filename }}</strong>
                <small>{{ attachment.can_preview_inline ? '可预览 / 可全屏' : '不支持在线预览，可下载' }}</small>
              </button>
            </div>
            <div v-else class="live-empty-material">
              <strong>当前 Topic 暂无附件</strong>
              <span>可使用无材料汇报卡展示背景、目的和材料状态。</span>
            </div>
            <div class="live-preview-panel">
              <div class="card-title-action">
                <div class="card-title">{{ selectedMaterial?.original_filename || 'Topic 汇报卡' }}</div>
                <div class="split-actions">
                  <button v-if="selectedMaterial?.can_preview_inline" class="btn btn-outline btn-sm" type="button" @click="startPresentation(selectedMaterial)">材料全屏</button>
                  <a v-if="selectedMaterial" class="btn btn-sm" :href="attachmentDownloadUrl(selectedMaterial.id)" target="_blank" rel="noreferrer">下载</a>
                </div>
              </div>
              <div class="live-preview-body">
                <template v-if="selectedMaterial?.can_preview_inline">
                  <iframe v-if="selectedMaterialPreviewUrl" :src="selectedMaterialPreviewUrl" title="会中附件预览"></iframe>
                  <div v-else class="live-empty-material"><strong>正在加载预览</strong></div>
                </template>
                <div v-else class="topic-preview-card">
                  <span class="badge">{{ currentTopic.category || '提案' }} · {{ currentTopic.procurement_scope || 'IDP' }}</span>
                  <h3>{{ currentTopic.title }}</h3>
                  <dl>
                    <dt>背景</dt>
                    <dd>{{ currentTopic.background || '-' }}</dd>
                    <dt>目的</dt>
                    <dd>{{ currentTopic.purpose || '-' }}</dd>
                    <dt>材料状态</dt>
                    <dd>{{ currentTopicReadinessText }}</dd>
                  </dl>
                </div>
              </div>
            </div>
          </section>
        </div>
        <p v-else class="muted">请选择一个议题进入会中展示。</p>
      </main>

      <aside class="card live-record-card">
        <div class="card-title"><el-icon class="legacy-icon"><Memo /></el-icon> 现场记录</div>
        <div class="live-record-tabs" role="tablist" aria-label="现场记录类型">
          <button type="button" :class="{ active: recordTab === 'minutes' }" @click="recordTab = 'minutes'">纪要</button>
          <button type="button" :class="{ active: recordTab === 'decision' }" @click="recordTab = 'decision'">决议</button>
          <button type="button" :class="{ active: recordTab === 'action' }" @click="recordTab = 'action'">行动项</button>
        </div>

        <form v-if="recordTab === 'minutes' && canOperateLive" class="live-record-form" @submit.prevent="saveMinutes">
          <textarea v-model="minutesForm.summary" placeholder="会议现场纪要，可边开会边记录"></textarea>
          <textarea v-model="minutesForm.decisions" placeholder="会议总体决议摘要"></textarea>
          <textarea v-model="minutesForm.action_items" placeholder="会议总体行动项摘要"></textarea>
          <button class="btn btn-success btn-sm" type="submit">保存纪要</button>
        </form>

        <form v-if="recordTab === 'decision' && canOperateLive" class="live-record-form" @submit.prevent="saveDecision">
          <select v-model="decisionForm.result">
            <option value="recorded">记录</option>
            <option value="approved">通过</option>
            <option value="rejected">驳回</option>
            <option value="pending">待补充</option>
          </select>
          <textarea v-model="decisionForm.content" placeholder="记录当前 Topic 的现场决议"></textarea>
          <button class="btn btn-success btn-sm" type="submit">记录决议</button>
        </form>

        <form v-if="recordTab === 'action' && canOperateLive" class="live-record-form" @submit.prevent="saveActionItem">
          <input v-model="actionForm.title" placeholder="行动项标题" />
          <UserRemoteSelect v-model="actionForm.owner_user_id" empty-text="搜索负责人" @selected="syncActionOwnerFromSelected" />
          <input v-model="actionForm.owner" placeholder="负责人文本" />
          <input v-model="actionForm.due_at" type="datetime-local" />
          <textarea v-model="actionForm.description" placeholder="行动说明"></textarea>
          <button class="btn btn-success btn-sm" type="submit">创建行动项</button>
        </form>

        <div class="live-record-list">
          <section class="live-record-section">
            <strong>当前 Topic 决议</strong>
            <div v-for="item in currentDecisions" :key="item.id" class="live-record-item">
              <span class="badge ready">{{ decisionResultText(item.result) }}</span>
              <p>{{ item.content }}</p>
            </div>
            <p v-if="!currentDecisions.length" class="muted">暂无当前 Topic 决议。</p>
          </section>
          <section class="live-record-section">
            <strong>当前 Topic 行动项</strong>
            <div v-for="item in currentActionItems" :key="item.id" class="live-record-item">
              <span class="badge" :class="item.status">{{ actionStatusText(item.status) }}</span>
              <p>{{ item.title }}</p>
              <small>{{ item.owner || '未指定负责人' }}</small>
            </div>
            <p v-if="!currentActionItems.length" class="muted">暂无当前 Topic 行动项。</p>
          </section>
        </div>
      </aside>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Calendar, List, Memo } from '@element-plus/icons-vue'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, onBeforeRouteLeave, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { attachmentDownloadUrl, getAttachmentPreviewUrl } from '../api/attachments'
import {
  createMeetingActionItem,
  createTopicDecision,
  getMeeting,
  getMeetingLiveState,
  saveMeetingMinutes,
  updateMeetingStatusAction,
  updateMeetingLiveState,
  type Attachment,
  type Topic
} from '../api/meetings'
import type { UserOption } from '../api/users'
import UserRemoteSelect from '../components/UserRemoteSelect.vue'
import { actionStatusText, meetingTimeText, statusText, topicStatusText } from '../utils/format'

type RecordTab = 'minutes' | 'decision' | 'action'
type PresentationNoteMode = RecordTab | ''

const route = useRoute()
const meetingNo = String(route.params.meetingNo)
const detail = ref<Awaited<ReturnType<typeof getMeeting>> | null>(null)
const loading = ref(false)
const currentTopicId = ref<number | null>(null)
const selectedMaterialId = ref<number | null>(null)
const selectedMaterialPreviewUrl = ref('')
const remainingSeconds = ref(0)
const timerId = ref<number | null>(null)
const recordTab = ref<RecordTab>('minutes')
const presentationNoteMode = ref<PresentationNoteMode>('')
const timerAlerts = reactive({ five: false, one: false, zero: false })
const presentation = reactive({ open: false, attachmentId: null as number | null, filename: '', previewUrl: '', downloadUrl: '' })
const presentationEl = ref<HTMLElement | null>(null)
const presentationControlsVisible = ref(true)
const presentationNoteOpen = ref(false)
const presentationControlTimerId = ref<number | null>(null)
const presentationTimerVisible = ref(true)
const presentationTimerHideTimerId = ref<number | null>(null)

const decisionForm = reactive({ result: 'recorded', content: '' })
const actionForm = reactive({ title: '', description: '', owner: '', owner_user_id: null as number | null, due_at: '' })
const minutesForm = reactive({ summary: '', decisions: '', action_items: '' })

const topics = computed(() => detail.value?.topics || [])
const currentTopic = computed(() => topics.value.find((topic) => topic.id === currentTopicId.value) || topics.value[0] || null)
const currentDecisions = computed(() => (detail.value?.decisions || []).filter((item) => item.topic_id === currentTopic.value?.id))
const currentActionItems = computed(() => (detail.value?.action_items || []).filter((item) => item.topic_id === currentTopic.value?.id))
const canControlLive = computed(() => Boolean(detail.value?.permissions?.can_control_live))
const canOperateLive = computed(() => Boolean(canControlLive.value && detail.value?.meeting.status === 'in_progress'))
const currentAttachments = computed(() => currentTopic.value?.attachments || [])
const selectedMaterial = computed(() => currentAttachments.value.find((attachment) => attachment.id === selectedMaterialId.value) || null)
const currentAttachmentIndex = computed(() => currentAttachments.value.findIndex((attachment) => attachment.id === presentation.attachmentId))
const previousAttachment = computed(() => (currentAttachmentIndex.value > 0 ? currentAttachments.value[currentAttachmentIndex.value - 1] : null))
const nextAttachment = computed(() => {
  const index = currentAttachmentIndex.value
  return index >= 0 && index < currentAttachments.value.length - 1 ? currentAttachments.value[index + 1] : null
})
const topicDurationSeconds = computed(() => Math.max(1, currentTopic.value?.duration_minutes || 15) * 60)
const isMeetingCompleted = computed(() => detail.value?.meeting.status === 'completed')
const isCurrentTopicPresented = computed(() => currentTopic.value?.status === 'presented')
const shouldShowActualDuration = computed(() => Boolean(isMeetingCompleted.value || isCurrentTopicPresented.value))
const isTimerRunning = computed(() => Boolean(!shouldShowActualDuration.value && (detail.value?.live_state?.running || timerId.value)))
const canFinishCurrentTopic = computed(() => Boolean(canOperateLive.value && currentTopic.value?.status === 'presenting' && isTimerRunning.value))
const timerDisplaySeconds = computed(() => Math.abs(remainingSeconds.value))
const actualDurationSeconds = computed(() => currentTopic.value?.actual_duration_seconds ?? null)
const currentTopicReadinessText = computed(() => {
  const topic = currentTopic.value
  if (!topic) return '-'
  const readiness = detail.value?.topic_readiness?.[topic.id]
  if (!readiness) return '暂无材料评分'
  const missing = readiness.missing?.length ? `，缺 ${readiness.missing.join('、')}` : ''
  return `${readiness.score}%${missing}`
})
const timerText = computed(() => {
  const value = shouldShowActualDuration.value ? actualDurationSeconds.value ?? topicDurationSeconds.value : timerDisplaySeconds.value
  const minutes = Math.floor(value / 60)
  const seconds = value % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
})
const timerProgressPercent = computed(() => {
  if (shouldShowActualDuration.value) return 100
  const total = topicDurationSeconds.value
  const used = Math.max(0, total - Math.max(0, remainingSeconds.value))
  return Math.min(100, Math.round((used / total) * 100))
})
const timerTone = computed(() => {
  if (shouldShowActualDuration.value) return (currentTopic.value?.overrun_seconds || 0) > 0 ? 'warning' : 'normal'
  if (remainingSeconds.value <= 0) return 'expired'
  if (remainingSeconds.value <= 60) return 'danger'
  if (remainingSeconds.value <= 300) return 'warning'
  return 'normal'
})
const timerToneClass = computed(() => `timer-${timerTone.value}`)
const timerHint = computed(() => {
  if (shouldShowActualDuration.value) {
    const overrun = currentTopic.value?.overrun_seconds || 0
    return overrun > 0 ? `实际用时 · 超时 ${formatDuration(overrun)}` : '实际汇报用时'
  }
  if (timerTone.value === 'expired') return '已超时'
  if (timerTone.value === 'danger') return '剩余 1 分钟内'
  if (timerTone.value === 'warning') return '剩余 5 分钟内'
  return isTimerRunning.value ? '计时中' : '未开始计时'
})

watch(currentTopic, (topic) => {
  if (!topic) return
  if (shouldShowActualDuration.value) {
    stopLocalTick()
    return
  }
  if (!remainingSeconds.value) remainingSeconds.value = Math.max(1, topic.duration_minutes || 15) * 60
  selectFirstPreviewableMaterial()
})

let selectedMaterialPreviewRequestSeq = 0
let presentationPreviewRequestSeq = 0
let pageDisposing = false
let presentationClosing = false

watch(selectedMaterial, async (attachment) => {
  // 普通会中预览也走 kkFileView，避免 Office/PDF 在浏览器内置预览中表现不一致。
  const requestSeq = ++selectedMaterialPreviewRequestSeq
  selectedMaterialPreviewUrl.value = ''
  if (!attachment?.can_preview_inline) return
  try {
    const previewUrl = await getAttachmentPreviewUrl(attachment.id)
    if (!pageDisposing && requestSeq === selectedMaterialPreviewRequestSeq) {
      selectedMaterialPreviewUrl.value = previewUrl
    }
  } catch {
    if (!pageDisposing && requestSeq === selectedMaterialPreviewRequestSeq) selectedMaterialPreviewUrl.value = ''
  }
}, { immediate: true })

function selectTopic(topic: Topic) {
  currentTopicId.value = topic.id
  remainingSeconds.value = topic.status === 'presented' ? 0 : Math.max(1, topic.duration_minutes || 15) * 60
  resetTimerAlerts()
  void closePresentation()
  selectFirstPreviewableMaterial()
  if (canOperateLive.value && topic.status !== 'presented') void updateLive('set_topic', topic.id, remainingSeconds.value)
}

async function updateLive(action: string, topicId?: number | null, remaining?: number) {
  const state = await updateMeetingLiveState(meetingNo, { action, topic_id: topicId || currentTopic.value?.id || null, remaining_seconds: remaining })
  syncLiveState(state)
  await load({ preserveTimer: true })
}

async function runMeetingAction(action: 'start_meeting' | 'end_meeting') {
  await updateMeetingStatusAction(meetingNo, action)
  ElMessage.success(action === 'start_meeting' ? '会议已开始' : '会议已结束')
  await load({ preserveTimer: false })
}

function syncLiveState(state: { current_topic_id?: number | null; timer_paused_remaining_seconds?: number | null; running?: number }) {
  currentTopicId.value = state.current_topic_id || currentTopic.value?.id || null
  if (typeof state.timer_paused_remaining_seconds === 'number') remainingSeconds.value = state.timer_paused_remaining_seconds
  if (state.running) startLocalTick()
  else stopLocalTick()
}

function startCurrentTopic() {
  if (!currentTopic.value || shouldShowActualDuration.value) return
  const remaining = remainingSeconds.value > 0 ? remainingSeconds.value : topicDurationSeconds.value
  resetTimerAlerts()
  revealPresentationTimer(2600)
  void updateLive('start_topic', currentTopic.value.id, remaining)
}

function pauseTopic() {
  if (!currentTopic.value || shouldShowActualDuration.value) return
  void updateLive('pause_topic', currentTopic.value.id, remainingSeconds.value)
}

function finishCurrentTopic() {
  if (!currentTopic.value || shouldShowActualDuration.value) return
  if (!canFinishCurrentTopic.value) {
    ElMessage.warning('请先开始当前 Topic 计时，再完成汇报')
    return
  }
  void updateLive('finish_topic', currentTopic.value.id, remainingSeconds.value)
}

function resetCurrentTopicTimer() {
  if (!currentTopic.value || shouldShowActualDuration.value) return
  remainingSeconds.value = topicDurationSeconds.value
  resetTimerAlerts()
  void updateLive('set_topic', currentTopic.value.id, remainingSeconds.value)
}

function startLocalTick() {
  stopLocalTick()
  timerId.value = window.setInterval(() => {
    remainingSeconds.value -= 1
    checkTimerAlerts()
  }, 1000)
}

function stopLocalTick() {
  if (timerId.value) window.clearInterval(timerId.value)
  timerId.value = null
}

function clearPresentationControlTimer() {
  if (presentationControlTimerId.value) window.clearTimeout(presentationControlTimerId.value)
  presentationControlTimerId.value = null
}

function clearPresentationTimerHideTimer() {
  if (presentationTimerHideTimerId.value) window.clearTimeout(presentationTimerHideTimerId.value)
  presentationTimerHideTimerId.value = null
}

function schedulePresentationControlsHide() {
  clearPresentationControlTimer()
  if (!presentation.open || presentationNoteOpen.value) return
  presentationControlTimerId.value = window.setTimeout(() => {
    presentationControlsVisible.value = false
  }, 3000)
}

function schedulePresentationTimerHide(delay = 2200) {
  clearPresentationTimerHideTimer()
  if (!presentation.open || presentationNoteOpen.value) return
  presentationTimerHideTimerId.value = window.setTimeout(() => {
    presentationTimerVisible.value = false
  }, delay)
}

function revealPresentationTimer(delay = 2200) {
  if (!presentation.open) return
  presentationTimerVisible.value = true
  schedulePresentationTimerHide(delay)
}

function showPresentationControls() {
  // 全屏汇报时默认让材料占满屏幕，鼠标移动后才短暂露出辅助操作。
  presentationControlsVisible.value = true
  presentationTimerVisible.value = true
  schedulePresentationControlsHide()
  schedulePresentationTimerHide()
}

function toggleTimerFromPresentation() {
  if (!canOperateLive.value) return
  if (isTimerRunning.value) pauseTopic()
  else startCurrentTopic()
}

function togglePresentationDrawer() {
  presentationNoteOpen.value = !presentationNoteOpen.value
  presentationControlsVisible.value = true
  if (presentationNoteOpen.value && !presentationNoteMode.value) presentationNoteMode.value = 'decision'
  schedulePresentationControlsHide()
  if (presentationNoteOpen.value) {
    presentationTimerVisible.value = true
    clearPresentationTimerHideTimer()
  } else {
    schedulePresentationTimerHide()
  }
}

function handlePresentationShortcut(event: KeyboardEvent) {
  if (!presentation.open) return
  const target = event.target as HTMLElement | null
  const isEditing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(target?.tagName || '')
  if (isEditing) return
  if (event.key === 'Escape') {
    if (getFullscreenElement()) return
    event.preventDefault()
    closePresentation()
  } else if (event.key === 'ArrowLeft') {
    event.preventDefault()
    void presentAttachment(previousAttachment.value)
  } else if (event.key === 'ArrowRight') {
    event.preventDefault()
    void presentAttachment(nextAttachment.value)
  } else if (event.code === 'Space' && canOperateLive.value) {
    event.preventDefault()
    toggleTimerFromPresentation()
  }
}

function checkTimerAlerts() {
  // 现场提醒只在阈值首次触发时弹出，避免主持人每秒被重复打断。
  if (remainingSeconds.value <= 300 && !timerAlerts.five && topicDurationSeconds.value > 300) {
    timerAlerts.five = true
    revealPresentationTimer(4200)
    ElMessage.warning('当前 Topic 剩余 5 分钟，请提醒汇报人控制节奏')
  }
  if (remainingSeconds.value <= 60 && !timerAlerts.one && topicDurationSeconds.value > 60) {
    timerAlerts.one = true
    revealPresentationTimer(5200)
    ElMessage.warning('当前 Topic 剩余 1 分钟，请准备收口')
  }
  if (remainingSeconds.value <= 0 && !timerAlerts.zero) {
    timerAlerts.zero = true
    revealPresentationTimer(7000)
    ElMessage.error('当前 Topic 已到时')
  }
}

function resetTimerAlerts() {
  Object.assign(timerAlerts, { five: false, one: false, zero: false })
}

function participantLabel(user: { display_name: string; dept?: string | null; group_name?: string | null }) {
  const meta = user.dept || user.group_name
  return meta ? `${user.display_name}（${meta}）` : user.display_name
}

function syncActionOwnerFromSelected(user: UserOption | UserOption[] | null) {
  const selected = Array.isArray(user) ? user[0] : user
  if (selected) actionForm.owner = selected.display_name
}

function chooseMaterial(attachment: Attachment) {
  selectedMaterialId.value = attachment.id
  if (!attachment.can_preview_inline) {
    ElMessage.warning('该文件暂不支持在线预览，可下载后用本机应用展示')
  }
}

function selectFirstPreviewableMaterial() {
  const first = currentAttachments.value.find((item) => item.can_preview_inline) || currentAttachments.value[0] || null
  selectedMaterialId.value = first?.id || null
}

async function startPresentation(attachment?: Attachment | null) {
  // 材料汇报使用浏览器 Fullscreen API，尽量接近 F11 的沉浸效果，把空间留给材料本身。
  const target = attachment || selectedMaterial.value || currentAttachments.value.find((item) => item.can_preview_inline) || null
  if (target && !target.can_preview_inline) {
    ElMessage.warning('该文件暂不支持在线预览，请下载后使用本机应用展示')
    return
  }
  if (target) await presentAttachment(target)
  else {
    presentationPreviewRequestSeq += 1
    Object.assign(presentation, { open: true, attachmentId: null, filename: '', previewUrl: '', downloadUrl: '' })
    await openPresentationFullscreen()
  }
}

async function presentAttachment(attachment: Attachment | null | undefined) {
  if (!attachment) return
  if (!attachment.can_preview_inline) {
    ElMessage.warning('该文件暂不支持在线预览')
    return
  }
  const requestSeq = ++presentationPreviewRequestSeq
  selectedMaterialId.value = attachment.id
  Object.assign(presentation, {
    open: true,
    attachmentId: attachment.id,
    filename: attachment.original_filename,
    previewUrl: '',
    downloadUrl: attachmentDownloadUrl(attachment.id)
  })
  await openPresentationFullscreen()
  try {
    const previewUrl = await getAttachmentPreviewUrl(attachment.id)
    if (!pageDisposing && requestSeq === presentationPreviewRequestSeq && presentation.attachmentId === attachment.id) {
      presentation.previewUrl = previewUrl
    }
  } catch {
    if (!pageDisposing && requestSeq === presentationPreviewRequestSeq) presentation.previewUrl = ''
  }
}

async function closePresentation(options: { exitFullscreen?: boolean } = {}) {
  if (presentationClosing) return
  presentationClosing = true
  presentationPreviewRequestSeq += 1
  clearPresentationState()
  try {
    if (options.exitFullscreen !== false) {
      await exitPresentationFullscreen()
    }
  } finally {
    presentationClosing = false
  }
}

function clearPresentationState() {
  Object.assign(presentation, { open: false, attachmentId: null, filename: '', previewUrl: '', downloadUrl: '' })
  presentationNoteMode.value = ''
  presentationNoteOpen.value = false
  presentationControlsVisible.value = true
  presentationTimerVisible.value = true
  clearPresentationControlTimer()
  clearPresentationTimerHideTimer()
  document.body.classList.remove('presentation-fullscreen-active')
}

async function openPresentationFullscreen() {
  presentationControlsVisible.value = true
  presentationTimerVisible.value = true
  await nextTick()
  try {
    if (presentationEl.value && getFullscreenElement() !== presentationEl.value) {
      await requestElementFullscreen(presentationEl.value)
    }
  } catch {
    ElMessage.warning('浏览器未允许自动全屏，请手动按 F11 或使用浏览器全屏')
  }
  document.body.classList.add('presentation-fullscreen-active')
  schedulePresentationControlsHide()
  schedulePresentationTimerHide()
}

async function exitPresentationFullscreen() {
  document.body.classList.remove('presentation-fullscreen-active')
  if (getFullscreenElement() === presentationEl.value) {
    try {
      await exitDocumentFullscreen()
    } catch {
      // 用户已经通过 Esc 或浏览器控件退出全屏时，忽略浏览器抛出的状态差异。
    }
  }
}

function handleFullscreenChange() {
  if (presentation.open && !getFullscreenElement() && !presentationClosing) {
    void closePresentation({ exitFullscreen: false })
  }
}

function getFullscreenElement() {
  const doc = document as Document & {
    webkitFullscreenElement?: Element | null
    msFullscreenElement?: Element | null
  }
  return document.fullscreenElement || doc.webkitFullscreenElement || doc.msFullscreenElement || null
}

function requestElementFullscreen(element: HTMLElement) {
  const target = element as HTMLElement & {
    webkitRequestFullscreen?: () => Promise<void> | void
    msRequestFullscreen?: () => Promise<void> | void
  }
  const request = target.requestFullscreen || target.webkitRequestFullscreen || target.msRequestFullscreen
  if (!request) throw new Error('fullscreen unsupported')
  return Promise.resolve(request.call(target))
}

function exitDocumentFullscreen() {
  const doc = document as Document & {
    webkitExitFullscreen?: () => Promise<void> | void
    msExitFullscreen?: () => Promise<void> | void
  }
  const exit = document.exitFullscreen || doc.webkitExitFullscreen || doc.msExitFullscreen
  if (!exit) return Promise.resolve()
  return Promise.resolve(exit.call(document))
}

function formatDuration(totalSeconds: number) {
  const seconds = Math.max(0, Math.round(totalSeconds))
  const minutes = Math.floor(seconds / 60)
  const rest = seconds % 60
  return minutes ? `${minutes}分${rest ? `${rest}秒` : ''}` : `${rest}秒`
}

function togglePresentationNote(mode: RecordTab) {
  presentationNoteMode.value = presentationNoteMode.value === mode ? '' : mode
}

async function saveDecision() {
  if (!decisionForm.content.trim() || !currentTopic.value) {
    ElMessage.warning('请填写决议内容')
    return
  }
  await createTopicDecision(meetingNo, { topic_id: currentTopic.value.id, decision_type: 'general', result: decisionForm.result, content: decisionForm.content })
  Object.assign(decisionForm, { result: 'recorded', content: '' })
  presentationNoteMode.value = presentationNoteOpen.value ? 'decision' : ''
  ElMessage.success('决议已记录')
  await load({ preserveTimer: true })
}

async function saveActionItem() {
  if (!actionForm.title.trim()) {
    ElMessage.warning('请填写行动项标题')
    return
  }
  await createMeetingActionItem(meetingNo, {
    topic_id: currentTopic.value?.id || null,
    title: actionForm.title,
    description: actionForm.description,
    owner: actionForm.owner,
    owner_user_id: actionForm.owner_user_id,
    due_at: actionForm.due_at || null,
    status: 'todo'
  })
  Object.assign(actionForm, { title: '', description: '', owner: '', owner_user_id: null, due_at: '' })
  presentationNoteMode.value = presentationNoteOpen.value ? 'action' : ''
  ElMessage.success('行动项已创建')
  await load({ preserveTimer: true })
}

async function saveMinutes() {
  await saveMeetingMinutes(meetingNo, minutesForm)
  ElMessage.success('会议纪要已保存')
  presentationNoteMode.value = presentationNoteOpen.value ? 'minutes' : ''
  await load({ preserveTimer: true })
}

function hydrateMinutesForm() {
  minutesForm.summary = detail.value?.minutes?.summary || ''
  minutesForm.decisions = detail.value?.minutes?.decisions || ''
  minutesForm.action_items = detail.value?.minutes?.action_items || ''
}

async function load(options: { preserveTimer?: boolean } = {}) {
  loading.value = true
  try {
    detail.value = await getMeeting(meetingNo)
    if (canControlLive.value || detail.value.permissions?.can_view) {
      // 详情接口返回的是会议聚合数据，单独读取 live state 可让服务端先扣减运行中的倒计时。
      detail.value.live_state = await getMeetingLiveState(meetingNo)
    }
    currentTopicId.value = detail.value.live_state?.current_topic_id || currentTopicId.value || topics.value[0]?.id || null
    hydrateMinutesForm()
    const topic = currentTopic.value
    if (shouldShowActualDuration.value) {
      remainingSeconds.value = 0
      stopLocalTick()
    } else if (typeof detail.value.live_state?.timer_paused_remaining_seconds === 'number') {
      remainingSeconds.value = detail.value.live_state.timer_paused_remaining_seconds
    } else if (!options.preserveTimer && topic) {
      remainingSeconds.value = Math.max(1, topic.duration_minutes || 15) * 60
    } else if (!remainingSeconds.value && topic) {
      remainingSeconds.value = Math.max(1, topic.duration_minutes || 15) * 60
    }
    if (!shouldShowActualDuration.value && detail.value.live_state?.running) startLocalTick()
    else stopLocalTick()
    if (!selectedMaterial.value) selectFirstPreviewableMaterial()
  } finally {
    loading.value = false
  }
}

function decisionResultText(value: string) {
  const text: Record<string, string> = { recorded: '记录', approved: '通过', rejected: '驳回', pending: '待补充' }
  return text[value] || value || '记录'
}

onMounted(() => {
  window.addEventListener('keydown', handlePresentationShortcut)
  document.addEventListener('fullscreenchange', handleFullscreenChange)
  void load()
})

onBeforeRouteLeave(async () => {
  // 路由切走前先退出材料全屏并清掉异步预览状态，避免浏览器全屏 DOM 被移除后 Vue 继续 patch 旧节点。
  pageDisposing = true
  selectedMaterialPreviewRequestSeq += 1
  stopLocalTick()
  await closePresentation()
})

onBeforeUnmount(() => {
  pageDisposing = true
  selectedMaterialPreviewRequestSeq += 1
  presentationPreviewRequestSeq += 1
  stopLocalTick()
  clearPresentationControlTimer()
  clearPresentationTimerHideTimer()
  document.body.classList.remove('presentation-fullscreen-active')
  window.removeEventListener('keydown', handlePresentationShortcut)
  document.removeEventListener('fullscreenchange', handleFullscreenChange)
})
</script>
