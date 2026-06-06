<template>
  <!-- 通知中心页：展示当前用户站内消息，并提供已读处理和业务跳转。 -->
  <section class="page notifications-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><Bell /></el-icon> 通知中心</h1>
        <p class="muted">会议、Topic 审批、议程调整和会后行动项提醒</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" type="button" @click="load">
          <el-icon class="legacy-icon"><Refresh /></el-icon> 刷新
        </button>
        <button class="btn btn-outline" type="button" @click="refreshMeetingReminders">
          <el-icon class="legacy-icon"><Calendar /></el-icon> 会议提醒
        </button>
        <button class="btn btn-outline" type="button" @click="refreshActionReminders">
          <el-icon class="legacy-icon"><Clock /></el-icon> 行动项提醒
        </button>
        <button class="btn" type="button" :disabled="!unreadCount" @click="readAll">
          <el-icon class="legacy-icon"><Check /></el-icon> 全部已读
        </button>
      </div>
    </div>

    <div class="card notification-filter-card">
      <div class="card-title"><el-icon class="legacy-icon"><Search /></el-icon> 搜索与筛选</div>
      <ElForm class="notification-filter-row list-filter-form" @submit.prevent="applyFilters">
        <ElFormItem label="通知标题">
          <ElInput v-model="filters.title" clearable placeholder="通知标题" />
        </ElFormItem>
        <ElFormItem label="通知内容">
          <ElInput v-model="filters.content" clearable placeholder="通知内容" />
        </ElFormItem>
        <ElFormItem label="关联对象">
          <ElInput v-model="filters.target_label" clearable placeholder="关联对象" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="filters.category" clearable placeholder="全部类型" @change="applyFilters">
            <ElOption label="会议" value="meeting" />
            <ElOption label="Topic" value="topic" />
            <ElOption label="议程" value="agenda" />
            <ElOption label="行动项" value="followup" />
            <ElOption label="系统" value="system" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="关联类型">
          <ElSelect v-model="filters.target_type" clearable placeholder="全部关联类型" @change="applyFilters">
            <ElOption label="会议" value="meeting" />
            <ElOption label="Topic" value="topic" />
            <ElOption label="议程" value="agenda" />
            <ElOption label="行动项" value="followup" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="已读状态">
          <ElSelect v-model="filters.read_status" clearable placeholder="全部已读状态" @change="applyFilters">
            <ElOption label="未读" value="unread" />
            <ElOption label="已读" value="read" />
          </ElSelect>
        </ElFormItem>
        <DateRangeFilter v-model:start-value="filters.created_start" v-model:end-value="filters.created_end" label="通知时间" />
        <FilterActionButtons :loading="loading" :reset-disabled="!hasActiveFilters" @reset="resetFilters" />
        <span v-if="hasActiveFilters" class="notification-filter-state">{{ activeFilterText }}</span>
      </ElForm>
    </div>

    <div class="card notification-list-card">
      <div class="card-title">
        <span><el-icon class="legacy-icon"><Message /></el-icon> 我的通知</span>
        <span class="user-list-count">共 {{ total }} 条 · 未读 {{ unreadCount }} 条</span>
      </div>
      <div class="notification-list" :class="{ 'is-loading': loading }">
        <article
          v-for="item in items"
          :key="item.id"
          class="notification-row"
          :class="{ unread: !item.read_at }"
        >
          <div class="notification-main">
            <div class="notification-head">
              <strong>{{ item.title }}</strong>
              <span class="notification-category">{{ categoryText(item.category) }}</span>
            </div>
            <p>{{ item.content || '暂无通知详情' }}</p>
            <div class="notification-meta">
              <span>{{ formatDateTime(item.created_at) }}</span>
              <span v-if="item.target_label">关联：{{ item.target_label }}</span>
              <span>{{ item.read_at ? '已读' : '未读' }}</span>
              <span class="notification-channel">站内已生成</span>
              <span class="notification-email-status" :class="emailStatusClass(item)" :title="emailStatusTitle(item)">
                {{ emailStatusText(item) }}
              </span>
            </div>
          </div>
          <div class="notification-actions">
            <button v-if="!item.read_at" class="btn btn-secondary btn-sm" type="button" @click="markRead(item)">
              <el-icon class="legacy-icon"><Check /></el-icon> 已读
            </button>
            <button v-if="item.link" class="btn btn-sm" type="button" @click="openItem(item)">
              <el-icon class="legacy-icon"><Right /></el-icon> 查看
            </button>
          </div>
        </article>
        <div v-if="!items.length && !loading" class="empty-state muted">暂无通知。</div>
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
import { Bell, Calendar, Check, Clock, Message, Refresh, Right, Search } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { generateActionItemReminders, generateMeetingReminders, queryNotifications, markAllNotificationsRead, markNotificationRead, type NotificationItem } from '../api/notifications'
import DateRangeFilter from '../components/DateRangeFilter.vue'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import { formatDateTime } from '../utils/format'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'

const router = useRouter()
const items = ref<NotificationItem[]>([])
const total = ref(0)
const unreadCount = ref(0)
const loading = ref(false)
const defaultFilters = { title: '', content: '', target_label: '', category: '', target_type: '', read_status: '', created_start: '', created_end: '' }
const cachedQuery = loadListQueryCache('notifications', defaultFilters, 10)
const filters = reactive({ ...cachedQuery.filters })
const pagination = reactive({ page: cachedQuery.page, page_size: cachedQuery.page_size })
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pagination.page_size)))
const hasActiveFilters = computed(() => Object.values(filters).some((value) => String(value || '').trim()))
const activeFilterText = computed(() => {
  const parts = []
  if (filters.title.trim()) parts.push(`标题：${filters.title.trim()}`)
  if (filters.content.trim()) parts.push(`内容：${filters.content.trim()}`)
  if (filters.target_label.trim()) parts.push(`关联：${filters.target_label.trim()}`)
  if (filters.category) parts.push(`类型：${categoryText(filters.category)}`)
  if (filters.read_status === 'unread') parts.push('未读')
  if (filters.read_status === 'read') parts.push('已读')
  return parts.join(' · ')
})

function categoryText(category: string) {
  return ({ topic: 'Topic', agenda: '议程', meeting: '会议', followup: '行动项', system: '系统' } as Record<string, string>)[category] || category
}

// 邮件投递状态是通知闭环的补充信息，不影响站内通知已读状态。
function latestEmailDelivery(item: NotificationItem) {
  const deliveries = item.email_deliveries || []
  return deliveries.length ? deliveries[deliveries.length - 1] : null
}

function emailStatusText(item: NotificationItem) {
  const delivery = latestEmailDelivery(item)
  if (!delivery) return '邮件未外发'
  if (delivery.status === 'sent') return '邮件已发送'
  if (delivery.status === 'pending') return '邮件待发送'
  if (delivery.status === 'failed') return '邮件发送失败'
  if (delivery.status === 'skipped') {
    if (delivery.error_message === '用户未维护邮箱') return '未配置邮箱'
    if (delivery.error_message === '邮件通知已关闭') return '邮件已关闭'
    return '邮件已跳过'
  }
  return `邮件${delivery.status}`
}

function emailStatusClass(item: NotificationItem) {
  const status = latestEmailDelivery(item)?.status || 'none'
  return `email-${status}`
}

function emailStatusTitle(item: NotificationItem) {
  const delivery = latestEmailDelivery(item)
  if (!delivery) return '该通知暂无邮件外发记录'
  const recipient = delivery.recipient ? `收件人：${delivery.recipient}` : '收件人未维护'
  return delivery.error_message ? `${recipient}；${delivery.error_message}` : recipient
}

async function load() {
  loading.value = true
  try {
    saveListQueryCache('notifications', filters, pagination.page, pagination.page_size)
    const result = await queryNotifications(buildListPayload(filters, pagination.page, pagination.page_size))
    items.value = result.items
    total.value = result.total
    pagination.page = result.page
    pagination.page_size = result.page_size
    unreadCount.value = result.unread_count
    window.dispatchEvent(new CustomEvent('beo:notifications-refresh'))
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

async function markRead(item: NotificationItem) {
  await markNotificationRead(item.id)
  await load()
}

async function readAll() {
  await markAllNotificationsRead()
  ElMessage.success('通知已全部标记为已读')
  await load()
}

async function refreshActionReminders() {
  const result = await generateActionItemReminders()
  ElMessage.success(result.created ? `已生成 ${result.created} 条行动项提醒` : '暂无新的行动项提醒')
  await load()
}

async function refreshMeetingReminders() {
  const result = await generateMeetingReminders()
  ElMessage.success(result.created ? `已生成 ${result.created} 条会议提醒` : '暂无新的会议提醒')
  await load()
}

async function openItem(item: NotificationItem) {
  if (!item.read_at) {
    await markNotificationRead(item.id)
  }
  window.dispatchEvent(new CustomEvent('beo:notifications-refresh'))
  await router.push(item.link || '/notifications')
}

onMounted(load)
</script>
