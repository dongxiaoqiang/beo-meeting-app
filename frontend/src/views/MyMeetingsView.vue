<template>
  <!-- 我的会议页：按当前用户与会议的关系聚合会前、会中、会后待办。 -->
  <section class="page my-meetings-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><Memo /></el-icon> 我的会议</h1>
        <p class="muted">聚合我主持、组织、提报 Topic 或负责行动项的 BEO Meeting</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" type="button" @click="load">
          <el-icon class="legacy-icon"><Refresh /></el-icon> 刷新
        </button>
      </div>
    </div>

    <section class="card my-meeting-overview">
      <div class="my-meeting-summary">
        <div class="my-meeting-metric">
          <span>相关会议</span>
          <strong>{{ total }}</strong>
        </div>
        <div class="my-meeting-metric">
          <span>我的 Topic</span>
          <strong>{{ totalTopics }}</strong>
        </div>
        <div class="my-meeting-metric">
          <span>待处理行动项</span>
          <strong>{{ pendingActions }}</strong>
        </div>
      </div>
      <ElForm class="my-meeting-filter-bar list-filter-form" @submit.prevent="applyFilters">
        <ElFormItem label="会议编号">
          <ElInput v-model="filters.meeting_no" clearable placeholder="会议编号" />
        </ElFormItem>
        <ElFormItem label="会议标题">
          <ElInput v-model="filters.title" clearable placeholder="会议标题" />
        </ElFormItem>
        <ElFormItem label="会议地点">
          <ElInput v-model="filters.location_text" clearable placeholder="会议地点" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="filters.status" clearable placeholder="全部状态" @change="applyFilters">
            <ElOption label="草稿" value="draft" />
            <ElOption label="准备中" value="preparing" />
            <ElOption label="议程已锁定" value="agenda_locked" />
            <ElOption label="会议中" value="in_progress" />
            <ElOption label="已完成" value="completed" />
            <ElOption label="已取消" value="cancelled" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="我的角色">
          <ElSelect v-model="filters.my_role" clearable placeholder="全部我的角色" @change="applyFilters">
            <ElOption label="主持人" value="主持人" />
            <ElOption label="组织人" value="组织人" />
            <ElOption label="记录人" value="记录人" />
            <ElOption label="Topic 提报人" value="Topic 提报人" />
            <ElOption label="参会人（会后可见）" value="参会人（会后可见）" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="待办状态">
          <ElSelect v-model="filters.has_todo" clearable placeholder="全部待办状态" @change="applyFilters">
            <ElOption label="有待办" value="yes" />
            <ElOption label="无待办" value="no" />
          </ElSelect>
        </ElFormItem>
        <DateRangeFilter v-model:start-value="filters.meeting_date_start" v-model:end-value="filters.meeting_date_end" label="会议日期" />
        <FilterActionButtons :loading="loading" :reset-disabled="!hasActiveFilters" @reset="resetFilters" />
      </ElForm>
    </section>

    <div class="my-meeting-workbench">
      <section class="my-meeting-main">
        <div class="my-meeting-section-head">
          <div>
            <h2><el-icon class="legacy-icon"><Tickets /></el-icon> 我的会议清单</h2>
            <p class="muted">按个人角色聚合会议，优先展示与你相关的会前准备、会中入口和会后追踪。</p>
          </div>
          <span class="user-list-count">共 {{ total }} 条</span>
        </div>

        <div class="my-meeting-card-list" :class="{ 'is-loading': loading }">
          <article v-for="row in rows" :key="row.meeting.id" class="my-meeting-card">
            <div class="my-meeting-card-main">
              <div class="my-meeting-card-head">
                <div>
                  <div class="my-meeting-code">{{ row.meeting.meeting_no }}</div>
                  <h3>{{ row.meeting.title }}</h3>
                </div>
                <span class="badge" :class="row.meeting.status">{{ statusText(row.meeting.status) }}</span>
              </div>

              <div class="my-meeting-meta-grid">
                <div>
                  <span>会议时间</span>
                  <strong>{{ meetingTimeText(row.meeting) }}</strong>
                </div>
                <div>
                  <span>会议地址</span>
                  <strong>{{ row.meeting.location_text || '-' }}</strong>
                </div>
                <div>
                  <span>我的待办</span>
                  <strong>Topic {{ row.my_topic_count }} · 行动项 {{ row.my_action_item_count }}</strong>
                </div>
              </div>

              <div class="my-meeting-card-foot">
                <div class="scope-chip-list my-role-chip-list">
                  <span v-for="role in row.role_labels" :key="role" class="scope-chip">{{ role }}</span>
                </div>
                <strong v-if="row.pending_action_item_count" class="my-pending-pill">待处理 {{ row.pending_action_item_count }}</strong>
              </div>
            </div>

            <aside class="my-meeting-card-side">
              <div class="readiness-cell my-meeting-readiness">
                <div class="readiness-line">
                  <strong>{{ row.readiness.score }}%</strong>
                  <span class="badge" :class="`readiness-${row.readiness.status_key}`">{{ row.readiness.status_label }}</span>
                </div>
                <div class="readiness-bar"><span :style="{ width: `${row.readiness.score}%` }"></span></div>
              </div>
              <div class="row-actions my-meeting-card-actions">
                <button v-if="canOpenDetail(row)" class="btn btn-outline btn-sm" type="button" @click="$router.push(`/meetings/${row.meeting.meeting_no}`)">
                  <el-icon class="legacy-icon"><View /></el-icon> 详情
                </button>
                <button v-if="canOpenLive(row)" class="btn btn-sm" type="button" @click="$router.push(`/meetings/${row.meeting.meeting_no}/live`)">
                  <el-icon class="legacy-icon"><VideoPlay /></el-icon> 会中
                </button>
                <button v-if="row.permissions?.can_view_followup" class="btn btn-outline btn-sm" type="button" @click="$router.push(`/meetings/${row.meeting.meeting_no}?view=followup`)">
                  <el-icon class="legacy-icon"><Checked /></el-icon> 追踪
                </button>
              </div>
            </aside>
          </article>

          <div v-if="!rows.length && !loading" class="my-meeting-empty">
            <strong>暂无与你相关的会议</strong>
            <span>你主持、组织、提报 Topic 或负责行动项的会议会显示在这里。</span>
          </div>
        </div>

        <div class="pagination list-pagination my-meeting-card-pagination">
          <span class="muted">共 {{ total }} 条，第 {{ pagination.page }} / {{ totalPages }} 页</span>
          <label class="page-size-select">
            每页
            <select v-model.number="pagination.page_size" :disabled="loading" @change="changePageSize">
              <option :value="10">10</option>
              <option :value="20">20</option>
              <option :value="50">50</option>
              <option :value="100">100</option>
            </select>
            条
          </label>
          <button class="btn btn-outline btn-sm" type="button" :disabled="pagination.page <= 1 || loading" @click="changePage(pagination.page - 1)">上一页</button>
          <button class="btn btn-outline btn-sm" type="button" :disabled="pagination.page >= totalPages || loading" @click="changePage(pagination.page + 1)">下一页</button>
        </div>
      </section>

      <aside class="card my-action-card">
        <div class="card-title">
          <span><el-icon class="legacy-icon"><Checked /></el-icon> 我的行动项</span>
          <span class="user-list-count">{{ myActionItems.length }} 条</span>
        </div>
        <div class="my-action-list" :class="{ 'is-loading': loading }">
          <article v-for="item in myActionItems" :key="item.id" class="my-action-row">
            <div class="my-action-main">
              <div class="my-action-title">
                <strong>{{ item.title }}</strong>
                <span class="badge" :class="item.status">{{ actionStatusText(item.status) }}</span>
              </div>
              <p>{{ item.description || '暂无补充说明' }}</p>
              <div class="notification-meta">
                <span>{{ item.meeting_no }} · {{ item.meeting_title }}</span>
                <span>截止 {{ formatDateTime(item.due_at) }}</span>
              </div>
            </div>
            <div class="row-actions meeting-action-group">
              <button v-if="item.meeting_finished" class="btn btn-outline btn-sm" type="button" @click="$router.push(`/meetings/${item.meeting_no}?view=followup`)">
                查看
              </button>
              <span v-else class="badge">会后可处理</span>
              <button v-if="item.meeting_finished && item.status === 'todo'" class="btn btn-secondary btn-sm" type="button" @click="changeActionStatus(item, 'doing')">
                开始处理
              </button>
              <button v-if="item.meeting_finished && item.status !== 'done' && item.status !== 'closed'" class="btn btn-success btn-sm" type="button" @click="changeActionStatus(item, 'done')">
                完成
              </button>
            </div>
          </article>
          <div v-if="!myActionItems.length && !loading" class="my-action-empty">
            <strong>暂无待处理行动项</strong>
            <span>会议结束后，分配给你的行动项会在这里集中处理。</span>
          </div>
        </div>
      </aside>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Checked, Memo, Refresh, Search, Tickets, VideoPlay, View } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { queryMyMeetingPage, updateMyActionItemStatus, type MeetingActionItem, type MyMeetingRow } from '../api/meetings'
import DateRangeFilter from '../components/DateRangeFilter.vue'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import { actionStatusText, formatDateTime, meetingTimeText, statusText } from '../utils/format'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'

const rows = ref<MyMeetingRow[]>([])
const total = ref(0)
const loading = ref(false)
const defaultFilters = { meeting_no: '', title: '', location_text: '', status: '', my_role: '', has_todo: '', meeting_date_start: '', meeting_date_end: '' }
const cachedQuery = loadListQueryCache('my-meetings', defaultFilters, 10)
const filters = reactive({ ...cachedQuery.filters })
const pagination = reactive({ page: cachedQuery.page, page_size: cachedQuery.page_size })

const totalTopics = computed(() => rows.value.reduce((sum, row) => sum + row.my_topic_count, 0))
const pendingActions = computed(() => rows.value.reduce((sum, row) => sum + row.pending_action_item_count, 0))
const myActionItems = computed(() => rows.value.flatMap((row) => row.my_action_items || []))
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pagination.page_size)))
const hasActiveFilters = computed(() => Object.values(filters).some((value) => String(value || '').trim()))

function canOpenLive(row: MyMeetingRow) {
  return Boolean(row.permissions?.can_control_live)
}

function canOpenDetail(row: MyMeetingRow) {
  return Boolean(row.permissions?.can_view || row.permissions?.can_view_own_topics)
}

async function load() {
  loading.value = true
  try {
    saveListQueryCache('my-meetings', filters, pagination.page, pagination.page_size)
    const result = await queryMyMeetingPage(buildListPayload(filters, pagination.page, pagination.page_size))
    rows.value = result.items
    total.value = result.total
    pagination.page = result.page
    pagination.page_size = result.page_size
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  pagination.page = 1
  void load()
}

function resetFilters() {
  Object.assign(filters, defaultFilters)
  pagination.page = 1
  void load()
}

function changePage(nextPage: number) {
  pagination.page = Math.min(Math.max(nextPage, 1), totalPages.value)
  void load()
}

function changePageSize() {
  pagination.page = 1
  void load()
}

async function changeActionStatus(item: MeetingActionItem & { meeting_no: string; meeting_finished: boolean }, status: string) {
  if (!item.meeting_finished) {
    ElMessage.warning('会议结束后才可处理行动项')
    return
  }
  await updateMyActionItemStatus(item.meeting_no, item.id, status)
  ElMessage.success('行动项状态已更新')
  await load()
}

onMounted(load)
</script>
