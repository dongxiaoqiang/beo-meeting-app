<template>
  <!-- 系统配置页，对应旧系统配置总表和两个独立配置子页。 -->
  <section class="page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><Setting /></el-icon> 配置表</h1>
        <p class="muted">集中配置会议准备度和 Topic 完善度评分规则，保存后立即影响列表、详情页和议程看板。</p>
      </div>
      <RouterLink class="btn btn-secondary" to="/admin"><el-icon class="legacy-icon"><Back /></el-icon> 返回管理首页</RouterLink>
    </div>

    <section v-if="showReadiness" class="config-block" :class="{ 'is-loading': loading }">
      <div class="config-block-head">
        <h2>会议准备度配置</h2>
        <p class="muted">用于会议列表的整体准备度判断。</p>
      </div>
      <form class="config-layout" @submit.prevent="saveMeetingConfig">
        <section class="card config-card">
          <div class="card-title"><el-icon class="legacy-icon"><Tickets /></el-icon> 评分构成</div>
          <p class="muted config-help">两项权重合计必须等于 100。会议准备度按会议基础信息和平均 Topic 完善度汇总计算；平均 Topic 完善度是所有已审批 Topic 完善度的普通平均值。</p>
          <div class="config-grid readiness-weight-grid">
            <label class="config-field">
              <span>会议基础信息</span>
              <input v-model.number="meetingForm.weights.meeting_info" type="number" min="0" max="100" required />
            </label>
            <label class="config-field">
              <span>平均 Topic 完善度</span>
              <input v-model.number="meetingForm.weights.topic_completeness" type="number" min="0" max="100" required />
            </label>
          </div>
          <div class="config-total">
            <span>当前合计</span>
            <strong :class="{ danger: meetingWeightTotal !== 100 }">{{ meetingWeightTotal }}</strong>
          </div>
        </section>

        <section class="card config-card">
          <div class="card-title"><el-icon class="legacy-icon"><TrendCharts /></el-icon> 分档阈值</div>
          <p class="muted config-help">阈值必须满足：已就绪 > 基本就绪 > 准备中。</p>
          <div class="config-grid">
            <label class="config-field"><span>已就绪</span><input v-model.number="meetingForm.thresholds.ready" type="number" min="0" max="100" required /></label>
            <label class="config-field"><span>基本就绪</span><input v-model.number="meetingForm.thresholds.mostly_ready" type="number" min="0" max="100" required /></label>
            <label class="config-field"><span>准备中</span><input v-model.number="meetingForm.thresholds.preparing" type="number" min="0" max="100" required /></label>
          </div>
          <div class="config-preview">
            <span class="badge readiness-ready">≥ {{ meetingForm.thresholds.ready }} 已就绪</span>
            <span class="badge readiness-mostly_ready">≥ {{ meetingForm.thresholds.mostly_ready }} 基本就绪</span>
            <span class="badge readiness-preparing">≥ {{ meetingForm.thresholds.preparing }} 准备中</span>
            <span class="badge readiness-risk">低于 {{ meetingForm.thresholds.preparing }} 风险</span>
          </div>
        </section>

        <div class="config-actions">
          <button class="btn btn-success" type="submit"><el-icon class="legacy-icon"><Check /></el-icon> 保存会议准备度配置</button>
        </div>
      </form>
    </section>

    <div v-if="showReadiness && showTopic" class="config-page-divider" role="separator" aria-label="配置分隔线"></div>

    <section v-if="showTopic" class="config-block">
      <div class="config-block-head">
        <h2>Topic 完善度评分规则</h2>
        <p class="muted">按采购方向分别配置 Topic 完善度。先选择一个采购方向，只编辑当前方向的规则。</p>
      </div>

      <section class="card config-card topic-completeness-selector">
        <div class="card-title"><el-icon class="legacy-icon"><Search /></el-icon> 采购方向</div>
        <label class="config-field inline-config-field">
          <span>选择采购方向</span>
          <select v-model="selectedScope" @change="copySelectedRule">
            <option v-for="scope in scopes" :key="scope" :value="scope">{{ scope }}</option>
          </select>
        </label>
      </section>

      <form class="config-layout" @submit.prevent="saveTopicConfig">
        <section class="card config-card">
          <div class="card-title card-title-action">
            <span><el-icon class="legacy-icon"><Tickets /></el-icon> {{ selectedScope }} 完善度评分规则</span>
            <span class="scope-chip">{{ selectedScope }}</span>
          </div>
          <p class="muted config-help">四项权重合计必须等于 100；保存后影响该采购方向 Topic 在草稿箱、详情页和议程看板中的完善度。</p>
          <div class="config-section-title">评分构成</div>
          <div class="config-grid">
            <label class="config-field"><span>基础信息</span><input v-model.number="topicForm.weights.basic_info" type="number" min="0" max="100" required /></label>
            <label class="config-field"><span>背景/目的</span><input v-model.number="topicForm.weights.background_purpose" type="number" min="0" max="100" required /></label>
            <label class="config-field"><span>附件</span><input v-model.number="topicForm.weights.attachment" type="number" min="0" max="100" required /></label>
            <label class="config-field"><span>材料 Review</span><input v-model.number="topicForm.weights.review" type="number" min="0" max="100" required /></label>
          </div>
          <div class="config-total">
            <span>当前合计</span>
            <strong :class="{ danger: topicWeightTotal !== 100 }">{{ topicWeightTotal }}</strong>
          </div>
        </section>

        <section class="card config-card">
          <div class="card-title"><el-icon class="legacy-icon"><TrendCharts /></el-icon> {{ selectedScope }} 分档阈值</div>
          <p class="muted config-help">阈值必须满足：已就绪 > 基本就绪 > 准备中。</p>
          <div class="config-grid">
            <label class="config-field"><span>已就绪</span><input v-model.number="topicForm.thresholds.ready" type="number" min="0" max="100" required /></label>
            <label class="config-field"><span>基本就绪</span><input v-model.number="topicForm.thresholds.mostly_ready" type="number" min="0" max="100" required /></label>
            <label class="config-field"><span>准备中</span><input v-model.number="topicForm.thresholds.preparing" type="number" min="0" max="100" required /></label>
          </div>
          <div class="config-preview">
            <span class="badge readiness-ready">≥ {{ topicForm.thresholds.ready }} 已就绪</span>
            <span class="badge readiness-mostly_ready">≥ {{ topicForm.thresholds.mostly_ready }} 基本就绪</span>
            <span class="badge readiness-preparing">≥ {{ topicForm.thresholds.preparing }} 准备中</span>
            <span class="badge readiness-risk">低于 {{ topicForm.thresholds.preparing }} 风险</span>
          </div>
        </section>

        <div class="config-actions">
          <button class="btn btn-success" type="submit"><el-icon class="legacy-icon"><Check /></el-icon> 保存 {{ selectedScope }} 配置</button>
        </div>
      </form>
    </section>
  </section>
</template>

<script setup lang="ts">
import { Back, Check, Search, Setting, Tickets, TrendCharts } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  getSystemConfig,
  updateMeetingReadinessConfig,
  updateTopicCompletenessConfig,
  type MeetingReadinessConfig,
  type TopicCompletenessConfig,
  type TopicCompletenessRule
} from '../api/admin'

const props = withDefaults(defineProps<{
  section?: 'all' | 'readiness' | 'topic'
}>(), {
  section: 'all'
})

const loading = ref(false)
const scopes = ref<string[]>([])
const selectedScope = ref('IDP')
const topicConfig = ref<TopicCompletenessConfig>({ rules: {} })
const meetingForm = reactive<MeetingReadinessConfig>({
  weights: { meeting_info: 20, topic_completeness: 80 },
  thresholds: { ready: 90, mostly_ready: 70, preparing: 40 }
})
const topicForm = reactive<TopicCompletenessRule>({
  weights: { basic_info: 30, background_purpose: 30, attachment: 20, review: 20 },
  thresholds: { ready: 90, mostly_ready: 70, preparing: 40 }
})

const meetingWeightTotal = computed(() => meetingForm.weights.meeting_info + meetingForm.weights.topic_completeness)
const topicWeightTotal = computed(() => (
  topicForm.weights.basic_info
  + topicForm.weights.background_purpose
  + topicForm.weights.attachment
  + topicForm.weights.review
))
const showReadiness = computed(() => props.section === 'all' || props.section === 'readiness')
const showTopic = computed(() => props.section === 'all' || props.section === 'topic')

function copyMeetingConfig(config: MeetingReadinessConfig) {
  Object.assign(meetingForm.weights, config.weights)
  Object.assign(meetingForm.thresholds, config.thresholds)
}

function copySelectedRule() {
  const rule = topicConfig.value.rules[selectedScope.value]
  if (!rule) return
  Object.assign(topicForm.weights, rule.weights)
  Object.assign(topicForm.thresholds, rule.thresholds)
}

function validThresholds(thresholds: { ready: number; mostly_ready: number; preparing: number }) {
  return thresholds.ready > thresholds.mostly_ready && thresholds.mostly_ready > thresholds.preparing
}

function validateMeetingConfig() {
  if (meetingWeightTotal.value !== 100) {
    ElMessage.warning('会议准备度权重合计必须等于 100')
    return false
  }
  if (!validThresholds(meetingForm.thresholds)) {
    ElMessage.warning('会议准备度阈值必须满足：已就绪 > 基本就绪 > 准备中')
    return false
  }
  return true
}

function validateTopicConfig() {
  if (topicWeightTotal.value !== 100) {
    ElMessage.warning('Topic 完善度权重合计必须等于 100')
    return false
  }
  if (!validThresholds(topicForm.thresholds)) {
    ElMessage.warning('Topic 完善度阈值必须满足：已就绪 > 基本就绪 > 准备中')
    return false
  }
  return true
}

async function saveMeetingConfig() {
  if (!validateMeetingConfig()) return
  await updateMeetingReadinessConfig(meetingForm)
  ElMessage.success('会议准备度配置已保存')
  await load()
}

async function saveTopicConfig() {
  if (!validateTopicConfig()) return
  topicConfig.value = await updateTopicCompletenessConfig(selectedScope.value, topicForm)
  ElMessage.success(`${selectedScope.value} 完善度配置已保存`)
  copySelectedRule()
}

async function load() {
  loading.value = true
  try {
    const result = await getSystemConfig()
    scopes.value = result.procurement_scopes
    selectedScope.value = scopes.value[0] || 'IDP'
    topicConfig.value = result.topic_completeness
    copyMeetingConfig(result.meeting_readiness)
    copySelectedRule()
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
