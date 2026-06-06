<template>
  <!-- 全局布局复刻旧系统 base.html：顶部用户区、左侧菜单、右侧内容区和全局 Copilot。 -->
  <div class="legacy-shell">
    <header class="navbar">
      <div class="brand">
        <span class="brand-mark" aria-hidden="true">
          <span class="brand-mark-ring"></span>
          <span class="brand-mark-grid">
            <span></span>
            <span></span>
            <span></span>
            <span></span>
          </span>
        </span>
        <span class="brand-name">BEO Meeting</span>
      </div>
      <div class="user-info">
        <RouterLink class="notification-link" to="/notifications" :class="{ active: route.path === '/notifications' }" title="通知中心">
          <el-icon><Bell /></el-icon>
          <span v-if="unreadCount" class="notification-badge">{{ unreadCount > 99 ? '99+' : unreadCount }}</span>
        </RouterLink>
        <RouterLink to="/profile" :class="{ active: route.path === '/profile' }" title="个人信息">
          {{ auth.user?.display_name || auth.user?.username || '用户' }}
        </RouterLink>
        <div class="user-avatar">{{ avatarText }}</div>
        <button class="logout-link" type="button" @click="logout">
          <el-icon><SwitchButton /></el-icon>
          登出
        </button>
      </div>
    </header>

    <aside class="sidebar" data-soft-nav-sidebar>
      <div class="sidebar-section">
        <div class="sidebar-section-title">主要功能</div>
        <RouterLink to="/meetings" :class="{ active: activeMenu === '/meetings' }">
          <el-icon><Calendar /></el-icon>
          <span class="sidebar-label">会议列表</span>
        </RouterLink>
        <RouterLink to="/my/meetings" :class="{ active: activeMenu === '/my/meetings' }">
          <el-icon><Memo /></el-icon>
          <span class="sidebar-label">我的会议</span>
        </RouterLink>
        <RouterLink v-if="auth.canManageMeetings" to="/agenda" :class="{ active: activeMenu.startsWith('/agenda') }">
          <el-icon><Operation /></el-icon>
          <span class="sidebar-label">议程编排</span>
        </RouterLink>
        <RouterLink to="/topics/drafts" :class="{ active: activeMenu.startsWith('/topics/drafts') }">
          <el-icon><Document /></el-icon>
          <span class="sidebar-label">草稿箱</span>
        </RouterLink>
      </div>

      <div v-if="auth.canManageAI" class="sidebar-section">
        <div class="sidebar-section-title">AI 工坊</div>
        <RouterLink to="/ai-workshop/prompt" :class="{ active: activeMenu === '/ai-workshop' || activeMenu === '/ai-workshop/prompt' }">
          <el-icon><MagicStick /></el-icon>
          <span class="sidebar-label">提示词管理</span>
        </RouterLink>
        <RouterLink to="/ai-workshop/knowhow" :class="{ active: activeMenu === '/ai-workshop/knowhow' }">
          <el-icon><Collection /></el-icon>
          <span class="sidebar-label">知识沉淀</span>
        </RouterLink>
      </div>

      <div v-if="auth.canManageMeetings || auth.canManageUsers" class="sidebar-section">
        <div class="sidebar-section-title">系统管理</div>
        <RouterLink v-if="auth.canManageMeetings" to="/admin" :class="{ active: activeMenu === '/admin' }">
          <el-icon><DataBoard /></el-icon>
          <span class="sidebar-label">管理首页</span>
        </RouterLink>
        <RouterLink v-if="auth.canManageMeetings" to="/admin/config" :class="{ active: activeMenu === '/admin/config' }">
          <el-icon><Setting /></el-icon>
          <span class="sidebar-label">配置表</span>
        </RouterLink>
        <RouterLink v-if="auth.canManageUsers" to="/admin/users" :class="{ active: activeMenu === '/admin/users' }">
          <el-icon><User /></el-icon>
          <span class="sidebar-label">权限管理</span>
        </RouterLink>
        <RouterLink v-if="auth.canManageMeetings" to="/admin/audit-logs" :class="{ active: activeMenu === '/admin/audit-logs' }">
          <el-icon><Tickets /></el-icon>
          <span class="sidebar-label">操作记录</span>
        </RouterLink>
        <RouterLink v-if="auth.canManageMeetings" to="/admin/activity" :class="{ active: activeMenu === '/admin/activity' }">
          <el-icon><TrendCharts /></el-icon>
          <span class="sidebar-label">活跃统计</span>
        </RouterLink>
        <RouterLink v-if="auth.canManageMeetings" to="/admin/topic-approvals" :class="{ active: activeMenu === '/admin/topic-approvals' || activeMenu === '/topics/approvals' }">
          <el-icon><Checked /></el-icon>
          <span class="sidebar-label">Topic 审批</span>
        </RouterLink>
      </div>
      <div class="sidebar-footer">
        <span>Version {{ appVersion }}</span>
        <span>Released at {{ releaseTime }}</span>
        <strong>{{ poweredBy }}</strong>
      </div>
    </aside>

    <main class="content" data-soft-nav-root>
      <RouterView />
    </main>
    <div v-if="loading.isLoading" class="global-loading-mask" aria-label="接口处理中">
      <div class="global-loading-indicator">
        <el-icon><Loading /></el-icon>
        <span>处理中...</span>
      </div>
    </div>
    <CopilotPanel />
  </div>
</template>

<script setup lang="ts">
import { Bell, Calendar, Checked, Collection, DataBoard, Document, Loading, MagicStick, Memo, Operation, Setting, SwitchButton, Tickets, TrendCharts, User } from '@element-plus/icons-vue'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { getUnreadCount } from '../api/notifications'
import { useAuthStore } from '../stores/auth'
import { useLoadingStore } from '../stores/loading'
import CopilotPanel from '../components/CopilotPanel.vue'
import { appVersion, poweredBy, releaseTime } from '../config/version'

const auth = useAuthStore()
const loading = useLoadingStore()
const route = useRoute()
const router = useRouter()
const unreadCount = ref(0)

const activeMenu = computed(() => route.path)
const avatarText = computed(() => (auth.user?.display_name || auth.user?.username || '用').slice(0, 1))

function logout() {
  auth.logout()
  void router.push('/login')
}

async function loadUnreadCount() {
  if (!auth.token) return
  try {
    const result = await getUnreadCount()
    unreadCount.value = result.unread_count
  } catch {
    // 后端重启或登录态过期时不让通知徽标影响主页面使用，统一错误仍交给 http 拦截器处理。
    unreadCount.value = 0
  }
}

function handleNotificationRefresh() {
  void loadUnreadCount()
}

onMounted(() => {
  void loadUnreadCount()
  window.addEventListener('beo:notifications-refresh', handleNotificationRefresh)
})

onUnmounted(() => {
  window.removeEventListener('beo:notifications-refresh', handleNotificationRefresh)
})
</script>
