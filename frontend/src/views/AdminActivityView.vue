<template>
  <!-- 管理端活跃统计页：基于前端埋点事件展示使用趋势、功能热点和用户分布。 -->
  <section class="page activity-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><TrendCharts /></el-icon> 活跃统计</h1>
        <p class="muted">基于功能点击埋点统计用户、模块、页面和时段使用情况。</p>
      </div>
      <RouterLink class="btn btn-secondary" to="/admin"><el-icon class="legacy-icon"><Back /></el-icon> 返回管理首页</RouterLink>
    </div>

    <div class="activity-overview-grid" :class="{ 'is-loading': loading }">
      <section class="card activity-kpi-card">
        <span>今日活跃用户</span>
        <strong>{{ activity?.dau || 0 }}</strong>
        <small>今日有功能点击的去重用户</small>
      </section>
      <section class="card activity-kpi-card">
        <span>今日功能点击</span>
        <strong>{{ activity?.today_operations || 0 }}</strong>
        <small>所有页面按钮与导航点击</small>
      </section>
      <section class="card activity-kpi-card">
        <span>近 7 天活跃用户</span>
        <strong>{{ activity?.last_7_days_active_users || 0 }}</strong>
        <small>近 7 天去重用户</small>
      </section>
      <section class="card activity-kpi-card">
        <span>近 7 天功能点击</span>
        <strong>{{ activity?.last_7_days_operations || 0 }}</strong>
        <small>近 7 天点击总量</small>
      </section>
      <section class="card activity-kpi-card activity-kpi-total">
        <span>本月活跃用户</span>
        <strong>{{ activity?.mau || 0 }}</strong>
        <small>本月去重用户</small>
      </section>
      <section class="card activity-kpi-card activity-kpi-total">
        <span>本月功能点击</span>
        <strong>{{ activity?.month_operations || 0 }}</strong>
        <small>本月累计点击</small>
      </section>
    </div>

    <section class="card activity-chart-card">
      <div class="card-title card-title-action">
        <span><el-icon class="legacy-icon"><TrendCharts /></el-icon> 近 14 天趋势</span>
        <div class="activity-chart-legend">
          <span><i class="activity-legend-dot active"></i>活跃用户</span>
          <span><i class="activity-legend-dot operations"></i>功能点击</span>
        </div>
      </div>
      <div class="activity-chart-summary">
        <span>活跃合计 <strong>{{ activity?.trend_totals.active_users || 0 }}</strong></span>
        <span>点击合计 <strong>{{ activity?.trend_totals.operations || 0 }}</strong></span>
        <span>峰值日期 <strong>{{ shortDate(activity?.trend_totals.peak_date) }}</strong></span>
      </div>
      <div class="activity-svg-wrap" aria-label="近 14 天活跃趋势">
        <svg class="activity-svg-chart" viewBox="0 0 760 320" role="img" aria-label="近 14 天活跃用户与功能点击趋势">
          <g class="activity-svg-grid">
            <line v-for="line in gridLines" :key="line.key" :x1="plot.left" :x2="plot.right" :y1="line.y" :y2="line.y" />
            <text v-for="line in gridLines" :key="`left-${line.key}`" x="8" :y="line.y + 4">{{ line.activeLabel }}</text>
            <text v-for="line in gridLines" :key="`right-${line.key}`" x="725" :y="line.y + 4">{{ line.clickLabel }}</text>
          </g>
          <g class="activity-svg-bars">
            <rect v-for="row in chartRows" :key="`bar-${row.date}`" class="activity-svg-bar" :x="row.barX" :y="row.barY" :width="row.barWidth" :height="row.barHeight" rx="4" />
          </g>
          <polyline v-if="chartRows.length" class="activity-svg-line" :points="activePolyline" />
          <g class="activity-svg-points">
            <circle v-for="row in chartRows" :key="`point-${row.date}`" :cx="row.x" :cy="row.activeY" r="4.5" />
          </g>
          <g class="activity-svg-labels">
            <text v-for="row in chartRows" :key="`date-${row.date}`" :x="row.x" y="302">{{ shortDate(row.date) }}</text>
          </g>
          <text class="activity-svg-axis-title" x="8" y="18">活跃用户</text>
          <text class="activity-svg-axis-title right" x="724" y="18">功能点击</text>
        </svg>
        <div v-if="!chartRows.length && !loading" class="activity-empty-chart">暂无活跃趋势数据</div>
      </div>
    </section>

    <div class="activity-insight-grid">
      <section class="card">
        <div class="card-title"><el-icon class="legacy-icon"><TrendCharts /></el-icon> 模块热度</div>
        <div class="activity-rank-list">
          <div v-for="row in activity?.top_modules || []" :key="row.module" class="activity-rank-row">
            <div><strong>{{ row.module }}</strong><span>{{ row.active_users }} 位用户</span></div>
            <div class="activity-rank-bar"><span :style="{ width: `${percent(row.click_count, maxModuleClicks)}%` }"></span></div>
            <b>{{ row.click_count }}</b>
          </div>
          <div v-if="!(activity?.top_modules || []).length && !loading" class="muted">暂无模块数据</div>
        </div>
      </section>

      <section class="card">
        <div class="card-title"><el-icon class="legacy-icon"><Aim /></el-icon> 功能热点</div>
        <div class="activity-rank-list">
          <div v-for="row in activity?.top_features || []" :key="row.feature_key" class="activity-rank-row">
            <div><strong>{{ row.feature_name }}</strong><span>{{ row.module }} · {{ row.active_users }} 位用户</span></div>
            <div class="activity-rank-bar feature"><span :style="{ width: `${percent(row.click_count, maxFeatureClicks)}%` }"></span></div>
            <b>{{ row.click_count }}</b>
          </div>
          <div v-if="!(activity?.top_features || []).length && !loading" class="muted">暂无功能数据</div>
        </div>
      </section>
    </div>

    <div class="activity-insight-grid">
      <section class="card">
        <div class="card-title"><el-icon class="legacy-icon"><Position /></el-icon> 页面访问热点</div>
        <div class="activity-route-list">
          <div v-for="row in activity?.top_routes || []" :key="row.route_path" class="activity-route-row">
            <code>{{ row.route_path }}</code>
            <span>{{ row.active_users }} 人</span>
            <strong>{{ row.click_count }}</strong>
          </div>
          <div v-if="!(activity?.top_routes || []).length && !loading" class="muted">暂无页面访问数据</div>
        </div>
      </section>

      <section class="card">
        <div class="card-title"><el-icon class="legacy-icon"><PieChart /></el-icon> 用户角色分布</div>
        <div class="activity-role-grid">
          <div v-for="row in activity?.role_distribution || []" :key="row.role" class="activity-role-card">
            <span>{{ roleText(row.role) }}</span>
            <strong>{{ row.click_count }}</strong>
            <small>{{ row.active_users }} 位用户</small>
            <div class="activity-role-meter"><span :style="{ width: `${percent(row.click_count, maxRoleClicks)}%` }"></span></div>
          </div>
          <div v-if="!(activity?.role_distribution || []).length && !loading" class="muted">暂无角色分布数据</div>
        </div>
      </section>
    </div>

    <section class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Clock /></el-icon> 今日时段分布</div>
      <div class="activity-hour-grid">
        <div v-for="row in activity?.hourly_distribution || []" :key="row.hour" class="activity-hour-cell" :title="`${row.hour}:00 点击 ${row.click_count}`">
          <span :style="{ height: `${percent(row.click_count, maxHourClicks)}%` }"></span>
          <small>{{ row.hour }}</small>
        </div>
      </div>
    </section>

    <section class="card activity-users-card">
      <div class="card-title"><el-icon class="legacy-icon"><User /></el-icon> 近 30 天活跃用户排行</div>
      <table class="activity-user-table">
        <thead>
          <tr><th>用户</th><th>角色</th><th>点击次数</th><th>最后活跃</th></tr>
        </thead>
        <tbody>
          <tr v-for="row in activity?.top_users || []" :key="row.user_id">
            <td><strong>{{ row.display_name_snapshot || row.username_snapshot }}</strong><div class="muted">{{ row.username_snapshot }}</div></td>
            <td>{{ roleText(row.role_snapshot || '') }}</td>
            <td><span class="activity-count">{{ row.operation_count }}</span></td>
            <td>{{ formatDateTime(row.last_active) }}</td>
          </tr>
          <tr v-if="!(activity?.top_users || []).length && !loading"><td colspan="4" class="muted">暂无活跃数据</td></tr>
        </tbody>
      </table>
    </section>
  </section>
</template>

<script setup lang="ts">
import { Aim, Back, Clock, PieChart, Position, TrendCharts, User } from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { getAdminActivity, type ActivitySummary } from '../api/admin'
import { formatDateTime } from '../utils/format'

const activity = ref<ActivitySummary | null>(null)
const loading = ref(false)
const maxActive = computed(() => activity.value?.daily_trends?.[0]?.max_active || 1)
const maxOperations = computed(() => activity.value?.daily_trends?.[0]?.max_operations || 1)
const maxModuleClicks = computed(() => Math.max(...(activity.value?.top_modules || []).map((row) => row.click_count), 1))
const maxFeatureClicks = computed(() => Math.max(...(activity.value?.top_features || []).map((row) => row.click_count), 1))
const maxRoleClicks = computed(() => Math.max(...(activity.value?.role_distribution || []).map((row) => row.click_count), 1))
const maxHourClicks = computed(() => Math.max(...(activity.value?.hourly_distribution || []).map((row) => row.click_count), 1))
const plot = { left: 50, right: 710, top: 28, bottom: 270, height: 242 }

const chartRows = computed(() => {
  const rows = activity.value?.daily_trends || []
  const gap = rows.length > 1 ? (plot.right - plot.left) / (rows.length - 1) : 0
  const barWidth = Math.min(28, Math.max(14, (plot.right - plot.left) / Math.max(rows.length, 1) * 0.42))
  return rows.map((row, index) => {
    const x = rows.length > 1 ? plot.left + index * gap : (plot.left + plot.right) / 2
    const activeY = scaleY(row.active_users, maxActive.value)
    const barHeight = row.operations ? Math.max(4, (row.operations / maxOperations.value) * plot.height) : 0
    return { ...row, x, activeY, barWidth, barX: x - barWidth / 2, barY: plot.bottom - barHeight, barHeight }
  })
})
const activePolyline = computed(() => chartRows.value.map((row) => `${row.x},${row.activeY}`).join(' '))
const gridLines = computed(() => [1, 0.5, 0].map((ratio) => ({
  key: ratio,
  y: plot.top + (1 - ratio) * plot.height,
  activeLabel: Math.round(maxActive.value * ratio),
  clickLabel: Math.round(maxOperations.value * ratio)
})))

function shortDate(value?: string | null) {
  return value ? value.slice(5, 10) : '-'
}

function scaleY(value: number, maxValue: number) {
  return plot.bottom - (value / Math.max(maxValue, 1)) * plot.height
}

function percent(value: number, maxValue: number) {
  return value > 0 ? Math.max(5, Math.round((value / Math.max(maxValue, 1)) * 100)) : 0
}

function roleText(role: string) {
  return ({ admin: '管理员', group_leader: '组长', user: '普通用户', unknown: '未知角色' } as Record<string, string>)[role] || role || '未知角色'
}

async function load() {
  loading.value = true
  try {
    activity.value = await getAdminActivity()
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>
