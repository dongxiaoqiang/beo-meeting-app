<template>
  <!-- 议程编排入口列表，对应旧系统 agenda/index.html，并补齐分页与独立字段筛选。 -->
  <section class="page legacy-list-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><List /></el-icon> 议程编排</h1>
        <p class="muted">挑选议题池中的 Topic，拖入会议议程并排序。</p>
      </div>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Search /></el-icon> 搜索与筛选</div>
      <ElForm class="agenda-filter-grid list-filter-form" @submit.prevent="applyFilters">
        <ElFormItem label="会议编号">
          <ElInput v-model="filters.meeting_no" clearable placeholder="会议编号" />
        </ElFormItem>
        <ElFormItem label="会议标题">
          <ElInput v-model="filters.title" clearable placeholder="会议标题" />
        </ElFormItem>
        <DateRangeFilter v-model:start-value="filters.meeting_date_start" v-model:end-value="filters.meeting_date_end" label="会议日期" />
        <ElFormItem label="会议地点">
          <ElInput v-model="filters.location_text" clearable placeholder="会议地点或方式" />
        </ElFormItem>
        <ElFormItem label="主持人">
          <ElInput v-model="filters.host_name" clearable placeholder="主持部门或账号" />
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="filters.status" clearable placeholder="全部状态">
            <ElOption label="草稿" value="draft" />
            <ElOption label="准备中" value="preparing" />
            <ElOption label="议程已锁定" value="agenda_locked" />
            <ElOption label="会议中" value="in_progress" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="议程 Topic">
          <ElSelect v-model="filters.has_bound" clearable placeholder="全部">
            <ElOption label="已有议程" value="yes" />
            <ElOption label="尚无议程" value="no" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="待编排池">
          <ElSelect v-model="filters.has_pool" clearable placeholder="全部">
            <ElOption label="有待编排" value="yes" />
            <ElOption label="无待编排" value="no" />
          </ElSelect>
        </ElFormItem>
        <FilterActionButtons :loading="loading" :reset-disabled="!hasActiveFilters" @reset="resetFilters" />
      </ElForm>
    </div>

    <div class="card">
      <div class="card-title">
        <span><el-icon class="legacy-icon"><Calendar /></el-icon> 可编排的会议</span>
        <span class="user-list-count">共 {{ total }} 条</span>
      </div>
      <div class="table-scroll meeting-table-wrap" :class="{ 'is-loading': loading }">
        <table class="meeting-table agenda-list-table">
          <thead>
            <tr>
              <th>会议编号</th>
              <th>标题</th>
              <th>会议时间</th>
              <th>会议地点</th>
              <th>主持人</th>
              <th>状态</th>
              <th>议程 Topic</th>
              <th>待编排池</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.meeting.id">
              <td>{{ row.meeting.meeting_no }}</td>
              <td><span class="table-cell-ellipsis">{{ row.meeting.title }}</span></td>
              <td>{{ meetingTimeText(row.meeting) }}</td>
              <td><span class="table-cell-ellipsis">{{ row.meeting.location_text || '-' }}</span></td>
              <td>{{ row.meeting.host_text || '-' }}</td>
              <td><span class="badge" :class="row.meeting.status">{{ statusText(row.meeting.status) }}</span></td>
              <td>{{ row.bound_count }}</td>
              <td>
                <span class="agenda-pool-count" :class="{ active: row.pool_count > 0 }">{{ row.pool_count }}</span>
              </td>
              <td>
                <RouterLink class="btn btn-outline" :to="`/agenda/${row.meeting.meeting_no}`">
                  <el-icon class="legacy-icon"><Edit /></el-icon> 进入编排
                </RouterLink>
              </td>
            </tr>
            <tr v-if="!rows.length && !loading"><td colspan="9" class="muted">当前没有符合条件的可编排会议</td></tr>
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
import { Calendar, Edit, List, Search } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { queryAgendaRows, type AgendaIndexRow } from '../api/agenda'
import DateRangeFilter from '../components/DateRangeFilter.vue'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import { useAuthStore } from '../stores/auth'
import { meetingTimeText, statusText } from '../utils/format'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'

const auth = useAuthStore()
const rows = ref<AgendaIndexRow[]>([])
const total = ref(0)
const loading = ref(false)
const defaultFilters = {
  meeting_no: '',
  title: '',
  location_text: '',
  host_name: '',
  status: '',
  has_bound: '',
  has_pool: '',
  meeting_date_start: '',
  meeting_date_end: ''
}
const cachedQuery = loadListQueryCache('agenda-index', defaultFilters, 10, auth.user?.id)
const filters = reactive({ ...cachedQuery.filters })
const pagination = reactive({ page: cachedQuery.page, page_size: cachedQuery.page_size })
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pagination.page_size)))
const hasActiveFilters = computed(() => Object.keys(defaultFilters).some((key) => String(filters[key as keyof typeof filters] || '') !== ''))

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

async function load() {
  loading.value = true
  try {
    saveListQueryCache('agenda-index', filters, pagination.page, pagination.page_size, auth.user?.id)
    const result = await queryAgendaRows(buildListPayload(filters, pagination.page, pagination.page_size))
    rows.value = result.items
    total.value = result.total
    pagination.page = result.page
    pagination.page_size = result.page_size
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
