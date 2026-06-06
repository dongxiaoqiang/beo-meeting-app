<template>
  <!-- 单场会议议程编排页，对应旧系统 agenda/board.html。 -->
  <section class="page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><List /></el-icon> 议程编排</h1>
        <p class="muted">
          {{ board?.meeting.meeting_no || '-' }} · {{ board?.meeting.title || '-' }} ·
          {{ statusText(board?.meeting.status) }} · {{ board?.meeting.planned_start_at ? formatDateTime(board.meeting.planned_start_at) : '未设置具体时间' }}
        </p>
      </div>
      <div class="page-header-actions">
        <RouterLink class="btn btn-secondary" to="/agenda"><el-icon class="legacy-icon"><Back /></el-icon> 返回列表</RouterLink>
        <RouterLink v-if="board?.meeting.meeting_no" class="btn btn-outline" :to="`/meetings/${board.meeting.meeting_no}`">
          <el-icon class="legacy-icon"><Calendar /></el-icon> 会议详情
        </RouterLink>
        <button v-if="board?.meeting.editable && rightColumn.length" class="btn btn-outline" type="button" @click="lockAgenda">
          <el-icon class="legacy-icon"><Check /></el-icon> 锁定议程
        </button>
        <button v-else-if="board?.meeting.status === 'agenda_locked'" class="btn btn-outline" type="button" @click="unlockAgenda">
          <el-icon class="legacy-icon"><Back /></el-icon> 解锁议程
        </button>
        <button class="btn btn-success" type="button" :disabled="!dirty || !board?.meeting.editable" @click="save">
          <el-icon class="legacy-icon"><Check /></el-icon> 保存议程
        </button>
      </div>
    </div>
    <div v-if="board && !board.meeting.editable" class="alert alert-info">当前会议状态为 {{ statusText(board.meeting.status) }}，议程只读。</div>

    <div id="agenda-board" class="agenda-board" :class="{ 'is-loading': loading }">
      <section class="card agenda-column" data-zone="pool">
        <header class="agenda-column-head">
          <h3 class="card-title"><el-icon class="legacy-icon"><Operation /></el-icon> 议题池 <span class="agenda-count">{{ board?.left_pool.length || 0 }}</span></h3>
          <p class="muted agenda-hint">拖入右侧加入议程</p>
        </header>
        <ul
          class="agenda-list agenda-drop-list"
          data-empty="左池暂无可挑选的议题"
          @dragover.prevent="dragOverZone = 'pool'"
          @dragleave="dragOverZone = ''"
          @drop.prevent="dropToPool"
          :class="{ 'drag-over': dragOverZone === 'pool' }"
        >
          <li
            v-for="topic in board?.left_pool || []"
            :key="topic.id"
            class="agenda-card"
            :class="{ dragging: dragState?.topic.id === topic.id }"
            :data-topic-id="topic.id"
            draggable="true"
            @dragstart="dragTopic(topic, 'pool', $event)"
            @dragend="clearDrag"
          >
            <div class="agenda-title-row">
              <span v-if="kindLabel(topic.kind)" class="agenda-kind">{{ kindLabel(topic.kind) }}</span>
              <span class="agenda-title">{{ topic.title }}</span>
              <span class="agenda-readiness" :class="readinessClass(topic.readiness.score)">完善度 {{ topic.readiness.score }}</span>
            </div>
            <div class="agenda-meta">
              <span class="agenda-meta-cell">{{ topic.category || '未分类' }} · {{ topic.procurement_scope || '-' }}</span>
              <span class="agenda-meta-cell">负责人 {{ topic.owner || '-' }}</span>
              <span class="agenda-meta-cell">提交人 {{ topic.requester || '-' }}</span>
              <span class="agenda-meta-cell">附件 {{ topic.attachment_count }}</span>
              <span class="agenda-meta-cell">时长 {{ topic.duration_minutes }} 分钟</span>
              <span v-if="topic.planned_start_at" class="agenda-meta-cell">预计 {{ formatTime(topic.planned_start_at) }}-{{ formatTime(topic.planned_end_at) }}</span>
            </div>
          </li>
        </ul>
      </section>

      <section class="card agenda-column" data-zone="agenda">
        <header class="agenda-column-head">
          <h3 class="card-title"><el-icon class="legacy-icon"><Calendar /></el-icon> 本次会议议程 <span class="agenda-count">{{ rightColumn.length }}</span></h3>
          <p class="muted agenda-hint">上下拖动调整顺序，拖回左侧即移出议程</p>
        </header>
        <ul
          class="agenda-list agenda-drop-list"
          data-empty="议程为空，从左侧拖入议题"
          @dragover.prevent="dragOverAgenda"
          @dragleave="dragOverZone = ''"
          @drop.prevent="dropToAgenda($event)"
          :class="{ 'drag-over': dragOverZone === 'agenda' }"
        >
          <li
            v-for="(topic, index) in rightColumn"
            :key="topic.id"
            class="agenda-card has-order"
            :class="{ dragging: dragState?.topic.id === topic.id }"
            :data-topic-id="topic.id"
            draggable="true"
            @dragstart="dragTopic(topic, 'agenda', $event)"
            @dragend="clearDrag"
          >
            <span class="agenda-order">{{ index + 1 }}</span>
            <div class="agenda-title-row">
              <span class="agenda-title">{{ topic.title }}</span>
              <span class="agenda-readiness" :class="readinessClass(topic.readiness.score)">完善度 {{ topic.readiness.score }}</span>
            </div>
            <div class="agenda-meta">
              <span class="agenda-meta-cell">{{ topic.category || '未分类' }} · {{ topic.procurement_scope || '-' }}</span>
              <span class="agenda-meta-cell">负责人 {{ topic.owner || '-' }}</span>
              <span class="agenda-meta-cell">提交人 {{ topic.requester || '-' }}</span>
              <span class="agenda-meta-cell">附件 {{ topic.attachment_count }}</span>
              <span class="agenda-meta-cell">时长 {{ topic.duration_minutes }} 分钟</span>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Back, Calendar, Check, List, Operation } from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getAgendaBoard, updateAgenda, type AgendaBoard, type AgendaTopic } from '../api/agenda'
import { updateMeetingStatusAction } from '../api/meetings'
import { formatDateTime, formatTime, statusText } from '../utils/format'

const route = useRoute()
const board = ref<AgendaBoard | null>(null)
const loading = ref(false)
const rightColumn = ref<AgendaTopic[]>([])
const dragState = ref<{ topic: AgendaTopic; from: 'pool' | 'agenda' } | null>(null)
const dragOverZone = ref('')
const agendaDropIndex = ref<number | null>(null)

const dirty = computed(() => {
  const origin = board.value?.right_column.map((topic) => topic.id).join(',')
  const current = rightColumn.value.map((topic) => topic.id).join(',')
  const leftOrigin = board.value?.right_column.length || 0
  return origin !== current || leftOrigin !== rightColumn.value.length
})

function kindLabel(kind: string) {
  if (kind === 'target') return '指定本会议'
  if (kind === 'open') return '开放提交'
  return ''
}

function readinessClass(score: number) {
  return score >= 70 ? 'ready' : score >= 40 ? 'preparing' : 'risk'
}

function dragTopic(topic: AgendaTopic, from: 'pool' | 'agenda', event: DragEvent) {
  dragState.value = { topic, from }
  // 旧系统使用原生 HTML5 拖拽。这里写入 topic id，确保拖到列表首位时浏览器也能稳定触发 drop。
  event.dataTransfer?.setData('text/id', String(topic.id))
  if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move'
}

function clearDrag() {
  dragOverZone.value = ''
  agendaDropIndex.value = null
  dragState.value = null
}

function removeDraggedFromCurrent() {
  if (!board.value || !dragState.value) return
  board.value.left_pool = board.value.left_pool.filter((item) => item.id !== dragState.value?.topic.id)
  rightColumn.value = rightColumn.value.filter((item) => item.id !== dragState.value?.topic.id)
}

function dropToPool() {
  if (!board.value || !dragState.value) return
  removeDraggedFromCurrent()
  board.value.left_pool.push({ ...dragState.value.topic })
  dragState.value = null
  dragOverZone.value = ''
  agendaDropIndex.value = null
}

function agendaInsertIndex(event: DragEvent) {
  const draggedId = dragState.value?.topic.id
  const list = event.currentTarget as HTMLElement | null
  const nextAgenda = rightColumn.value.filter((topic) => topic.id !== draggedId)
  if (!list) return nextAgenda.length

  // 与旧系统一致：按鼠标位置和每张卡片中线计算插入点，允许插入到第一张卡片前。
  const afterCard = Array
    .from(list.querySelectorAll<HTMLElement>('.agenda-card'))
    .filter((card) => Number(card.dataset.topicId) !== draggedId)
    .find((card) => {
      const rect = card.getBoundingClientRect()
      return event.clientY < rect.top + rect.height / 2
    })
  if (!afterCard) return nextAgenda.length

  const afterId = Number(afterCard.dataset.topicId)
  const index = nextAgenda.findIndex((topic) => topic.id === afterId)
  return index >= 0 ? index : nextAgenda.length
}

function dragOverAgenda(event: DragEvent) {
  dragOverZone.value = 'agenda'
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
  // 旧系统在 dragover 阶段按鼠标位置计算插入点，确保可以拖到第一张卡片之前。
  agendaDropIndex.value = agendaInsertIndex(event)
}

function dropToAgenda(event: DragEvent) {
  if (!board.value || !dragState.value) return
  const insertIndex = agendaDropIndex.value ?? agendaInsertIndex(event)
  removeDraggedFromCurrent()
  rightColumn.value.splice(Math.min(insertIndex, rightColumn.value.length), 0, { ...dragState.value.topic })
  dragState.value = null
  dragOverZone.value = ''
  agendaDropIndex.value = null
}

async function save() {
  if (!board.value) return
  const originalSet = new Set(board.value.right_column.map((topic) => topic.id))
  const currentSet = new Set(rightColumn.value.map((topic) => topic.id))
  const approve = rightColumn.value
    .filter((topic) => !originalSet.has(topic.id))
    .map((topic) => ({ id: topic.id, review_comment: topic.workflow_status === 'submitted' ? '同意加入议程' : '' }))
  const unbind = board.value.right_column
    .filter((topic) => !currentSet.has(topic.id))
    .map((topic) => ({ id: topic.id, review_comment: '议程调整' }))
  await updateAgenda(board.value.meeting.meeting_no, {
    expected_updated_at: board.value.meeting.updated_at,
    approve,
    unbind,
    reorder: rightColumn.value.map((topic) => topic.id)
  })
  ElMessage.success('议程已保存')
  await load()
}

async function lockAgenda() {
  if (!board.value) return
  await updateMeetingStatusAction(board.value.meeting.meeting_no, 'lock_agenda')
  ElMessage.success('议程已锁定')
  await load()
}

async function unlockAgenda() {
  if (!board.value) return
  await updateMeetingStatusAction(board.value.meeting.meeting_no, 'unlock_agenda')
  ElMessage.success('议程已解锁')
  await load()
}

async function load() {
  loading.value = true
  try {
    board.value = await getAgendaBoard(String(route.params.meetingNo))
    rightColumn.value = [...board.value.right_column]
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
