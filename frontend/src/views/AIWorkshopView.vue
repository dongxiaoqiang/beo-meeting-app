<template>
  <!-- AI 工坊复用组件承载旧系统提示词管理和知识沉淀两个独立页面。 -->
  <section v-if="activeTab === 'prompts'" class="page ai-workshop-page">
    <div class="page-header">
      <div>
        <h1><el-icon><MagicStick /></el-icon> AI Review 提示词库</h1>
        <p class="muted">一套模板 = 适用场景 + 知识来源 + 补充评审口径 + 输出要求。知识沉淀在知识库维护，模板负责选择导入哪些知识。</p>
      </div>
      <div class="page-header-actions">
        <RouterLink class="btn btn-secondary" to="/ai-workshop/knowhow">
          <LegacySvgIcon name="table" /> 知识沉淀
        </RouterLink>
        <button class="btn btn-outline" type="button" @click="newPrompt">
          <LegacySvgIcon name="plus" /> 新建模板
        </button>
      </div>
    </div>

    <div class="aiw-library-layout" :class="{ 'is-loading': loading }">
      <aside class="card aiw-template-list">
        <div class="card-title"><LegacySvgIcon name="drafts" /> 模板库</div>
        <div v-if="prompts.length" class="aiw-template-items">
          <button
            v-for="prompt in prompts"
            :key="prompt.id"
            class="aiw-template-item"
            :class="{ active: editingPrompt?.id === prompt.id && !creatingPrompt }"
            type="button"
            @click="selectPrompt(prompt)"
          >
            <span class="aiw-template-name">{{ prompt.name }}</span>
            <span class="aiw-template-meta">
              {{ scopeText(prompt.scope, prompt.special_label) }}
              · 知识：{{ prompt.knowledge_sources.join(' / ') || '-' }}
              <template v-if="prompt.is_default"> · 默认</template>
              <template v-if="!prompt.is_active"> · 停用</template>
            </span>
          </button>
        </div>
        <p v-else class="muted" style="margin:0;">暂无模板。右侧保存后会出现在这里。</p>
      </aside>

      <form id="aiw-prompt-form" class="card aiw-template-editor" @submit.prevent="savePrompt">
        <div class="card-title"><LegacySvgIcon name="edit" /> {{ creatingPrompt ? '新建模板' : '编辑模板' }}</div>
        <div class="aiw-dashboard">
          <div class="aiw-dash-badges">
            <span id="aiw-scope-badge" class="aiw-scope-badge" :data-scope="promptForm.scope">
              <LegacySvgIcon name="layers" /><span id="aiw-scope-badge-text">{{ scopeText(promptForm.scope, promptForm.special_label) }}</span>
            </span>
            <span id="aiw-active-badge" class="aiw-state-badge" :class="promptForm.is_active ? 'is-custom' : 'is-default'">
              <LegacySvgIcon name="status-dot" /><span id="aiw-active-badge-text">{{ promptForm.is_active ? '启用中' : '已停用' }}</span>
            </span>
            <span id="aiw-default-badge" class="aiw-state-badge" :class="promptForm.is_default ? 'is-custom' : 'is-default'">
              <LegacySvgIcon name="shield" /><span id="aiw-default-badge-text">{{ promptForm.is_default ? '范围默认' : '非默认' }}</span>
            </span>
          </div>
          <div id="aiw-lint" class="aiw-lint">
            <span class="aiw-lint-chip" data-check="goal" :class="promptForm.review_goal.trim() ? 'is-ok' : 'is-missing'">评审目标</span>
            <span class="aiw-lint-chip" data-check="sources" :class="promptForm.knowledge_sources.length ? 'is-ok' : 'is-missing'">知识来源</span>
            <span class="aiw-lint-chip is-ok" data-check="outputs">输出要求</span>
          </div>
          <span id="aiw-charcount" class="aiw-count-pill">{{ promptCharCount }} 字</span>
        </div>

        <div class="form-grid two">
          <div class="form-group">
            <label>模板名称</label>
            <input v-model="promptForm.name" required placeholder="例：TPE 涨价材料评审" />
          </div>
          <div class="form-group">
            <label>适用范围</label>
            <select id="aiw-scope" v-model="promptForm.scope" @change="onPromptScopeChange">
              <option v-if="canManageGlobalAI" value="GLOBAL">通用模板</option>
              <option v-for="scope in editableScopes" :key="scope" :value="scope">{{ scope }} 专属模板</option>
              <option v-if="canManageGlobalAI" value="CUSTOM">专项模板</option>
            </select>
          </div>
        </div>
        <p class="muted" style="margin: -4px 0 0; font-size:12px;">适用范围决定这个模板什么时候被 AI Review 自动选中；知识来源决定它会带入哪些 know-how。</p>

        <div id="aiw-special-row" v-show="promptForm.scope === 'CUSTOM'" class="form-group">
          <label>专项名称</label>
          <input v-model="promptForm.special_label" placeholder="例：年度降本专项 / 供应风险专项" />
        </div>

        <section class="aiw-knowledge-row">
          <div class="aiw-knowledge-copy">
            <h3>知识来源</h3>
            <p>选择要导入的 know-how 方向</p>
          </div>
          <div class="aiw-source-strip">
            <label v-for="scope in editableScopes" :key="scope" class="aiw-source-chip">
              <input v-model="promptForm.knowledge_sources" type="checkbox" :value="scope" />
              <span>{{ scope }}</span>
            </label>
          </div>
        </section>

        <div class="form-group aiw-section-field">
          <label>评审目标</label>
          <textarea v-model="promptForm.review_goal" rows="8" class="aiw-goal-textarea" required placeholder="说明这个模板希望 AI 帮业务判断什么，例如：判断材料是否足够支持上会审批，是否需要补充供应商比较或价格依据。"></textarea>
        </div>
        <div class="form-group aiw-section-field">
          <label>补充评审口径</label>
          <textarea v-model="promptForm.focus_points" rows="3" class="aiw-focus-textarea" placeholder="只填写这个模板特有的判断口径，例如：涨价超过 10% 必须说明指数依据；独家供应商必须给替代方案。通用 know-how 会从上方知识来源自动导入。"></textarea>
        </div>

        <fieldset class="aiw-output-box aiw-output-compact">
          <legend>输出要求</legend>
          <label><input v-model="promptForm.output_options.include_score" type="checkbox" /> 需要评分</label>
          <label><input v-model="promptForm.output_options.include_issues" type="checkbox" /> 需要问题点</label>
          <label><input v-model="promptForm.output_options.include_suggestions" type="checkbox" /> 需要改进建议</label>
          <label><input v-model="promptForm.output_options.include_risk_points" type="checkbox" /> 需要风险点</label>
        </fieldset>

        <div class="aiw-toggle-row">
          <label><input v-model="promptForm.is_active" type="checkbox" /> 启用模板</label>
          <label><input v-model="promptForm.is_default" type="checkbox" /> 设为该范围默认</label>
        </div>

        <div class="aiw-actions">
          <button class="btn btn-success" type="submit"><LegacySvgIcon name="save" /> 保存模板</button>
          <button v-if="editingPrompt && !creatingPrompt" class="btn btn-secondary" type="button" @click="removePrompt(editingPrompt)">
            <LegacySvgIcon name="trash" /> 删除模板
          </button>
        </div>
      </form>
    </div>

    <section class="card aiw-preview-card">
      <div class="card-title card-title-action">
        <span><LegacySvgIcon name="eye" /> 实时预览</span>
        <button id="aiw-preview-toggle" class="btn btn-outline btn-sm" type="button" @click="previewOpen = !previewOpen">{{ previewOpen ? '收起' : '展开' }}</button>
      </div>
      <p class="muted" style="font-size:12px;margin:0 0 4px;">预览 AI 实际收到的系统消息。输出格式要求由系统自动拼接，业务用户无需编辑技术格式。</p>
      <div id="aiw-preview-body" class="aiw-preview-body" :class="{ 'is-open': previewOpen }">
        <div class="aiw-terminal">
          <div class="aiw-terminal-bar"><span class="aiw-dot red"></span><span class="aiw-dot amber"></span><span class="aiw-dot green"></span><span class="aiw-terminal-title">system_prompt.preview</span></div>
          <pre id="aiw-preview-out" class="aiw-preview-out">{{ renderedPreview }}</pre>
        </div>
      </div>
    </section>

    <section class="card">
      <div class="card-title"><LegacySvgIcon name="redo" /> 修改记录</div>
      <ol v-if="history.length" class="aiw-timeline">
        <li v-for="item in history" :key="item.id" class="aiw-tl-item">
          <span class="aiw-tl-node"></span>
          <div class="aiw-tl-body">
            <div class="aiw-tl-head">
              <span class="aiw-tl-who"><LegacySvgIcon name="user" />{{ item.display_name_snapshot || item.username_snapshot || '系统' }}</span>
              <span class="aiw-tl-when"><LegacySvgIcon name="clock" />{{ formatDateTime(item.created_at) }}</span>
            </div>
            <span class="aiw-tl-target">{{ item.target_label || '-' }}</span>
          </div>
        </li>
      </ol>
      <p v-else class="muted" style="margin:0;">暂无修改记录。保存模板后，每次改动都会在这里留痕。</p>
    </section>
  </section>

  <section v-else class="page ai-workshop-page">
    <div class="page-header">
      <div>
        <h1><el-icon><Collection /></el-icon> AI 知识沉淀</h1>
        <p class="muted">按采购方向沉淀 know-how，AI Review 时会自动注入对应方向的全部条目。组员只能编辑本组方向，管理员可编辑全部。</p>
      </div>
      <div class="page-header-actions">
        <RouterLink class="btn btn-secondary" to="/ai-workshop/prompt"><LegacySvgIcon name="drafts" /> 提示词管理</RouterLink>
      </div>
    </div>

    <section class="card">
      <div class="card-title"><LegacySvgIcon name="layers" /> 采购方向</div>
      <div class="aiw-scope-tabs">
        <button v-for="scope in editableScopes" :key="scope" class="aiw-scope-tab" :class="{ 'is-active': selectedKnowScope === scope }" :data-scope="scope" type="button" @click="selectedKnowScope = scope">
          <span class="aiw-scope-tab-label">{{ scope }}</span>
          <span class="aiw-scope-tab-count">{{ knowhowCount(scope) }} 条 know-how</span>
        </button>
      </div>
      <div class="aiw-scope-note">
        <LegacySvgIcon name="key" /> 当前方向 <strong>{{ selectedKnowScope }}</strong> · 你有编辑权限，可新增、修改、删除条目
      </div>
    </section>

    <section class="card">
      <div class="card-title card-title-action">
        <span><LegacySvgIcon name="table" /> {{ selectedKnowScope }} 方向 know-how 列表</span>
        <span class="aiw-count-pill">共 {{ filteredKnowhow.length }} 条</span>
      </div>
      <form class="aiw-create" @submit.prevent="saveKnowHow">
        <div class="form-group" style="margin-bottom:0;">
          <label>新增一条 {{ selectedKnowScope }} know-how</label>
          <textarea v-model="knowHowForm.content" rows="2" required :placeholder="`例：老板关注 ${selectedKnowScope} 的价格波动和供应商集中度，超过两家则需说明替代方案`"></textarea>
        </div>
        <div class="aiw-create-actions">
          <span class="muted" style="font-size:12px;">保存后立即生效，下次该方向 Topic 的 AI Review 会自动使用</span>
          <button class="btn btn-success btn-sm" type="submit"><LegacySvgIcon name="plus" /> 添加</button>
        </div>
      </form>

      <div v-if="filteredKnowhow.length" class="aiw-entries">
        <div v-for="entry in filteredKnowhow" :key="entry.id" class="aiw-entry" :data-scope="entry.scope">
          <form @submit.prevent="saveKnowHowEntry(entry)">
            <textarea v-model="knowHowDrafts[entry.id]" rows="2" required></textarea>
            <div class="aiw-entry-foot">
              <span class="aiw-entry-meta">{{ knowHowEditorText(entry) }} · {{ formatDateTime(entry.updated_at) }}</span>
              <div class="aiw-entry-actions">
                <button class="btn btn-secondary btn-sm" type="submit"><LegacySvgIcon name="save" /> 保存</button>
              </div>
            </div>
          </form>
          <div class="aiw-entry-actions" style="justify-content:flex-end;margin-top:6px;">
            <button class="btn btn-outline btn-sm" type="button" @click="removeKnowHow(entry)"><LegacySvgIcon name="trash" /> 删除</button>
          </div>
        </div>
      </div>
      <div v-else class="aiw-empty">
        <LegacySvgIcon name="drafts" />
        <p>{{ selectedKnowScope }} 方向暂无 know-how 沉淀。</p>
        <p class="muted">在上方表单写下第一条经验，AI Review 即会引用。</p>
      </div>
    </section>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import LegacySvgIcon from '../components/LegacySvgIcon.vue'
import {
  createKnowHow,
  createPrompt,
  deleteKnowHow,
  deletePrompt,
  getAIWorkshop,
  updateKnowHow,
  updatePrompt,
  type AIKnowHow,
  type AIPrompt,
  type AIPromptPayload
} from '../api/ai'
import type { AuditLog } from '../api/admin'
import { useAuthStore } from '../stores/auth'
import { formatDateTime } from '../utils/format'
import {Collection, MagicStick} from "@element-plus/icons-vue";

const props = withDefaults(defineProps<{
  initialTab?: 'prompts' | 'knowhow'
}>(), {
  initialTab: 'prompts'
})

const auth = useAuthStore()
const route = useRoute()
const activeTab = ref<'prompts' | 'knowhow'>('prompts')
const loading = ref(false)
const prompts = ref<AIPrompt[]>([])
const knowhow = ref<AIKnowHow[]>([])
const history = ref<AuditLog[]>([])
const scopes = ref<string[]>([])
const editingPrompt = ref<AIPrompt | null>(null)
const creatingPrompt = ref(false)
const selectedKnowScope = ref('IDP')
const previewOpen = ref(false)

const promptForm = reactive<AIPromptPayload>({
  name: '',
  scope: 'GLOBAL',
  special_label: '',
  review_goal: '',
  focus_points: '',
  knowledge_sources: [],
  output_options: { include_score: true, include_issues: true, include_suggestions: true, include_risk_points: false },
  is_active: true,
  is_default: false
})
const knowHowForm = reactive({ scope: 'IDP', content: '' })
const knowHowDrafts = reactive<Record<number, string>>({})

const editableScopes = computed(() => scopes.value.length ? scopes.value : ['TPE', 'TPM', 'BEP', 'IDP'])
const canManageGlobalAI = computed(() => auth.canManageMeetings)
const promptCharCount = computed(() => `${promptForm.review_goal}${promptForm.focus_points}`.length)
const filteredKnowhow = computed(() => knowhow.value.filter((entry) => entry.scope === selectedKnowScope.value))
const renderedPreview = computed(() => {
  const sources = promptForm.knowledge_sources.length ? promptForm.knowledge_sources : editableScopes.value
  return [
    '你是 BEO Meeting 材料 Review 助手。',
    `当前 Topic「Q2 ${sources[0] || 'TPE'} 设备采购审批」属于 ${sources[0] || 'TPE'} 采购方向。`,
    `【评审目标】\n${promptForm.review_goal || '（请填写评审目标）'}`,
    `【补充评审口径】\n${promptForm.focus_points || '按模板知识来源和 Topic 材料完整度进行评审。'}`,
    `【模板导入的 know-how】\n${sources.map((scope) => `- [${scope}] 示例 know-how：按 ${scope} 方向沉淀的业务关注点评审。`).join('\n')}`,
    '【输出格式要求】\n系统会按结构化结果返回：result / summary / score / issues / suggestions'
  ].join('\n\n')
})

function scopeText(scope: string, label?: string | null) {
  if (scope === 'GLOBAL') return '通用模板'
  if (scope === 'CUSTOM') return label ? `专项模板 / ${label}` : '专项模板'
  return `${scope} 专属模板`
}

function resetPromptForm() {
  Object.assign(promptForm, {
    name: '',
    scope: canManageGlobalAI.value ? 'GLOBAL' : editableScopes.value[0] || 'IDP',
    special_label: '',
    review_goal: '',
    focus_points: '',
    knowledge_sources: [...editableScopes.value],
    output_options: { include_score: true, include_issues: true, include_suggestions: true, include_risk_points: false },
    is_active: true,
    is_default: false
  })
}

function fillPromptForm(prompt: AIPrompt) {
  Object.assign(promptForm, {
    name: prompt.name,
    scope: prompt.scope,
    special_label: prompt.special_label || '',
    review_goal: prompt.review_goal,
    focus_points: prompt.focus_points || '',
    knowledge_sources: [...prompt.knowledge_sources],
    output_options: {
      include_score: Boolean(prompt.output_options.include_score),
      include_issues: Boolean(prompt.output_options.include_issues),
      include_suggestions: Boolean(prompt.output_options.include_suggestions),
      include_risk_points: Boolean(prompt.output_options.include_risk_points)
    },
    is_active: prompt.is_active,
    is_default: prompt.is_default
  })
}

function selectPrompt(prompt: AIPrompt) {
  editingPrompt.value = prompt
  creatingPrompt.value = false
  fillPromptForm(prompt)
}

function newPrompt() {
  editingPrompt.value = null
  creatingPrompt.value = true
  resetPromptForm()
}

function onPromptScopeChange() {
  if (promptForm.scope !== 'CUSTOM') promptForm.special_label = ''
  if (editableScopes.value.includes(promptForm.scope)) promptForm.knowledge_sources = [promptForm.scope]
}

function knowhowCount(scope: string) {
  return knowhow.value.filter((entry) => entry.scope === scope).length
}

function resetKnowHowForm() {
  knowHowForm.content = ''
  knowHowForm.scope = selectedKnowScope.value
}

function syncKnowHowDrafts() {
  // 旧系统每条 know-how 都是独立编辑表单；这里为每条记录维护本地草稿。
  const currentIds = new Set(knowhow.value.map((entry) => entry.id))
  for (const key of Object.keys(knowHowDrafts)) {
    if (!currentIds.has(Number(key))) delete knowHowDrafts[Number(key)]
  }
  for (const entry of knowhow.value) {
    knowHowDrafts[entry.id] = entry.content
  }
}

function knowHowEditorText(entry: AIKnowHow) {
  return entry.updater?.display_name || entry.updater?.username || entry.creator?.display_name || entry.creator?.username || '系统'
}

async function savePrompt() {
  if (editingPrompt.value?.id && !creatingPrompt.value) {
    await updatePrompt(editingPrompt.value.id, promptForm)
    ElMessage.success('Prompt 已更新')
  } else {
    await createPrompt(promptForm)
    ElMessage.success('Prompt 已创建')
  }
  await load()
}

async function removePrompt(prompt: AIPrompt) {
  await ElMessageBox.confirm(`确认删除 Prompt「${prompt.name}」？`, '删除确认', { type: 'warning' })
  await deletePrompt(prompt.id)
  ElMessage.success('Prompt 已删除')
  await load()
}

async function saveKnowHow() {
  knowHowForm.scope = selectedKnowScope.value
  await createKnowHow(knowHowForm)
  ElMessage.success('Know-how 已创建')
  resetKnowHowForm()
  await load()
}

async function saveKnowHowEntry(entry: AIKnowHow) {
  await updateKnowHow(entry.id, { scope: entry.scope, content: knowHowDrafts[entry.id] || '' })
  ElMessage.success('Know-how 已更新')
  await load()
}

async function removeKnowHow(entry: AIKnowHow) {
  await ElMessageBox.confirm(`确认删除 ${entry.scope} 的 Know-how？`, '删除确认', { type: 'warning' })
  await deleteKnowHow(entry.id)
  ElMessage.success('Know-how 已删除')
  await load()
}

async function load() {
  loading.value = true
  try {
    const result = await getAIWorkshop()
    prompts.value = result.prompts
    knowhow.value = result.knowhow
    syncKnowHowDrafts()
    history.value = result.history || []
    scopes.value = result.scopes
    if (!selectedKnowScope.value || !editableScopes.value.includes(selectedKnowScope.value)) selectedKnowScope.value = editableScopes.value[0] || 'IDP'
    if (!creatingPrompt.value) {
      const selected = editingPrompt.value ? prompts.value.find((item) => item.id === editingPrompt.value?.id) : prompts.value[0]
      if (selected) selectPrompt(selected)
      else newPrompt()
    }
  } finally {
    loading.value = false
  }
}

onMounted(load)

watch(
  () => [route.path, route.query.tab, props.initialTab] as const,
  ([path, value, initialTab]) => {
    // 旧系统的提示词管理和知识沉淀是两个独立 URL；新系统复用组件，但保留原路径可直达。
    activeTab.value = value === 'knowhow' || path.endsWith('/knowhow') || initialTab === 'knowhow' ? 'knowhow' : 'prompts'
  },
  { immediate: true }
)

watch(selectedKnowScope, () => {
  // 切换采购方向时，新增表单跟随当前方向，避免旧内容提交到新方向。
  resetKnowHowForm()
})
</script>
