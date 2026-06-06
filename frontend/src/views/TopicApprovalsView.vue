<template>
  <!-- Topic 审批页，对应旧系统 admin/topic_approvals.html。 -->
  <section class="page topic-approvals-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><Checked /></el-icon> Topic 审批</h1>
        <p class="muted">集中处理普通用户提交到会议的 Topic 申请。</p>
      </div>
      <RouterLink class="btn btn-secondary" to="/admin">
        <el-icon class="legacy-icon"><Back /></el-icon> 返回管理首页
      </RouterLink>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Search /></el-icon> 搜索与筛选</div>
      <ElForm class="meeting-filter-grid topic-approval-filter-grid list-filter-form" @submit.prevent="applyFilters">
        <ElFormItem label="Topic 标题">
          <ElInput v-model="filters.title" clearable placeholder="Topic 标题" />
        </ElFormItem>
        <ElFormItem label="汇报人">
          <ElInput v-model="filters.owner" clearable placeholder="汇报人" />
        </ElFormItem>
        <ElFormItem label="采购方向">
          <ElSelect v-model="filters.procurement_scope" clearable placeholder="全部采购方向">
            <ElOption label="IDP" value="IDP" />
            <ElOption label="TPE" value="TPE" />
            <ElOption label="TPM" value="TPM" />
            <ElOption label="BEP" value="BEP" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="类别">
          <ElSelect v-model="filters.topic_category" clearable placeholder="全部类别">
            <ElOption label="提案" value="提案" />
            <ElOption label="决策" value="决策" />
            <ElOption label="同步" value="同步" />
            <ElOption label="风险" value="风险" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="提交人">
          <ElInput v-model="filters.requester_name" clearable placeholder="提交人" />
        </ElFormItem>
        <ElFormItem label="目标会议">
          <ElInput v-model="filters.target_meeting_no" clearable placeholder="目标会议编号" />
        </ElFormItem>
        <DateRangeFilter v-model:start-value="filters.submitted_start" v-model:end-value="filters.submitted_end" label="提交时间" />
        <FilterActionButtons :loading="loading" @reset="resetFilters" />
      </ElForm>
    </div>

    <div class="card topic-approval-card">
      <div class="card-title topic-approval-title">
        <span><el-icon class="legacy-icon"><Tickets /></el-icon> 待审批 Topic</span>
        <span class="approval-count-pill" :aria-label="`待审批 Topic 共 ${total} 条`">共 {{ total }} 条</span>
      </div>
      <div class="approval-list topic-approval-list" :class="{ 'is-loading': loading }">
        <article v-for="topic in topics" :key="topic.id" class="approval-row topic-approval-row">
          <div class="topic-approval-main">
            <div class="topic-approval-head">
              <div class="topic-approval-heading">
                <span class="topic-approval-mark"></span>
                <strong>{{ topic.title }}</strong>
              </div>
              <div class="topic-approval-tags">
                <span class="topic-chip">{{ topic.category || '未分类' }}</span>
                <span class="topic-chip topic-chip-scope">{{ topic.procurement_scope || '-' }}</span>
                <span class="topic-chip topic-chip-muted">提交人：{{ requesterText(topic) }}</span>
              </div>
            </div>

            <div class="topic-approval-meeting" :class="{ 'is-open-submit': !topic.requested_meeting_no }">
              <span>目标会议</span>
              <strong>{{ meetingText(topic) }}</strong>
            </div>

            <div class="topic-approval-summary">
              <div class="topic-approval-field">
                <span>背景</span>
                <p>{{ summaryText(topic.background, '未填写背景') }}</p>
              </div>
              <div class="topic-approval-field">
                <span>目的</span>
                <p>{{ summaryText(topic.purpose, '未填写目的') }}</p>
              </div>
            </div>
          </div>

          <aside class="approval-actions topic-approval-actions">
            <div class="topic-approval-action-row">
              <button class="btn btn-outline btn-sm" type="button" :disabled="!topic.requested_meeting_no" @click="goMeeting(topic)">
              <el-icon class="legacy-icon"><Calendar /></el-icon> 查看会议
              </button>
              <button class="btn btn-success btn-sm" type="button" @click="approve(topic)">
              <el-icon class="legacy-icon"><Check /></el-icon> 通过
              </button>
            </div>
            <form class="approval-reject-form topic-reject-form" @submit.prevent="reject(topic)">
              <input v-model="rejectComments[topic.id]" name="review_comment" placeholder="驳回原因" />
              <button class="btn btn-secondary btn-sm" type="submit">
                <el-icon class="legacy-icon"><Close /></el-icon> 驳回
              </button>
            </form>
          </aside>
        </article>
        <div v-if="!topics.length && !loading" class="topic-approval-empty">
          <el-icon class="legacy-icon"><Checked /></el-icon>
          <p>暂无待审批 Topic。</p>
        </div>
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
import { Back, Calendar, Check, Checked, Close, Refresh, Search, Tickets } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import DateRangeFilter from '../components/DateRangeFilter.vue'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'
import { approveTopic, queryApprovalsPage, rejectTopic, type TopicApproval } from '../api/topics'

const router = useRouter()
const topics = ref<TopicApproval[]>([])
const total = ref(0)
const loading = ref(false)
const rejectComments = reactive<Record<number, string>>({})
const defaultFilters = { title: '', owner: '', procurement_scope: '', topic_category: '', requester_name: '', target_meeting_no: '', submitted_start: '', submitted_end: '' }
const cachedQuery = loadListQueryCache('topic-approvals', defaultFilters, 10)
const filters = reactive({ ...cachedQuery.filters })
const pagination = reactive({ page: cachedQuery.page, page_size: cachedQuery.page_size })
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pagination.page_size)))

function requesterText(topic: TopicApproval) {
  return topic.owner || topic.requester_name || '未填写'
}

function meetingText(topic: TopicApproval) {
  // 旧系统空目标会议显示为“-”；审批页优化为更明确的开放提交流程提示。
  if (!topic.requested_meeting_no) return '开放提交，暂未指定会议'
  return `${topic.requested_meeting_no}${topic.requested_meeting_title ? ` · ${topic.requested_meeting_title}` : ''}`
}

function summaryText(value: string | null | undefined, fallback: string) {
  return (value || '').trim() || fallback
}

function goMeeting(topic: TopicApproval) {
  if (!topic.requested_meeting_no) return
  void router.push(`/meetings/${topic.requested_meeting_no}?topic_id=${topic.id}`)
}

async function approve(topic: TopicApproval) {
  // 旧系统审批通过按钮无需额外弹窗；这里保留同样的快速审批交互。
  await approveTopic(topic.id, '通过', topic.requested_meeting_id || null)
  ElMessage.success('Topic 已通过')
  await load()
}

async function reject(topic: TopicApproval) {
  const comment = (rejectComments[topic.id] || '').trim()
  if (!comment) {
    ElMessage.warning('请填写驳回原因')
    return
  }
  await rejectTopic(topic.id, comment)
  ElMessage.success('Topic 已驳回')
  await load()
}

async function load() {
  loading.value = true
  try {
    saveListQueryCache('topic-approvals', filters, pagination.page, pagination.page_size)
    const result = await queryApprovalsPage(buildListPayload(filters, pagination.page, pagination.page_size))
    topics.value = result.items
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

onMounted(load)
</script>
