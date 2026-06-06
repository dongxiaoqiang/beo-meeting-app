<template>
  <!-- 会议列表页，对应旧系统 meetings/list.html。 -->
  <section class="page legacy-list-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><List /></el-icon> 会议列表</h1>
        <p class="muted">管理采购 BEO Meeting 与 Topic 材料</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-outline copilot-header-trigger" type="button" title="打开 Copilot" @click="openCopilot">
          <el-icon class="legacy-icon"><MagicStick /></el-icon> Copilot
        </button>
        <RouterLink v-if="auth.canManageMeetings" class="btn btn-success" to="/meetings/create">
          <el-icon class="legacy-icon"><CirclePlus /></el-icon> 创建会议
        </RouterLink>
      </div>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Search /></el-icon> 搜索与筛选</div>
      <ElForm class="meeting-filter-grid list-filter-form" @submit.prevent="applyFilters">
        <ElFormItem label="会议编号">
          <ElInput v-model="filters.meeting_no" clearable placeholder="会议编号" />
        </ElFormItem>
        <ElFormItem label="会议标题">
          <ElInput v-model="filters.title" clearable placeholder="会议标题" />
        </ElFormItem>
        <DateRangeFilter v-model:start-value="filters.meeting_date_start" v-model:end-value="filters.meeting_date_end" label="会议日期" />
        <DateRangeFilter v-model:start-value="filters.created_start" v-model:end-value="filters.created_end" label="创建时间" />
        <ElFormItem label="会议室">
          <ElSelect v-model="filters.room" clearable filterable placeholder="全部会议室">
            <ElOption v-for="item in options.rooms" :key="item" :label="item" :value="item" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="会议方式">
          <ElSelect v-model="filters.meeting_method" clearable placeholder="全部会议方式">
            <ElOption label="线下" value="线下" />
            <ElOption label="Teams" value="Teams" />
            <ElOption label="混合" value="混合" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="主持人">
          <ElSelect v-model="filters.host_name" clearable filterable placeholder="全部主持人">
            <ElOption v-for="item in options.hosters" :key="item" :label="item" :value="item" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="filters.status" clearable placeholder="全部状态">
            <ElOption label="草稿" value="draft" />
            <ElOption label="准备中" value="preparing" />
            <ElOption label="议程已锁定" value="agenda_locked" />
            <ElOption label="会议中" value="in_progress" />
            <ElOption label="已完成" value="completed" />
            <ElOption label="已取消" value="cancelled" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="会议准备度">
          <ElSelect v-model="filters.readiness_status" clearable placeholder="全部会议准备度">
            <ElOption label="已就绪" value="ready" />
            <ElOption label="基本就绪" value="mostly_ready" />
            <ElOption label="准备中" value="preparing" />
            <ElOption label="风险" value="risk" />
            <ElOption label="未开始" value="not_started" />
          </ElSelect>
        </ElFormItem>
        <FilterActionButtons :loading="loading" @reset="resetFilters" />
      </ElForm>
    </div>

    <div class="card">
      <div class="card-title">
        <span><el-icon class="legacy-icon"><Tickets /></el-icon> 会议信息</span>
        <span class="user-list-count">共 {{ total }} 条</span>
      </div>
      <div class="table-scroll meeting-table-wrap" :class="{ 'is-loading': loading }">
        <table class="meeting-table">
          <thead>
            <tr>
              <th class="meeting-col-code">会议编号</th>
              <th class="meeting-col-title">会议标题</th>
              <th class="meeting-col-date">会议时间</th>
              <th class="meeting-col-location">会议地址</th>
              <th class="meeting-col-scope">采购方向</th>
              <th class="meeting-col-topic">Topic</th>
              <th class="meeting-col-readiness">会议准备度</th>
              <th class="meeting-col-host">主持人</th>
              <th class="meeting-col-status">状态</th>
              <th class="meeting-col-created">创建时间</th>
              <th class="meeting-col-updated">更新时间</th>
              <th class="meeting-col-actions">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.meeting.id">
              <td class="meeting-col-code">{{ row.meeting.meeting_no }}</td>
              <td class="meeting-col-title"><span class="table-cell-ellipsis">{{ row.meeting.title }}</span></td>
              <td class="meeting-col-date">{{ meetingTimeText(row.meeting) }}</td>
              <td class="meeting-col-location"><span class="table-cell-ellipsis">{{ row.meeting.location_text || '-' }}</span></td>
              <td class="meeting-col-scope">
                <div class="scope-chip-list">
                  <span v-for="scope in row.readiness.scope_labels || []" :key="scope" class="scope-chip">{{ scope }}</span>
                  <span v-if="!(row.readiness.scope_labels || []).length" class="muted">-</span>
                </div>
              </td>
              <td class="meeting-col-topic">
                <div class="topic-mix-cell">
                  <div class="topic-mix-total">
                    {{ auth.canManageMeetings ? '共' : '我的' }}
                    <strong>{{ row.readiness.topic_count || 0 }}</strong> 个 Topic
                  </div>
                  <div v-if="row.readiness.review_missing" class="topic-mix-review pending">{{ row.readiness.review_missing }} 个待 Review</div>
                  <div v-else-if="row.readiness.topic_count" class="topic-mix-review done">全部已审</div>
                </div>
              </td>
              <td class="meeting-col-readiness">
                <div class="readiness-cell">
                  <div class="readiness-line">
                    <strong>{{ row.readiness.score }}%</strong>
                    <span class="badge" :class="`readiness-${row.readiness.status_key}`">{{ row.readiness.status_label }}</span>
                  </div>
                  <div class="readiness-bar"><span :style="{ width: `${row.readiness.score}%` }"></span></div>
                </div>
              </td>
              <td class="meeting-col-host">{{ row.meeting.host_text || '-' }}</td>
              <td class="meeting-col-status"><span class="badge" :class="row.meeting.status">{{ statusText(row.meeting.status) }}</span></td>
              <td class="meeting-col-created">{{ formatDateTime(row.meeting.created_at) }}</td>
              <td class="meeting-col-updated">{{ formatDateTime(row.meeting.updated_at) }}</td>
              <td class="meeting-col-actions">
                <div class="row-actions meeting-action-group">
                  <button v-if="row.permissions?.can_view || row.permissions?.can_view_own_topics" class="icon-btn row-action-btn" type="button" title="查看" aria-label="查看" @click="$router.push(`/meetings/${row.meeting.meeting_no}`)">
                    <el-icon><View /></el-icon>
                  </button>
                  <button v-if="auth.canManageMeetings" class="icon-btn row-action-btn" type="button" title="更改" aria-label="更改" @click="$router.push(`/meetings/${row.meeting.meeting_no}/edit`)">
                    <el-icon><Edit /></el-icon>
                  </button>
                  <button v-if="auth.canManageMeetings" class="icon-btn row-action-btn row-action-danger" type="button" title="删除" aria-label="删除" @click="removeMeeting(row.meeting)">
                    <el-icon><Delete /></el-icon>
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!rows.length && !loading"><td colspan="12" class="muted">暂无会议信息</td></tr>
          </tbody>
        </table>
      </div>
      <div class="pagination list-pagination">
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
    </div>
  </section>
</template>

<script setup lang="ts">
import { CirclePlus, Delete, Edit, List, MagicStick, Search, Tickets, View } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { deleteMeeting, getMeetingOptions, queryMeetingPage, type Meeting, type MeetingListRow } from '../api/meetings'
import DateRangeFilter from '../components/DateRangeFilter.vue'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import { useAuthStore } from '../stores/auth'
import { formatDateTime, meetingTimeText, statusText } from '../utils/format'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'

const auth = useAuthStore()
const rows = ref<MeetingListRow[]>([])
const total = ref(0)
const loading = ref(false)
const options = reactive({ rooms: [] as string[], hosters: [] as string[] })
const defaultFilters = { meeting_no: '', title: '', room: '', meeting_method: '', host_name: '', status: '', procurement_scope: '', topic_category: '', readiness_status: '', meeting_date_start: '', meeting_date_end: '', created_start: '', created_end: '' }
const cachedQuery = loadListQueryCache('meetings', defaultFilters, 10, auth.user?.id)
const filters = reactive({ ...cachedQuery.filters })
const pagination = reactive({ page: cachedQuery.page, page_size: cachedQuery.page_size })
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pagination.page_size)))

function openCopilot() {
  window.dispatchEvent(new CustomEvent('beo:open-copilot'))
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

async function removeMeeting(meeting: Meeting) {
  await ElMessageBox.confirm('确认删除这场会议吗？相关 Topic、附件和会议纪要也会删除。', '删除确认', { type: 'warning' })
  await deleteMeeting(meeting.meeting_no)
  ElMessage.success('会议已删除')
  await load()
}

async function loadOptions() {
  const result = await getMeetingOptions()
  options.rooms = result.rooms
  options.hosters = result.hosters
}

async function load() {
  loading.value = true
  try {
    saveListQueryCache('meetings', filters, pagination.page, pagination.page_size, auth.user?.id)
    const result = await queryMeetingPage(buildListPayload(filters, pagination.page, pagination.page_size))
    rows.value = result.items
    total.value = result.total
    pagination.page = result.page
    pagination.page_size = result.page_size
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await Promise.all([load(), loadOptions()])
})
</script>
