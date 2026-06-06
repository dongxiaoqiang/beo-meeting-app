<template>
  <!-- 复刻旧系统 base.html 中的全局 Copilot 浮层，保留原 DOM id 便于旧脚本和测试定位。 -->
  <section
    id="ai-copilot"
    class="ai-copilot"
    :class="{ open }"
    :data-copilot-current-meeting="currentMeetingNo"
    :data-copilot-current-topic="currentTopicId || ''"
    :data-copilot-page-context="pageContextValue"
    :data-copilot-page-key="route.path"
    :data-copilot-page-label="pageContextLabel || '本页会议'"
    :data-copilot-page-meetings="pageMeetingNosJson"
  >
    <button v-if="!open" id="ai-copilot-launcher" class="ai-copilot-launcher" type="button" data-copilot-open @click="openPanel">
      <span class="ai-copilot-launcher-mark"><el-icon><MagicStick /></el-icon></span>
      <span class="ai-copilot-launcher-text">
        <strong>BEO Copilot</strong>
        <small>问会议、看风险、找重点</small>
      </span>
    </button>

    <div id="ai-copilot-panel" class="ai-copilot-panel ai-copilot-shell" :aria-hidden="!open">
      <div class="ai-copilot-header">
        <div class="ai-copilot-title">
          <span class="ai-copilot-mark"><el-icon><MagicStick /></el-icon></span>
          <div>
            <strong>BEO Copilot</strong>
            <span id="ai-copilot-status" class="ai-copilot-status" :class="statusState">
              <el-icon><Connection /></el-icon> {{ statusText }}
            </span>
          </div>
        </div>
        <button id="ai-copilot-close" class="icon-btn ai-copilot-close" type="button" aria-label="关闭 Copilot" @click="closePanel">
          <el-icon><Close /></el-icon>
        </button>
      </div>

      <div class="ai-copilot-toolbar ai-copilot-controls">
        <button id="ai-copilot-clear" class="icon-btn ai-copilot-clear" type="button" title="清空对话" aria-label="清空对话" @click="clearMessages">
          <el-icon><Delete /></el-icon>
        </button>
        <div class="ai-copilot-settings-wrap">
          <button id="ai-copilot-settings-toggle" class="icon-btn ai-copilot-settings" :class="{ open: settingsOpen }" type="button" title="高级设置" aria-label="高级设置" :aria-expanded="settingsOpen" @click="settingsOpen = !settingsOpen">
            <el-icon><Setting /></el-icon>
          </button>
          <div id="ai-copilot-settings-popover" v-show="settingsOpen" class="ai-copilot-settings-popover">
            <label for="ai-copilot-model">模型</label>
            <select id="ai-copilot-model" v-model="selectedModel">
              <option v-for="model in models" :key="model.id" :value="model.id">{{ model.name }}</option>
            </select>
          </div>
        </div>
      </div>

      <div class="ai-copilot-context-wrap">
        <div class="ai-copilot-section-title">当前环境</div>
        <div id="ai-copilot-context" class="ai-copilot-context">
          <span v-if="currentMeetingNo" class="ai-context-chip locked"><el-icon><Link /></el-icon><span>当前 {{ currentMeetingNo }}</span></span>
          <span v-else-if="pageContextLabel" class="ai-context-chip locked"><el-icon><Link /></el-icon><span>{{ pageContextLabel }}</span></span>
          <span v-for="meeting in referencedMeetings" :key="meeting.meeting_no" class="ai-context-chip removable">
            <el-icon><Link /></el-icon><span>{{ meeting.meeting_no }}</span>
            <button type="button" aria-label="移除引用" @click="removeReference(meeting.meeting_no)"><el-icon><Close /></el-icon></button>
          </span>
          <span v-if="!currentMeetingNo && !pageContextLabel && !referencedMeetings.length" class="ai-context-empty">输入 @ 引用会议</span>
        </div>
      </div>

      <div id="ai-copilot-messages" ref="messagesEl" class="ai-copilot-messages">
        <div v-if="!messages.length" id="ai-copilot-empty" class="ai-copilot-empty">
          <el-icon class="icon-empty"><ChatDotRound /></el-icon>
          <strong>问会议、看风险、找重点</strong>
          <span>当前环境会自动带入本页会议，也可输入 @ 补充引用。</span>
          <div class="ai-copilot-quick-prompts" aria-label="快捷问题">
            <button type="button" @click="useQuickPrompt('总结当前会议的重点和风险')">总结重点</button>
            <button type="button" @click="useQuickPrompt('帮我整理需要采购跟进的 action items')">提炼行动项</button>
            <button type="button" @click="useQuickPrompt('对比我引用的会议，找出重复或冲突的 Topic')">对比会议</button>
          </div>
        </div>
        <div v-for="(message, index) in messages" :key="index" class="ai-message" :class="message.role">
          {{ message.content }}
        </div>
      </div>

      <div class="ai-copilot-composer">
        <div id="ai-copilot-mention-menu" class="ai-copilot-mention-menu" :class="{ open: mentionOpen }">
          <button v-for="meeting in mentionResults" :key="meeting.meeting_no" class="ai-mention-item" type="button" @click="selectMention(meeting)">
            <strong>{{ meeting.meeting_no }}</strong>
            <span>{{ meeting.title }}</span>
            <small>{{ meeting.meeting_date }} - {{ meeting.topic_count }} topics</small>
          </button>
          <div v-if="!mentionResults.length" class="ai-mention-loading">没有匹配会议</div>
        </div>
        <textarea id="ai-copilot-input" v-model="inputText" rows="3" placeholder="问点什么，或输入 @ 引用会议" @input="onInput" @keydown.enter.exact.prevent="send"></textarea>
        <button id="ai-copilot-send" class="icon-btn ai-copilot-send" type="button" aria-label="发送" :disabled="sending || !inputText.trim()" @click="send">
          <el-icon><Promotion /></el-icon>
        </button>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ChatDotRound, Close, Connection, Delete, Link, MagicStick, Promotion, Setting } from '@element-plus/icons-vue'
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { getCopilotModels, getCopilotStatus, searchCopilotMeetings, sendCopilotChat, type CopilotMeetingRef, type CopilotModel } from '../api/copilot'

type MessageRole = 'user' | 'assistant'

const route = useRoute()
const open = ref(false)
const settingsOpen = ref(false)
const statusText = ref('待连接')
const statusState = ref('')
const selectedModel = ref('local-summary')
const inputText = ref('')
const sending = ref(false)
const mentionOpen = ref(false)
const mentionResults = ref<CopilotMeetingRef[]>([])
const referencedMeetings = ref<CopilotMeetingRef[]>([])
const pageMeetingNos = ref<string[]>([])
const models = ref<CopilotModel[]>([{ id: 'local-summary', name: '本地业务摘要' }])
const messages = reactive<Array<{ role: MessageRole; content: string }>>([])
const messagesEl = ref<HTMLElement | null>(null)
let pageMeetingObserver: MutationObserver | null = null

const currentMeetingNo = computed(() => {
  const match = route.path.match(/^\/meetings\/([^/]+)/)
  return match && !['create'].includes(match[1]) ? match[1] : ''
})
const currentTopicId = computed(() => {
  const value = route.query.topic_id
  const parsed = Array.isArray(value) ? value[0] : value
  return parsed ? Number(parsed) : null
})
const pageContextLabel = computed(() => {
  if (route.path === '/meetings') return '会议列表'
  if (route.path.startsWith('/topics/drafts')) return '草稿箱'
  if (route.path.startsWith('/agenda')) return '议程编排'
  return ''
})
const pageContextValue = computed(() => {
  if (route.path === '/meetings') return 'meeting_list'
  if (route.path.startsWith('/topics/drafts')) return 'topic_drafts'
  if (route.path.startsWith('/agenda')) return 'agenda'
  return route.path
})
const pageMeetingNosJson = computed(() => JSON.stringify(pageMeetingNos.value))

function openPanel() {
  open.value = true
  void initialize()
}

function closePanel() {
  open.value = false
  mentionOpen.value = false
}

function clearMessages() {
  messages.splice(0, messages.length)
}

function useQuickPrompt(text: string) {
  inputText.value = text
  void send()
}

function removeReference(meetingNo: string) {
  referencedMeetings.value = referencedMeetings.value.filter((meeting) => meeting.meeting_no !== meetingNo)
}

async function initialize() {
  const [status, modelState] = await Promise.all([getCopilotStatus(), getCopilotModels()])
  statusText.value = status.message
  statusState.value = status.api_key_configured ? 'online' : 'loading'
  models.value = modelState.models
  selectedModel.value = modelState.default_model || modelState.models[0]?.id || 'local-summary'
}

async function onInput() {
  const mention = currentMentionQuery()
  if (!mention) {
    mentionOpen.value = false
    return
  }
  const result = await searchCopilotMeetings(mention.query)
  mentionResults.value = result.results
  mentionOpen.value = true
}

function currentMentionQuery() {
  const cursor = inputText.value.length
  const at = inputText.value.lastIndexOf('@', cursor)
  if (at < 0) return null
  const query = inputText.value.slice(at + 1, cursor)
  if (/\s/.test(query)) return null
  return { at, query }
}

function selectMention(meeting: CopilotMeetingRef) {
  if (!referencedMeetings.value.some((item) => item.meeting_no === meeting.meeting_no)) {
    referencedMeetings.value.push(meeting)
  }
  const mention = currentMentionQuery()
  if (mention) inputText.value = inputText.value.slice(0, mention.at)
  mentionOpen.value = false
}

async function send() {
  const text = inputText.value.trim()
  if (!text || sending.value) return
  messages.push({ role: 'user', content: text })
  inputText.value = ''
  mentionOpen.value = false
  sending.value = true
  await scrollMessages()
  try {
    const result = await sendCopilotChat({
      message: text,
      meeting_no: currentMeetingNo.value,
      topic_id: currentTopicId.value,
      referenced_meetings: referencedMeetings.value.map((meeting) => meeting.meeting_no),
      // 会议列表页复刻旧系统 Copilot：把当前表格中可见会议编号作为“本页会议”上下文。
      page_context: pageContextValue.value,
      page_meeting_nos: pageMeetingNos.value,
      model: selectedModel.value
    })
    messages.push({ role: 'assistant', content: result.reply })
    statusState.value = result.mode === 'local' ? 'loading' : 'online'
  } finally {
    sending.value = false
    await scrollMessages()
  }
}

function collectPageMeetingNos() {
  if (route.path !== '/meetings') return []
  return Array.from(document.querySelectorAll('.meeting-col-code'))
    .map((node) => (node.textContent || '').trim())
    .filter((value, index, values) => /^CM\d+/.test(value) && values.indexOf(value) === index)
    .slice(0, 10)
}

async function updatePageMeetingNos() {
  await nextTick()
  pageMeetingNos.value = collectPageMeetingNos()
}

function stopPageMeetingObserver() {
  pageMeetingObserver?.disconnect()
  pageMeetingObserver = null
}

async function updatePageMeetingObserver() {
  // Copilot 只需要在会议列表页读取表格中的会议编号；避免全局观察 body 干扰路由切换时的 DOM 更新。
  stopPageMeetingObserver()
  if (route.path !== '/meetings') return
  await nextTick()
  const root = document.querySelector('[data-soft-nav-root]')
  if (!root) return
  pageMeetingObserver = new MutationObserver(() => {
    void updatePageMeetingNos()
  })
  pageMeetingObserver.observe(root, { childList: true, subtree: true })
}

async function scrollMessages() {
  await nextTick()
  if (messagesEl.value) messagesEl.value.scrollTop = messagesEl.value.scrollHeight
}

function handleOpenEvent() {
  openPanel()
}

watch(() => route.fullPath, () => {
  referencedMeetings.value = []
  mentionOpen.value = false
  void updatePageMeetingNos()
  void updatePageMeetingObserver()
})

onMounted(() => {
  window.addEventListener('beo:open-copilot', handleOpenEvent)
  void updatePageMeetingNos()
  void updatePageMeetingObserver()
})

onUnmounted(() => {
  window.removeEventListener('beo:open-copilot', handleOpenEvent)
  stopPageMeetingObserver()
})
</script>
