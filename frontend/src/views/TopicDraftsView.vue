<template>
  <!-- Topic 草稿箱，对应旧系统 topics/drafts.html。 -->
  <section class="page legacy-list-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><Document /></el-icon> 草稿箱</h1>
        <p class="muted">普通用户在这里准备自己的 Topic，并申请加入某场 BEO Meeting。</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-outline copilot-header-trigger" type="button" title="打开 Copilot" @click="openCopilot">
          <el-icon class="legacy-icon"><MagicStick /></el-icon> Copilot
        </button>
        <button class="btn btn-success" type="button" @click="$router.push('/topics/drafts/create')">
          <el-icon class="legacy-icon"><Plus /></el-icon> 新建 Topic
        </button>
      </div>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Search /></el-icon> 搜索与筛选</div>
      <ElForm class="meeting-filter-grid topic-draft-filter-grid list-filter-form" @submit.prevent="applyFilters">
        <ElFormItem label="Topic 标题">
          <ElInput v-model="filters.title" clearable placeholder="Topic 标题" />
        </ElFormItem>
        <ElFormItem label="汇报人">
          <ElInput v-model="filters.owner" clearable placeholder="汇报人" />
        </ElFormItem>
        <ElFormItem label="采购方向">
          <ElSelect v-model="filters.procurement_scope" clearable placeholder="全部采购方向">
            <ElOption v-for="option in procurementScopeOptions" :key="option" :label="option" :value="option" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="类别">
          <ElSelect v-model="filters.topic_category" clearable placeholder="全部类别">
            <ElOption v-for="option in topicCategoryOptions" :key="option" :label="option" :value="option" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="创建人">
          <ElSelect v-model="filters.creator_name" clearable filterable placeholder="全部创建人">
            <ElOption v-for="item in draftOptions.creator_options" :key="item" :label="item" :value="item" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="目标会议">
          <ElSelect v-model="filters.target_meeting_no" clearable filterable placeholder="全部目标会议">
            <ElOption v-for="item in draftOptions.target_meeting_options" :key="item" :label="item" :value="item" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="状态">
          <ElSelect v-model="filters.status" clearable placeholder="全部状态">
            <ElOption label="草稿" value="draft" />
            <ElOption label="已提交" value="submitted" />
            <ElOption label="已通过" value="approved" />
            <ElOption label="已驳回" value="rejected" />
            <ElOption label="已撤回" value="withdrawn" />
          </ElSelect>
        </ElFormItem>
        <DateRangeFilter v-model:start-value="filters.created_start" v-model:end-value="filters.created_end" label="创建时间" />
        <DateRangeFilter v-model:start-value="filters.updated_start" v-model:end-value="filters.updated_end" label="更新时间" />
        <FilterActionButtons :loading="loading" @reset="resetFilters" />
      </ElForm>
    </div>

    <div class="card">
      <div class="card-title">
        <span><el-icon class="legacy-icon"><Tickets /></el-icon> Topic 信息</span>
        <span class="user-list-count">共 {{ total }} 条</span>
      </div>
      <div class="table-scroll meeting-table-wrap" :class="{ 'is-loading': loading }">
        <table class="meeting-table topic-drafts-table">
          <thead>
            <tr>
              <th>Topic 标题</th>
              <th>采购方向</th>
              <th>类别</th>
              <th>创建人</th>
              <th>目标会议</th>
              <th>完善度</th>
              <th>状态</th>
              <th>创建时间</th>
              <th>更新时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="topic in topics" :key="topic.id">
              <td>
                <strong>{{ topic.title }}</strong>
                <span v-if="topic.created_by !== auth.user?.id" class="badge approved">授权查看</span>
                <div v-if="topic.review_comment" class="muted">审批意见：{{ topic.review_comment }}</div>
              </td>
              <td><span class="scope-chip">{{ topic.procurement_scope || 'IDP' }}</span></td>
              <td>{{ topic.category || '未分类' }}</td>
              <td>{{ topic.creator_name || '-' }}</td>
              <td>{{ targetMeetingText(topic) }}</td>
              <td>
                <div class="readiness-cell draft-readiness-cell">
                  <div class="readiness-line">
                    <span class="agenda-readiness" :class="readinessClass(topic.readiness?.score || 0)">完善度 {{ topic.readiness?.score || 0 }}</span>
                  </div>
                  <div class="readiness-bar"><span :style="{ width: `${topic.readiness?.score || 0}%` }"></span></div>
                </div>
              </td>
              <td>
                <span class="topic-workflow-status" :class="`status-${topic.workflow_status || 'draft'}`">
                  {{ workflowText(topic.workflow_status) }}
                </span>
              </td>
              <td>{{ formatDateTime(topic.created_at) }}</td>
              <td>{{ formatDateTime(topic.updated_at) }}</td>
              <td>
                <div class="row-actions">
                  <button class="icon-btn row-action-btn" type="button" :title="canEdit(topic) ? '编辑' : '查看'" :aria-label="canEdit(topic) ? '编辑' : '查看'" @click="$router.push(`/topics/drafts/${topic.id}/edit`)">
                    <el-icon><component :is="canEdit(topic) ? Edit : View" /></el-icon>
                  </button>
                  <button v-if="canSubmit(topic)" class="icon-btn row-action-btn" type="button" title="提交" aria-label="提交" @click="openSubmitDialog(topic)">
                    <el-icon><Upload /></el-icon>
                  </button>
                  <button v-if="canWithdraw(topic)" class="icon-btn row-action-btn" type="button" title="撤回" aria-label="撤回" @click="withdraw(topic.id)">
                    <el-icon><Back /></el-icon>
                  </button>
                  <button v-if="canDelete(topic)" class="icon-btn row-action-btn row-action-danger" type="button" title="删除" aria-label="删除" @click="removeTopic(topic)">
                    <el-icon><Delete /></el-icon>
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!topics.length && !loading"><td colspan="10" class="muted">暂无 Topic 草稿</td></tr>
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

    <div class="preview-modal" :class="{ open: dialog }" :aria-hidden="!dialog">
      <div class="preview-modal-backdrop" @click="dialog = false"></div>
      <div class="preview-modal-dialog compact-modal topic-edit-modal" role="dialog" aria-modal="true" aria-labelledby="topic-edit-title">
        <div class="preview-modal-header">
          <div>
            <div class="preview-modal-kicker">Topic 草稿</div>
            <h2 id="topic-edit-title">{{ editingTopic?.id ? (canEdit(editingTopic) ? '编辑 Topic' : '查看 Topic') : '新建 Topic' }}</h2>
          </div>
          <button class="btn btn-secondary btn-sm" type="button" @click="dialog = false"><el-icon class="legacy-icon"><Close /></el-icon> 关闭</button>
        </div>
        <form class="modal-form" @submit.prevent="save">
          <div class="grid grid-2">
            <div class="form-group span-2">
              <label>Topic 标题</label>
              <input v-model="form.title" :readonly="editingTopic ? !canEdit(editingTopic) : false" required />
            </div>
            <div class="form-group">
              <label>汇报人</label>
              <input v-model="form.owner" :readonly="editingTopic ? !canEdit(editingTopic) : false" />
            </div>
            <div class="form-group">
              <label>采购方向</label>
              <select v-model="form.procurement_scope" :disabled="editingTopic ? !canEdit(editingTopic) : false">
                <option v-for="option in procurementScopeOptions" :key="option" :value="option">{{ option }}</option>
              </select>
            </div>
            <div class="form-group">
              <label>类别</label>
              <select v-model="form.category" :disabled="editingTopic ? !canEdit(editingTopic) : false">
                <option v-for="option in topicCategoryOptions" :key="option" :value="option">{{ option }}</option>
              </select>
            </div>
            <div class="form-group">
              <label>汇报时长</label>
              <input v-model.number="form.duration_minutes" type="number" min="5" max="180" :readonly="editingTopic ? !canEdit(editingTopic) : false" />
            </div>
            <div class="form-group span-2">
              <label>目标会议</label>
              <select v-model="form.requested_meeting_id" :disabled="editingTopic ? !canEdit(editingTopic) : false">
                <option :value="null">开放提交</option>
                <option v-for="row in meetings" :key="row.id" :value="row.id">{{ row.meeting_no }} | {{ row.title }}</option>
              </select>
            </div>
            <div class="form-group">
              <label>背景</label>
              <textarea v-model="form.background" :readonly="editingTopic ? !canEdit(editingTopic) : false"></textarea>
            </div>
            <div class="form-group">
              <label>目的</label>
              <textarea v-model="form.purpose" :readonly="editingTopic ? !canEdit(editingTopic) : false"></textarea>
            </div>
          </div>
          <div class="modal-actions">
            <button class="btn btn-secondary" type="button" @click="dialog = false">取消</button>
            <button class="btn btn-success" type="submit" :disabled="editingTopic ? !canEdit(editingTopic) : false">
              <el-icon class="legacy-icon"><Check /></el-icon> 保存
            </button>
          </div>
        </form>
      </div>
    </div>

    <div class="preview-modal" :class="{ open: submitDialog }" :aria-hidden="!submitDialog">
      <div class="preview-modal-backdrop" @click="submitDialog = false"></div>
      <div class="preview-modal-dialog compact-modal" role="dialog" aria-modal="true" aria-labelledby="topic-submit-title">
        <div class="preview-modal-header">
          <div>
            <div class="preview-modal-kicker">Topic 审批</div>
            <h2 id="topic-submit-title">提交 Topic 审批</h2>
          </div>
          <button class="btn btn-secondary btn-sm" type="button" @click="submitDialog = false"><el-icon class="legacy-icon"><Close /></el-icon> 关闭</button>
        </div>
        <form class="modal-form" @submit.prevent="submit">
          <div class="form-group">
            <label>Topic</label>
            <input :value="selectedTopic?.title || ''" readonly />
          </div>
          <div class="form-group">
            <label>目标会议</label>
            <select v-model="submitMeetingId">
              <option :value="null">开放提交</option>
              <option v-for="row in meetings" :key="row.id" :value="row.id">{{ row.meeting_no }} | {{ row.title }}</option>
            </select>
          </div>
          <div class="modal-actions">
            <button class="btn btn-secondary" type="button" @click="submitDialog = false">取消</button>
            <button class="btn btn-success" type="submit"><el-icon class="legacy-icon"><Check /></el-icon> 确认提交</button>
          </div>
        </form>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Back, Check, Close, Delete, Document, Edit, MagicStick, Plus, Refresh, Search, Tickets, Upload, View } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listMeetingCandidates, type MeetingCandidate } from '../api/meetings'
import { createDraft, deleteTopic, getDraftOptions, queryDraftsPage, submitTopic, updateTopic, withdrawTopic } from '../api/topics'
import DateRangeFilter from '../components/DateRangeFilter.vue'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import { useAuthStore } from '../stores/auth'
import type { Topic } from '../api/meetings'
import { formatDateTime, workflowText } from '../utils/format'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'

const auth = useAuthStore()
const topics = ref<Topic[]>([])
const meetings = ref<MeetingCandidate[]>([])
const total = ref(0)
const loading = ref(false)
const dialog = ref(false)
const submitDialog = ref(false)
const editingTopic = ref<Topic | null>(null)
const selectedTopic = ref<Topic | null>(null)
const submitMeetingId = ref<number | null>(null)
const draftOptions = reactive({ creator_options: [] as string[], target_meeting_options: [] as string[] })
const defaultFilters = { title: '', owner: '', procurement_scope: '', topic_category: '', creator_name: '', target_meeting_no: '', status: '', created_start: '', created_end: '', updated_start: '', updated_end: '' }
const cachedQuery = loadListQueryCache('topic-drafts', defaultFilters, 10, auth.user?.id)
const filters = reactive({ ...cachedQuery.filters })
const pagination = reactive({ page: cachedQuery.page, page_size: cachedQuery.page_size })
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pagination.page_size)))
const procurementScopeOptions = ['IDP', 'TPE', 'TPM', 'BEP']
const topicCategoryOptions = ['提案', '决策', '同步', '风险']
const form = reactive({ title: '', category: '提案', procurement_scope: 'IDP', owner: '', background: '', purpose: '', duration_minutes: 15, requested_meeting_id: null as number | null, status: 'pending' })

function openCopilot() {
  window.dispatchEvent(new CustomEvent('beo:open-copilot'))
}

function readinessClass(score: number) {
  return score >= 70 ? 'ready' : score >= 40 ? 'preparing' : 'risk'
}

function canEdit(topic: Topic) {
  const canOwnTopic = auth.user?.role === 'admin' || topic.created_by === auth.user?.id
  return canOwnTopic && ['draft', 'rejected', 'withdrawn'].includes(topic.workflow_status)
}

function canSubmit(topic: Topic) {
  return topic.created_by === auth.user?.id && ['draft', 'rejected', 'withdrawn'].includes(topic.workflow_status)
}

function canWithdraw(topic: Topic) {
  return topic.created_by === auth.user?.id && topic.workflow_status === 'submitted'
}

function canDelete(topic: Topic) {
  return auth.user?.role === 'admin' || (topic.created_by === auth.user?.id && ['draft', 'rejected', 'withdrawn'].includes(topic.workflow_status))
}

function targetMeetingText(topic: Topic) {
  if (topic.target_meeting_no) return `${topic.target_meeting_no} ${topic.target_meeting_title || ''}`.trim()
  const row = meetings.value.find((item) => item.id === topic.requested_meeting_id || item.id === topic.meeting_id)
  if (row) return `${row.meeting_no} ${row.title}`
  return topic.requested_meeting_id || topic.meeting_id ? `#${topic.requested_meeting_id || topic.meeting_id}` : '-'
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

function resetForm() {
  Object.assign(form, { title: '', category: '提案', procurement_scope: 'IDP', owner: '', background: '', purpose: '', duration_minutes: 15, requested_meeting_id: null, status: 'pending' })
}

function openDialog(topic?: Topic) {
  editingTopic.value = topic || null
  resetForm()
  if (topic) {
    Object.assign(form, {
      title: topic.title,
      category: topic.category || '提案',
      procurement_scope: topic.procurement_scope || 'IDP',
      owner: topic.owner || '',
      background: topic.background || '',
      purpose: topic.purpose || '',
      duration_minutes: topic.duration_minutes || 15,
      requested_meeting_id: topic.requested_meeting_id || null,
      status: topic.status || 'pending'
    })
  }
  dialog.value = true
}

function openSubmitDialog(topic: Topic) {
  selectedTopic.value = topic
  submitMeetingId.value = topic.requested_meeting_id || null
  submitDialog.value = true
}

async function save() {
  if (editingTopic.value?.id) {
    await updateTopic(editingTopic.value.id, form)
    ElMessage.success('Topic 已更新')
  } else {
    await createDraft(form)
    ElMessage.success('Topic 已创建')
  }
  dialog.value = false
  await load()
}

async function submit() {
  if (!selectedTopic.value) return
  await submitTopic(selectedTopic.value.id, submitMeetingId.value)
  ElMessage.success('Topic 已提交')
  submitDialog.value = false
  await load()
}

async function withdraw(id: number) {
  await withdrawTopic(id)
  ElMessage.success('Topic 已撤回')
  await load()
}

async function removeTopic(topic: Topic) {
  await ElMessageBox.confirm(`确认删除 Topic「${topic.title}」？`, '删除确认', { type: 'warning' })
  await deleteTopic(topic.id)
  ElMessage.success('Topic 已删除')
  await load()
}

async function loadOptions() {
  const result = await getDraftOptions()
  draftOptions.creator_options = result.creator_options
  draftOptions.target_meeting_options = result.target_meeting_options
}

async function load() {
  loading.value = true
  try {
    saveListQueryCache('topic-drafts', filters, pagination.page, pagination.page_size, auth.user?.id)
    const [topicResult, meetingResult] = await Promise.all([queryDraftsPage(buildListPayload(filters, pagination.page, pagination.page_size)), listMeetingCandidates(200)])
    topics.value = topicResult.items
    total.value = topicResult.total
    pagination.page = topicResult.page
    pagination.page_size = topicResult.page_size
    meetings.value = meetingResult
    await loadOptions()
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
