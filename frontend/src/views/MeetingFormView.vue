<template>
  <!-- 会议创建/编辑独立页，对应旧系统会议基础信息维护页面。 -->
  <section class="page legacy-form-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><CirclePlus /></el-icon> {{ isEdit ? '更改会议' : '创建会议' }}</h1>
        <p class="muted">{{ isEdit ? '更新会议基础信息、时间和参会人' : '一次创建会议基础信息、时间、参会人和初始 Topic' }}</p>
      </div>
      <RouterLink class="btn btn-secondary" to="/meetings"><el-icon class="legacy-icon"><Back /></el-icon> 返回列表</RouterLink>
    </div>

    <div v-if="isReadOnly" class="alert alert-warning meeting-readonly-alert">
      当前会议已进入“{{ statusText(form.status) }}”状态，基础信息只读。状态推进、计时、纪要和行动项请在会议详情或会中页面处理。
    </div>

    <form class="meeting-form-shell" :class="{ 'is-readonly': isReadOnly }" @submit.prevent="save">
      <div class="card meeting-form-card">
        <div class="meeting-form-section-head">
          <div>
            <div class="card-title">会议基础信息</div>
            <p class="muted">维护标题、日期、地点与主持信息；会议状态由流程动作自动推进。</p>
          </div>
        </div>
        <div class="grid grid-2 meeting-form-grid">
          <div class="form-group">
            <label>会议标题</label>
            <input v-model="form.title" :readonly="isReadOnly" required placeholder="本周 BEO Meeting" />
          </div>
          <div class="form-group">
            <label>主持部门</label>
            <input v-model="form.host_dept" :readonly="isReadOnly" placeholder="采购部" />
          </div>
          <div class="form-group">
            <label>计划开始时间</label>
            <input v-model="form.planned_start_at" :readonly="isReadOnly" type="datetime-local" required />
          </div>
          <div class="form-group">
            <label>计划结束时间</label>
            <input v-model="form.planned_end_at" :readonly="isReadOnly" type="datetime-local" />
          </div>
          <div class="form-group">
            <label>会议室</label>
            <input v-model="form.room" :readonly="isReadOnly" placeholder="采购会议室" />
          </div>
          <div class="form-group">
            <label>会议方式</label>
            <select v-model="form.meeting_method" :disabled="isReadOnly">
              <option value="">未指定</option>
              <option value="线下">线下</option>
              <option value="Teams">Teams</option>
              <option value="混合">混合</option>
            </select>
          </div>
          <div v-if="isEdit" class="form-group">
            <label>会议状态</label>
            <input :value="statusText(form.status)" readonly />
            <p class="muted">状态由议程锁定、开始会议、结束会议等业务动作推进。</p>
          </div>
        </div>
      </div>

      <div class="card meeting-form-card">
        <div class="meeting-form-section-head">
          <div>
            <div class="card-title">流程时间</div>
            <p class="muted">控制材料提交、AI Review 与议程锁定的会前准备节奏。</p>
          </div>
        </div>
        <div class="grid grid-3 meeting-form-grid">
          <div class="form-group">
            <label>材料截止时间</label>
            <input v-model="form.material_deadline_at" :readonly="isReadOnly" type="datetime-local" />
          </div>
          <div class="form-group">
            <label>Review 截止时间</label>
            <input v-model="form.review_deadline_at" :readonly="isReadOnly" type="datetime-local" />
          </div>
          <div class="form-group">
            <label>计划议程锁定时间</label>
            <input v-model="form.agenda_lock_deadline_at" :readonly="isReadOnly" type="datetime-local" />
          </div>
        </div>
      </div>

      <div class="card meeting-form-card">
        <div class="meeting-form-section-head">
          <div>
            <div class="card-title">会议人员</div>
            <p class="muted">主持、组织、纪要与参会人会决定通知、我的会议和会后可见范围。</p>
          </div>
        </div>
        <div class="grid grid-3 meeting-form-grid">
          <div class="form-group">
            <label>主持账号</label>
            <UserRemoteSelect v-model="form.host_user_id" :disabled="isReadOnly" empty-text="默认当前管理员" @selected="syncHostDeptFromSelected" />
          </div>
          <div class="form-group">
            <label>组织人</label>
            <UserRemoteSelect v-model="form.organizer_user_id" :disabled="isReadOnly" empty-text="未指定" />
          </div>
          <div class="form-group">
            <label>纪要人</label>
            <UserRemoteSelect v-model="form.recorder_user_id" :disabled="isReadOnly" empty-text="未指定" />
          </div>
          <div class="form-group span-3">
            <label>参会人</label>
            <UserRemoteSelect v-model="form.participant_user_ids" :disabled="isReadOnly" multiple />
            <p class="muted">参会人会进入“我的会议”，并收到会议创建、更新、开始、结束等站内通知。</p>
          </div>
        </div>
      </div>

      <div v-if="!isEdit" class="card meeting-form-card">
        <div class="meeting-form-section-head">
          <div>
            <div class="card-title">Topic 列表</div>
            <p class="muted">创建会议时可以先放入初始 Topic，后续仍可在会议详情统一编辑。</p>
          </div>
        </div>
        <div id="topicRows" class="topic-rows">
          <div v-for="(topic, index) in topics" :key="topic.key" class="topic-row">
            <input v-model="topic.title" :required="index === 0" placeholder="Topic 标题" />
            <select v-model="topic.category">
              <option v-for="option in topicCategoryOptions" :key="option" :value="option">{{ option }}</option>
            </select>
            <select v-model="topic.procurement_scope">
              <option v-for="option in procurementScopeOptions" :key="option" :value="option">{{ option }}</option>
            </select>
            <input v-model="topic.owner" placeholder="汇报人" />
            <div class="duration-stepper duration-stepper-integrated topic-row-duration" data-duration-stepper>
              <button type="button" class="duration-stepper-button" aria-label="减少 5 分钟" @click="adjustDuration(topic, -5)">-</button>
              <input v-model.number="topic.duration_minutes" type="text" inputmode="numeric" pattern="[0-9]*" aria-label="Topic 时长" />
              <button type="button" class="duration-stepper-button" aria-label="增加 5 分钟" @click="adjustDuration(topic, 5)">+</button>
              <span class="duration-stepper-unit">分钟</span>
            </div>
            <input v-model.number="topic.present_order" placeholder="顺序" />
            <button class="btn btn-secondary btn-sm" type="button" :disabled="topics.length <= 1" @click="removeTopicRow(index)">
              <el-icon class="legacy-icon"><Close /></el-icon>
            </button>
          </div>
        </div>
        <div class="split-actions">
          <button class="btn btn-outline" type="button" @click="addTopicRow"><el-icon class="legacy-icon"><Plus /></el-icon> 添加 Topic</button>
          <button class="btn btn-success" type="submit" :disabled="saving"><el-icon class="legacy-icon"><Check /></el-icon> 创建会议</button>
        </div>
      </div>

      <div v-else class="meeting-form-actions">
        <button class="btn btn-success" type="submit" :disabled="saving || isReadOnly"><el-icon class="legacy-icon"><Check /></el-icon> 保存更改</button>
        <RouterLink v-if="isReadOnly" class="btn btn-outline" :to="`/meetings/${route.params.meetingNo}`">查看会议详情</RouterLink>
      </div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { Back, Check, CirclePlus, Close, Plus } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { createMeeting, getMeeting, updateMeeting } from '../api/meetings'
import type { UserOption } from '../api/users'
import UserRemoteSelect from '../components/UserRemoteSelect.vue'
import { statusText } from '../utils/format'

interface TopicRow {
  key: number
  title: string
  category: string
  procurement_scope: string
  owner: string
  duration_minutes: number
  present_order: number
}

const route = useRoute()
const router = useRouter()
const saving = ref(false)
const nextKey = ref(1)
const isEdit = computed(() => Boolean(route.params.meetingNo))
const isReadOnly = computed(() => isEdit.value && Boolean(form.status) && !['draft', 'preparing', 'agenda_locked'].includes(form.status))
const procurementScopeOptions = ['TPE', 'TPM', 'BEP', 'IDP']
const topicCategoryOptions = ['提案', '决策']
const form = reactive({
  title: '',
  planned_start_at: '',
  planned_end_at: '',
  meeting_method: '',
  room: '',
  host_dept: '',
  status: '',
  host_user_id: null as number | null,
  organizer_user_id: null as number | null,
  recorder_user_id: null as number | null,
  participant_user_ids: [] as number[],
  material_deadline_at: '',
  review_deadline_at: '',
  agenda_lock_deadline_at: ''
})
const topics = ref<TopicRow[]>([])

function createTopicRow(order: number): TopicRow {
  return { key: nextKey.value++, title: '', category: '提案', procurement_scope: 'IDP', owner: '', duration_minutes: 15, present_order: order }
}

function ensureDefaultRows() {
  topics.value = [createTopicRow(1), createTopicRow(2), createTopicRow(3)]
}

function addTopicRow() {
  topics.value.push(createTopicRow(topics.value.length + 1))
}

function removeTopicRow(index: number) {
  if (topics.value.length <= 1) return
  topics.value.splice(index, 1)
  topics.value.forEach((topic, orderIndex) => { topic.present_order = orderIndex + 1 })
}

function adjustDuration(topic: TopicRow, delta: number) {
  topic.duration_minutes = Math.min(180, Math.max(5, Number(topic.duration_minutes || 15) + delta))
}

function syncHostDeptFromSelected(user: UserOption | UserOption[] | null) {
  const selected = Array.isArray(user) ? user[0] : user
  if (selected && !form.host_dept) form.host_dept = selected.dept || selected.display_name
}

function fillMeeting(meeting: {
  title: string
  planned_start_at?: string | null
  planned_end_at?: string | null
  meeting_method?: string | null
  room?: string | null
  host_dept?: string | null
  status: string
  host_user_id?: number | null
  organizer_user_id?: number | null
  recorder_user_id?: number | null
  participant_user_ids?: number[]
  material_deadline_at?: string | null
  review_deadline_at?: string | null
  agenda_lock_deadline_at?: string | null
}) {
  Object.assign(form, {
    title: meeting.title,
    planned_start_at: toDateTimeLocal(meeting.planned_start_at),
    planned_end_at: toDateTimeLocal(meeting.planned_end_at),
    meeting_method: meeting.meeting_method || '',
    room: meeting.room || '',
    host_dept: meeting.host_dept || '',
    status: meeting.status,
    host_user_id: meeting.host_user_id || null,
    organizer_user_id: meeting.organizer_user_id || null,
    recorder_user_id: meeting.recorder_user_id || null,
    participant_user_ids: meeting.participant_user_ids || [],
    material_deadline_at: toDateTimeLocal(meeting.material_deadline_at),
    review_deadline_at: toDateTimeLocal(meeting.review_deadline_at),
    agenda_lock_deadline_at: toDateTimeLocal(meeting.agenda_lock_deadline_at)
  })
}

function normalizeTopics() {
  return topics.value
    .filter((topic) => topic.title.trim())
    .map((topic, index) => ({
      title: topic.title.trim(),
      category: topic.category,
      procurement_scope: topic.procurement_scope,
      owner: topic.owner.trim(),
      duration_minutes: topic.duration_minutes,
      present_order: topic.present_order || index + 1
    }))
}

async function save() {
  if (isReadOnly.value) {
    ElMessage.warning('当前会议状态下基础信息只读')
    return
  }
  saving.value = true
  try {
    const payload = { ...normalizeMeetingPayload(), topics: isEdit.value ? [] : normalizeTopics() }
    if (isEdit.value) {
      const meetingNo = String(route.params.meetingNo)
      await updateMeeting(meetingNo, payload)
      ElMessage.success('会议信息已保存')
      await router.push(`/meetings/${meetingNo}`)
    } else {
      const meeting = await createMeeting(payload)
      ElMessage.success('会议创建成功')
      await router.push(`/meetings/${meeting.meeting_no}`)
    }
  } finally {
    saving.value = false
  }
}

function toDateTimeLocal(value?: string | null) {
  return value ? value.slice(0, 16) : ''
}

function emptyToNull(value: string) {
  return value ? value : null
}

function normalizeNullableId(value: number | null) {
  return value || null
}

function normalizeMeetingPayload() {
  return {
    title: form.title,
    planned_start_at: emptyToNull(form.planned_start_at),
    planned_end_at: emptyToNull(form.planned_end_at),
    meeting_method: form.meeting_method,
    room: form.room,
    host_dept: form.host_dept,
    material_deadline_at: emptyToNull(form.material_deadline_at),
    review_deadline_at: emptyToNull(form.review_deadline_at),
    agenda_lock_deadline_at: emptyToNull(form.agenda_lock_deadline_at),
    host_user_id: normalizeNullableId(form.host_user_id),
    organizer_user_id: normalizeNullableId(form.organizer_user_id),
    recorder_user_id: normalizeNullableId(form.recorder_user_id),
    participant_user_ids: form.participant_user_ids.map(Number).filter(Boolean),
    timezone: 'Asia/Shanghai',
    status: undefined
  }
}

onMounted(async () => {
  if (isEdit.value) {
    const detail = await getMeeting(String(route.params.meetingNo))
    fillMeeting(detail.meeting)
  } else {
    ensureDefaultRows()
  }
})
</script>
