<template>
  <!-- 管理首页，对应旧系统 admin/index.html。 -->
  <section class="page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><DataBoard /></el-icon> 管理首页</h1>
        <p class="muted">会议、Topic、审批和用户权限概览</p>
      </div>
      <div class="split-actions">
        <RouterLink class="btn" to="/topics/approvals"><el-icon class="legacy-icon"><Checked /></el-icon> 去审批</RouterLink>
        <RouterLink class="btn btn-outline" to="/admin/users"><el-icon class="legacy-icon"><User /></el-icon> 权限管理</RouterLink>
        <RouterLink class="btn btn-outline" to="/admin/activity"><el-icon class="legacy-icon"><TrendCharts /></el-icon> 活跃统计</RouterLink>
      </div>
    </div>

    <div class="grid grid-2" :class="{ 'is-loading': loading }">
      <div class="card metric-legacy-card"><div class="card-title">会议数量</div><h1>{{ safeDashboard.meeting_count }}</h1></div>
      <div class="card metric-legacy-card"><div class="card-title">Topic 数量</div><h1>{{ safeDashboard.topic_count }}</h1></div>
      <RouterLink class="card metric-link-card metric-legacy-card" to="/topics/approvals">
        <div class="card-title">待审批 Topic</div>
        <h1>{{ safeDashboard.pending_count }}</h1>
        <span class="muted">点击进入审批列表</span>
      </RouterLink>
      <div class="card metric-legacy-card"><div class="card-title">用户数量</div><h1>{{ safeDashboard.user_count }}</h1></div>
      <RouterLink class="card metric-link-card metric-legacy-card" to="/admin/activity">
        <div class="card-title">今日活跃</div>
        <h1>{{ safeDashboard.activity.dau }}</h1>
        <span class="muted">本月活跃 {{ safeDashboard.activity.mau }}</span>
      </RouterLink>
      <RouterLink class="card metric-link-card metric-legacy-card" to="/admin/activity">
        <div class="card-title">今日功能点击</div>
        <h1>{{ safeDashboard.activity.today_operations }}</h1>
        <span class="muted">查看活跃统计</span>
      </RouterLink>
    </div>

    <div class="card admin-ops-card">
      <div class="card-title"><el-icon class="legacy-icon"><TrendCharts /></el-icon> 业务运营风险</div>
      <div class="admin-ops-grid">
        <RouterLink class="admin-ops-item" to="/meetings">
          <span>未来 7 天会议</span>
          <strong>{{ safeDashboard.operations.upcoming_meetings }}</strong>
          <small>关注会前准备和议程锁定</small>
        </RouterLink>
        <RouterLink class="admin-ops-item risk" to="/meetings">
          <span>缺少具体时间</span>
          <strong>{{ safeDashboard.operations.meetings_without_time }}</strong>
          <small>需要补齐开始/结束时间</small>
        </RouterLink>
        <RouterLink class="admin-ops-item warning" to="/topics/approvals">
          <span>审批积压</span>
          <strong>{{ safeDashboard.operations.approval_backlog }}</strong>
          <small>避免 Topic 卡在会前</small>
        </RouterLink>
        <RouterLink class="admin-ops-item" to="/my/meetings">
          <span>开放行动项</span>
          <strong>{{ safeDashboard.operations.open_action_items }}</strong>
          <small>需要负责人持续推进</small>
        </RouterLink>
        <RouterLink class="admin-ops-item risk" to="/my/meetings">
          <span>逾期行动项</span>
          <strong>{{ safeDashboard.operations.overdue_action_items }}</strong>
          <small>建议会议负责人催办</small>
        </RouterLink>
      </div>
    </div>

    <div class="card admin-recent-card">
      <div class="card-title-action">
        <div class="card-title"><el-icon class="legacy-icon"><Tickets /></el-icon> 最近操作</div>
        <RouterLink class="btn btn-outline btn-sm" to="/admin/audit-logs">全部记录</RouterLink>
      </div>
      <table class="admin-recent-table">
        <thead>
          <tr><th>时间</th><th>用户</th><th>操作</th><th>对象</th></tr>
        </thead>
        <tbody>
          <tr v-for="log in safeDashboard.recent_logs" :key="log.id">
            <td>{{ formatDateTime(log.created_at) }}</td>
            <td><span class="admin-recent-user" :title="log.display_name_snapshot || log.username_snapshot || '-'">{{ log.display_name_snapshot || log.username_snapshot || '-' }}</span></td>
            <td><span class="admin-recent-action" :title="actionText(log.action)">{{ actionText(log.action) }}</span></td>
            <td><span class="admin-recent-target" :title="log.target_label || '-'">{{ log.target_label || '-' }}</span></td>
          </tr>
          <tr v-if="!safeDashboard.recent_logs.length && !loading"><td colspan="4" class="muted admin-recent-empty">暂无操作记录</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Checked, DataBoard, Tickets, TrendCharts, User } from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { emptyAdminDashboard, getAdminDashboard, type AdminDashboard } from '../api/admin'
import { actionText, formatDateTime } from '../utils/format'

const dashboard = ref<AdminDashboard | null>(null)
const safeDashboard = computed(() => dashboard.value || emptyAdminDashboard)
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    dashboard.value = await getAdminDashboard()
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
