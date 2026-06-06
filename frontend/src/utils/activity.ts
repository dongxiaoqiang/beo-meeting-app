import type { Router } from 'vue-router'
import { recordActivityEvent } from '../api/admin'

let installed = false
let lastEventKey = ''
let lastEventAt = 0

// 安装全局功能点击采集。只统计可执行控件，输入、选择日期、文本编辑等普通表单操作不计入活跃点击。
export function installActivityTracker(router: Router) {
  if (installed) return
  installed = true
  document.addEventListener(
    'click',
    (event) => {
      const target = event.target as HTMLElement | null
      const actionable = target?.closest<HTMLElement>('button,a,[role="button"],.el-menu-item,.icon-btn,.btn')
      if (!actionable) return
      if (actionable.closest('.el-select-dropdown,.el-picker-panel,.el-date-picker,.el-message-box')) return
      if (actionable.getAttribute('data-activity-silent') === 'true') return
      const featureName = readableText(actionable)
      const routePath = router.currentRoute.value.path
      const featureKey = actionable.dataset.activityKey || `${routePath}:${featureName || actionable.tagName.toLowerCase()}`
      const now = Date.now()
      if (featureKey === lastEventKey && now - lastEventAt < 600) return
      lastEventKey = featureKey
      lastEventAt = now
      void recordActivityEvent({
        event_type: 'feature_click',
        feature_key: featureKey,
        feature_name: featureName,
        module: moduleFromPath(routePath),
        route_path: routePath
      }).catch(() => {
        // 活跃埋点不能影响业务操作，失败时静默忽略。
      })
    },
    true
  )
}

function readableText(element: HTMLElement) {
  return (
    element.dataset.activityName ||
    element.getAttribute('aria-label') ||
    element.getAttribute('title') ||
    element.textContent ||
    ''
  )
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 80)
}

function moduleFromPath(path: string) {
  if (path.startsWith('/my/meetings')) return '我的会议'
  if (path.startsWith('/meetings')) return '会议'
  if (path.startsWith('/agenda')) return '议程'
  if (path.startsWith('/topics')) return 'Topic'
  if (path.startsWith('/ai-workshop')) return 'AI 工坊'
  if (path.startsWith('/admin')) return '系统管理'
  if (path.startsWith('/notifications')) return '通知'
  if (path.startsWith('/profile')) return '个人中心'
  return '其他'
}
