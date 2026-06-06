<template>
  <!-- 操作记录页，对应旧系统 admin/audit_logs.html。 -->
  <section class="page legacy-list-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><Tickets /></el-icon> 操作记录</h1>
        <p class="muted">查看所有用户的关键业务动作与对象变更</p>
      </div>
      <RouterLink class="btn btn-secondary" to="/admin"><el-icon class="legacy-icon"><Back /></el-icon> 返回管理首页</RouterLink>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Search /></el-icon> 筛选</div>
      <ElForm class="audit-filter-grid list-filter-form" @submit.prevent="applyFilters">
        <ElFormItem label="操作用户">
          <UserRemoteSelect v-model="filters.user_id" empty-text="全部用户" placeholder="操作用户" />
        </ElFormItem>
        <ElFormItem label="登录账号">
          <ElInput v-model="filters.username" clearable placeholder="登录账号" />
        </ElFormItem>
        <ElFormItem label="显示名称">
          <ElInput v-model="filters.display_name" clearable placeholder="显示名称" />
        </ElFormItem>
        <ElFormItem label="操作">
          <ElSelect v-model="filters.action" clearable placeholder="全部操作">
            <ElOption v-for="action in actionOptions" :key="action" :label="actionText(action)" :value="action" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="对象类型">
          <ElSelect v-model="filters.target_type" clearable placeholder="全部对象">
            <ElOption label="会议" value="meeting" />
            <ElOption label="Topic" value="topic" />
            <ElOption label="附件" value="attachment" />
            <ElOption label="用户" value="user" />
            <ElOption label="用户组" value="group" />
            <ElOption label="配置" value="config" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="对象名称">
          <ElInput v-model="filters.target_label" clearable placeholder="对象名称" />
        </ElFormItem>
        <ElFormItem label="请求方法">
          <ElSelect v-model="filters.request_method" clearable placeholder="全部方法">
            <ElOption label="POST" value="POST" />
            <ElOption label="PUT" value="PUT" />
            <ElOption label="PATCH" value="PATCH" />
            <ElOption label="DELETE" value="DELETE" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="请求路径">
          <ElInput v-model="filters.request_path" clearable placeholder="请求路径" />
        </ElFormItem>
        <ElFormItem label="IP 地址">
          <ElInput v-model="filters.ip_address" clearable placeholder="IP 地址" />
        </ElFormItem>
        <DateRangeFilter v-model:start-value="filters.created_start" v-model:end-value="filters.created_end" label="操作时间" />
        <FilterActionButtons :loading="loading" @reset="resetFilters" />
      </ElForm>
    </div>

    <div class="card">
      <div class="card-title">
        <span><el-icon class="legacy-icon"><Tickets /></el-icon> 记录列表</span>
        <span class="user-list-count">共 {{ total }} 条</span>
      </div>
      <div class="table-scroll meeting-table-wrap" :class="{ 'is-loading': loading }">
        <table class="audit-table">
          <thead>
            <tr><th>时间</th><th>用户</th><th>角色</th><th>操作</th><th>对象</th><th>业务详情</th></tr>
          </thead>
          <tbody>
            <tr v-for="log in rows" :key="log.id">
              <td>{{ formatDateTime(log.created_at) }}</td>
              <td>{{ log.display_name_snapshot || log.username_snapshot || '-' }}</td>
              <td>{{ roleText(log.role_snapshot) }}</td>
              <td>{{ actionText(log.action) }}</td>
              <td class="audit-target-cell">
                <strong class="audit-target-label">{{ targetTypeText(log.target_type) }}</strong>
                <span class="audit-target-name muted" :title="log.target_label || '-'">{{ log.target_label || '-' }}</span>
              </td>
              <td class="audit-metadata">
                <div v-if="metadataChips(log).length" class="audit-chips">
                  <span v-for="chip in metadataChips(log)" :key="chip.label" class="audit-chip">
                    <span class="audit-chip-label">{{ chip.label }}</span>
                    <span class="audit-chip-value">{{ chip.value }}</span>
                  </span>
                </div>
                <span v-else class="muted">-</span>
              </td>
            </tr>
            <tr v-if="!rows.length && !loading"><td colspan="6" class="muted">暂无操作记录</td></tr>
          </tbody>
        </table>
      </div>
      <div class="pagination list-pagination">
        <span class="muted">共 {{ total }} 条，第 {{ pagination.page }} / {{ pages }} 页</span>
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
        <button class="btn btn-outline btn-sm" type="button" :disabled="pagination.page <= 1" @click="changePage(pagination.page - 1)">上一页</button>
        <button class="btn btn-outline btn-sm" type="button" :disabled="pagination.page >= pages" @click="changePage(pagination.page + 1)">下一页</button>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Back, Refresh, Search, Tickets } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { queryAuditLogs, type AuditLog } from '../api/admin'
import DateRangeFilter from '../components/DateRangeFilter.vue'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import UserRemoteSelect from '../components/UserRemoteSelect.vue'
import { actionText, formatDateTime } from '../utils/format'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'

const rows = ref<AuditLog[]>([])
const total = ref(0)
const loading = ref(false)
const defaultFilters = { user_id: null as number | null, username: '', display_name: '', action: '', target_type: '', target_label: '', request_method: '', request_path: '', ip_address: '', created_start: '', created_end: '' }
const cachedQuery = loadListQueryCache('audit-logs', defaultFilters, 10)
const filters = reactive({ ...cachedQuery.filters })
const pagination = reactive({ page: cachedQuery.page, page_size: cachedQuery.page_size })
const pages = computed(() => Math.max(1, Math.ceil(total.value / pagination.page_size)))
const actionOptions = [
  'create_meeting',
  'update_meeting',
  'delete_meeting',
  'create_topic_draft',
  'submit_topic',
  'approve_topic',
  'reject_topic',
  'update_minutes',
  'create_user',
  'update_user',
  'update_config'
]

function roleText(role?: string | null) {
  if (role === 'admin') return '管理员'
  if (role === 'group_leader') return '组长'
  return '普通用户'
}

function targetTypeText(value?: string | null) {
  return ({ meeting: '会议', topic: 'Topic', attachment: '附件', user: '用户', group: '用户组', config: '配置' } as Record<string, string>)[value || ''] || value || '-'
}

function metadataChips(log: AuditLog) {
  return Object.entries(log.metadata_json || {})
    .filter(([, value]) => value !== null && value !== undefined && value !== '')
    .slice(0, 6)
    .map(([label, value]) => ({ label, value: typeof value === 'object' ? JSON.stringify(value) : String(value) }))
}

function resetFilters() {
  Object.assign(filters, defaultFilters)
  pagination.page = 1
  void load()
}

function applyFilters() {
  pagination.page = 1
  void load()
}

async function changePage(page: number) {
  pagination.page = page
  await load()
}

async function changePageSize() {
  pagination.page = 1
  await load()
}

async function load() {
  loading.value = true
  try {
    saveListQueryCache('audit-logs', filters, pagination.page, pagination.page_size)
    const result = await queryAuditLogs(buildListPayload(filters, pagination.page, pagination.page_size))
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
