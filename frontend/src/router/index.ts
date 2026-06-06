import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import MainLayout from '../layouts/MainLayout.vue'

// 页面组件统一懒加载，生产构建时按业务模块拆包，减少首屏 JS 体积。
const LoginView = () => import('../views/LoginView.vue')
const ProfileView = () => import('../views/ProfileView.vue')
const MeetingListView = () => import('../views/MeetingListView.vue')
const MeetingDetailView = () => import('../views/MeetingDetailView.vue')
const MeetingFormView = () => import('../views/MeetingFormView.vue')
const MeetingLiveView = () => import('../views/MeetingLiveView.vue')
const MyMeetingsView = () => import('../views/MyMeetingsView.vue')
const NotificationsView = () => import('../views/NotificationsView.vue')
const TopicApprovalsView = () => import('../views/TopicApprovalsView.vue')
const TopicDraftsView = () => import('../views/TopicDraftsView.vue')
const TopicDraftFormView = () => import('../views/TopicDraftFormView.vue')
const AgendaIndexView = () => import('../views/AgendaIndexView.vue')
const AgendaBoardView = () => import('../views/AgendaBoardView.vue')
const AdminDashboardView = () => import('../views/AdminDashboardView.vue')
const AdminActivityView = () => import('../views/AdminActivityView.vue')
const AdminUsersView = () => import('../views/AdminUsersView.vue')
const AuditLogsView = () => import('../views/AuditLogsView.vue')
const AIWorkshopView = () => import('../views/AIWorkshopView.vue')
const SystemConfigView = () => import('../views/SystemConfigView.vue')

// 路由同时保留旧系统原始 URL 和新 Vue 页面承载关系，避免书签或旧入口失效。
const router = createRouter({
  history: createWebHistory('/beo/'),
  routes: [
    { path: '/login', component: LoginView },
    { path: '/auth/login', redirect: '/login' },
    {
      path: '/',
      component: MainLayout,
      children: [
        { path: '', redirect: '/meetings' },
        { path: 'profile', component: ProfileView },
        { path: 'auth/profile', component: ProfileView },
        { path: 'auth/change_password', component: ProfileView },
        { path: 'notifications', component: NotificationsView },
        { path: 'my/meetings', component: MyMeetingsView },
        { path: 'meetings', component: MeetingListView },
        { path: 'meetings/create', component: MeetingFormView },
        { path: 'meetings/:meetingNo/edit', component: MeetingFormView },
        { path: 'meetings/:meetingNo/live', component: MeetingLiveView },
        { path: 'meetings/:meetingNo', component: MeetingDetailView },
        { path: 'topics/approvals', component: TopicApprovalsView },
        { path: 'topics/drafts', component: TopicDraftsView },
        { path: 'topics/drafts/create', component: TopicDraftFormView },
        { path: 'topics/drafts/:topicId/edit', component: TopicDraftFormView },
        { path: 'agenda', component: AgendaIndexView },
        { path: 'agenda/:meetingNo', component: AgendaBoardView },
        { path: 'ai-workshop', component: AIWorkshopView, props: { initialTab: 'prompts' } },
        { path: 'ai-workshop/prompt', component: AIWorkshopView, props: { initialTab: 'prompts' } },
        { path: 'ai-workshop/knowhow', component: AIWorkshopView, props: { initialTab: 'knowhow' } },
        { path: 'admin', component: AdminDashboardView },
        { path: 'admin/config', component: SystemConfigView, props: { section: 'all' } },
        { path: 'admin/config/readiness', component: SystemConfigView, props: { section: 'readiness' } },
        { path: 'admin/config/topic-completeness', component: SystemConfigView, props: { section: 'topic' } },
        { path: 'admin/users', component: AdminUsersView },
        { path: 'admin/activity', component: AdminActivityView },
        { path: 'admin/audit-logs', component: AuditLogsView },
        { path: 'admin/topic-approvals', component: TopicApprovalsView }
      ]
    }
  ]
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (auth.token && !auth.user) {
    await auth.loadMe()
  }
  if (to.path !== '/login' && !auth.token) {
    return '/login'
  }
  if (to.path === '/login' && auth.token) {
    return '/meetings'
  }
})

export default router
