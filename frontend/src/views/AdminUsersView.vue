<template>
  <!-- 权限管理页：面向真实大用户量，使用“筛选 + 分页表格 + 抽屉编辑”替代逐行展开表单。 -->
  <section class="page admin-users-page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><User /></el-icon> {{ pageTitle }}</h1>
        <p class="muted">{{ pageDescription }}</p>
      </div>
      <div class="page-header-actions">
        <ElButton type="primary" @click="showCreate = true">
          <ElIcon><Plus /></ElIcon>
          新增用户
        </ElButton>
      </div>
    </div>

    <div class="permission-redesign-layout" :class="{ 'permission-layout-single': auth.user?.role !== 'admin' }">
      <section class="card permission-user-panel">
        <div class="card-title card-title-action">
          <span><LegacySvgIcon name="table" /> 用户列表 <span class="user-list-count">共 {{ userTotal }} 人</span></span>
        </div>

        <ElForm class="permission-filter-form list-filter-form" label-position="top" @submit.prevent="applyUserSearch">
          <ElFormItem label="账号">
            <ElInput v-model="userFilters.username" clearable placeholder="输入账号" />
          </ElFormItem>
          <ElFormItem label="显示名">
            <ElInput v-model="userFilters.display_name" clearable placeholder="输入显示名" />
          </ElFormItem>
          <ElFormItem label="邮箱">
            <ElInput v-model="userFilters.email" clearable placeholder="输入邮箱" />
          </ElFormItem>
          <ElFormItem label="部门">
            <ElInput v-model="userFilters.dept" clearable placeholder="输入部门" />
          </ElFormItem>
          <ElFormItem label="角色">
            <ElSelect v-model="userFilters.role" clearable placeholder="全部角色">
              <ElOption label="普通用户" value="user" />
              <ElOption label="组长" value="group_leader" />
              <ElOption label="管理员" value="admin" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="用户组">
            <ElSelect v-model="userFilters.group_id" clearable filterable placeholder="全部用户组">
              <ElOption v-for="group in groups" :key="group.id" :label="group.name" :value="group.id" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="状态">
            <ElSelect v-model="userFilters.enabled" clearable placeholder="全部状态">
              <ElOption label="启用" value="enabled" />
              <ElOption label="禁用" value="disabled" />
            </ElSelect>
          </ElFormItem>
          <FilterActionButtons :loading="loading" :reset-disabled="!hasActiveUserFilters" @reset="resetUserSearch" />
        </ElForm>

        <div class="permission-table-wrap">
          <ElTable v-loading="loading" class="permission-user-table" :data="users" border stripe empty-text="暂无用户">
            <ElTableColumn label="用户" min-width="220">
              <template #default="{ row }">
                <div class="permission-user-cell">
                  <span class="permission-user-avatar">{{ avatarText(row) }}</span>
                  <div class="permission-user-main">
                    <strong>{{ row.display_name || row.username }}</strong>
                    <span>{{ row.username }}</span>
                  </div>
                </div>
              </template>
            </ElTableColumn>
            <ElTableColumn label="邮箱" min-width="220">
              <template #default="{ row }">{{ row.email || '-' }}</template>
            </ElTableColumn>
            <ElTableColumn label="部门" min-width="150">
              <template #default="{ row }">{{ row.dept || '-' }}</template>
            </ElTableColumn>
            <ElTableColumn label="角色" width="120">
              <template #default="{ row }">
                <span class="user-role-chip" :class="`role-${row.role}`">{{ roleText(row.role) }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="用户组" min-width="150">
              <template #default="{ row }">
                <span class="user-group-chip">{{ row.group?.name || '未分组' }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="状态" width="110">
              <template #default="{ row }">
                <span class="user-status-chip" :class="row.enabled ? 'on' : 'off'"><span class="status-dot"></span>{{ row.enabled ? '启用' : '禁用' }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <div class="permission-row-actions">
                  <ElButton type="primary" link @click="openEditDrawer(row)">
                    <ElIcon><Edit /></ElIcon>
                    编辑
                  </ElButton>
                  <ElButton v-if="canDeleteUser(row)" type="danger" link @click="removeUser(row)">
                    <ElIcon><Delete /></ElIcon>
                    删除
                  </ElButton>
                </div>
              </template>
            </ElTableColumn>
          </ElTable>
        </div>

        <div class="permission-table-footer">
          <ElPagination
            v-model:current-page="userPage"
            v-model:page-size="userPageSize"
            :page-sizes="[10, 20, 50, 100]"
            :total="userTotal"
            layout="total, sizes, prev, pager, next, jumper"
            @current-change="changeUserPage"
            @size-change="changeUserPageSize"
          />
        </div>
      </section>

      <aside v-if="auth.user?.role === 'admin'" class="card permission-group-panel">
        <div class="card-title"><LegacySvgIcon name="layers" /> 用户组管理</div>
        <div class="permission-group-create">
          <ElInput v-model="groupForm.name" clearable placeholder="新用户组名称" @keyup.enter="saveGroup" />
          <ElButton type="primary" @click="saveGroup">
            <ElIcon><Plus /></ElIcon>
            新增
          </ElButton>
        </div>
        <div class="permission-group-list">
          <div v-for="group in groups" :key="group.id" class="permission-group-row">
            <div class="permission-group-main">
              <ElInput
                v-if="isCustomGroup(group)"
                v-model="groupEditNames[group.id]"
                size="small"
                @keyup.enter="saveGroupName(group)"
                @blur="saveGroupName(group)"
              />
              <strong v-else>{{ group.name }}</strong>
              <span>{{ group.member_count || 0 }} 人</span>
            </div>
            <ElButton v-if="isCustomGroup(group)" type="danger" link @click="removeGroup(group)">
              <ElIcon><Delete /></ElIcon>
            </ElButton>
            <span v-else class="group-default-tag">默认</span>
          </div>
        </div>
        <p class="group-manager-hint muted">删除自定义组后，组内成员会自动变为未分组。</p>
      </aside>
    </div>

    <ElDialog v-model="showCreate" title="新增用户" width="720px" destroy-on-close>
      <ElForm class="permission-dialog-form" label-position="top" @submit.prevent="saveUser">
        <ElFormItem label="登录账号">
          <ElInput v-model="userForm.username" clearable placeholder="输入登录账号" />
        </ElFormItem>
        <ElFormItem label="显示名称">
          <ElInput v-model="userForm.display_name" clearable placeholder="默认同登录账号" />
        </ElFormItem>
        <ElFormItem label="邮箱">
          <ElInput v-model="userForm.email" clearable placeholder="name@example.com" />
        </ElFormItem>
        <ElFormItem label="部门">
          <ElInput v-model="userForm.dept" clearable placeholder="所属部门" />
        </ElFormItem>
        <ElFormItem label="初始密码">
          <ElInput v-model="userForm.password" show-password placeholder="至少 6 位" />
        </ElFormItem>
        <ElFormItem v-if="auth.user?.role === 'admin'" label="角色">
          <ElSelect v-model="userForm.role" placeholder="选择角色">
            <ElOption label="普通用户" value="user" />
            <ElOption label="组长" value="group_leader" />
            <ElOption label="管理员" value="admin" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="auth.user?.role === 'admin'" label="所属用户组">
          <ElSelect v-model="userForm.group_id" clearable filterable placeholder="不归属用户组">
            <ElOption v-for="group in groups" :key="group.id" :label="group.name" :value="group.id" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="auth.user?.role === 'admin'" label="账号状态">
          <ElSwitch v-model="userForm.enabled" active-text="启用" inactive-text="禁用" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="showCreate = false">取消</ElButton>
        <ElButton type="primary" :loading="loading" @click="saveUser">创建</ElButton>
      </template>
    </ElDialog>

    <ElDrawer v-model="editDrawerOpen" size="520px" title="编辑用户" destroy-on-close>
      <div v-if="editingUser" class="permission-drawer">
        <div class="permission-drawer-profile">
          <span class="permission-user-avatar large">{{ avatarText(editingUser) }}</span>
          <div>
            <strong>{{ editingUser.display_name || editingUser.username }}</strong>
            <span>{{ editingUser.username }}</span>
          </div>
          <span class="user-status-chip" :class="editForm.enabled ? 'on' : 'off'"><span class="status-dot"></span>{{ editForm.enabled ? '启用' : '禁用' }}</span>
        </div>

        <ElForm class="permission-drawer-form" label-position="top" @submit.prevent="saveEditUser">
          <ElFormItem label="显示名称">
            <ElInput v-model="editForm.display_name" clearable />
          </ElFormItem>
          <ElFormItem label="邮箱">
            <ElInput v-model="editForm.email" clearable />
          </ElFormItem>
          <ElFormItem label="部门">
            <ElInput v-model="editForm.dept" clearable />
          </ElFormItem>
          <ElFormItem label="角色">
            <ElSelect v-model="editForm.role" :disabled="auth.user?.role !== 'admin' || editingUser.id === auth.user?.id">
              <ElOption label="普通用户" value="user" />
              <ElOption label="组长" value="group_leader" />
              <ElOption label="管理员" value="admin" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="用户组">
            <ElSelect v-model="editForm.group_id" clearable filterable :disabled="auth.user?.role !== 'admin'" placeholder="不归属用户组">
              <ElOption v-for="group in groups" :key="group.id" :label="group.name" :value="group.id" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="账号状态">
            <ElSwitch v-model="editForm.enabled" :disabled="editingUser.id === auth.user?.id" active-text="启用" inactive-text="禁用" />
          </ElFormItem>
        </ElForm>

        <div class="permission-drawer-actions">
          <ElButton @click="editDrawerOpen = false">取消</ElButton>
          <ElButton type="primary" :loading="loading" @click="saveEditUser">
            <ElIcon><Check /></ElIcon>
            保存修改
          </ElButton>
        </div>

        <div class="permission-password-box">
          <div>
            <strong>重置密码</strong>
            <span class="muted">仅重置当前用户密码，不影响角色和用户组。</span>
          </div>
          <div class="permission-password-row">
            <ElInput v-model="passwordValue" show-password placeholder="新密码（至少 6 位）" />
            <ElButton @click="resetEditingPassword">
              <ElIcon><Key /></ElIcon>
              重置
            </ElButton>
          </div>
        </div>
      </div>
    </ElDrawer>
  </section>
</template>

<script setup lang="ts">
import { Check, Delete, Edit, Key, Plus, User } from '@element-plus/icons-vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { createGroup, createUser, deleteGroup, deleteUser, listGroups, queryUsersPage, resetUserPassword, updateGroup, updateUser, type Group } from '../api/admin'
import type { UserProfile } from '../api/auth'
import FilterActionButtons from '../components/FilterActionButtons.vue'
import LegacySvgIcon from '../components/LegacySvgIcon.vue'
import { useAuthStore } from '../stores/auth'
import { buildListPayload, loadListQueryCache, saveListQueryCache } from '../utils/listQuery'

const auth = useAuthStore()
const users = ref<UserProfile[]>([])
const groups = ref<Group[]>([])
const loading = ref(false)
const showCreate = ref(false)
const editDrawerOpen = ref(false)
const editingUser = ref<UserProfile | null>(null)
const defaultUserFilters = { username: '', display_name: '', email: '', dept: '', role: '', group_id: null as number | null, enabled: '' }
const cachedUserQuery = loadListQueryCache('admin-users', defaultUserFilters, 10, auth.user?.id)
const userFilters = reactive({ ...cachedUserQuery.filters })
const userPage = ref(cachedUserQuery.page)
const userPageSize = ref(cachedUserQuery.page_size)
const userTotal = ref(0)
const groupEditNames = reactive<Record<number, string>>({})
const userForm = reactive({ username: '', password: '123456', display_name: '', email: '', dept: '', role: 'user', enabled: true, group_id: null as number | null })
const editForm = reactive({ display_name: '', email: '', dept: '', role: 'user', enabled: true, group_id: null as number | null })
const groupForm = reactive({ name: '' })
const passwordValue = ref('123456')

const pageTitle = computed(() => auth.user?.role === 'admin' ? '权限管理' : '组员管理')
const pageDescription = computed(() => auth.user?.role === 'admin'
  ? '管理员可创建用户、启用/禁用账号、切换角色与所属用户组、重置密码。'
  : '组长可在本组内创建组员、启用/禁用账号、调整所属用户组、重置密码（无法变更角色）。')
const hasActiveUserFilters = computed(() => Object.values(userFilters).some((value) => value !== null && String(value || '').trim()))

function roleText(role: string) {
  return ({ admin: '管理员', group_leader: '组长', user: '普通用户' } as Record<string, string>)[role] || role
}

function avatarText(user: UserProfile) {
  return (user.display_name || user.username || '?').slice(0, 1).toUpperCase()
}

function isCustomGroup(group: Group) {
  return group.code.startsWith('custom-') && !group.is_admin_group
}

function canDeleteUser(user: UserProfile) {
  return auth.user?.role === 'admin' && user.id !== auth.user?.id
}

function resetUserForm() {
  Object.assign(userForm, { username: '', password: '123456', display_name: '', email: '', dept: '', role: 'user', enabled: true, group_id: null })
}

function syncGroupEditNames() {
  groups.value.forEach((group) => {
    groupEditNames[group.id] = group.name
  })
}

function openEditDrawer(user: UserProfile) {
  editingUser.value = user
  Object.assign(editForm, {
    display_name: user.display_name || user.username,
    email: user.email || '',
    dept: user.dept || '',
    role: user.role,
    enabled: user.enabled,
    group_id: user.group?.id || null
  })
  passwordValue.value = '123456'
  editDrawerOpen.value = true
}

function validateUserForm(isCreate = false) {
  if (isCreate && !userForm.username.trim()) {
    ElMessage.warning('请输入登录账号')
    return false
  }
  if (isCreate && userForm.password.trim().length < 6) {
    ElMessage.warning('初始密码至少 6 位')
    return false
  }
  return true
}

async function saveUser() {
  if (!validateUserForm(true)) return
  await createUser({ ...userForm, username: userForm.username.trim(), password: userForm.password.trim() })
  ElMessage.success('用户已创建')
  showCreate.value = false
  resetUserForm()
  userPage.value = 1
  await load()
}

async function saveEditUser() {
  if (!editingUser.value) return
  await updateUser(editingUser.value.id, { ...editForm })
  ElMessage.success('用户权限已更新')
  editDrawerOpen.value = false
  await load()
}

async function resetEditingPassword() {
  if (!editingUser.value) return
  if (passwordValue.value.trim().length < 6) {
    ElMessage.warning('新密码至少 6 位')
    return
  }
  await resetUserPassword(editingUser.value.id, passwordValue.value.trim())
  ElMessage.success('密码已重置')
}

async function removeUser(user: UserProfile) {
  await ElMessageBox.confirm('确认删除该用户吗？仅在该用户没有任何业务记录时才能删除，此操作不可撤销。', '删除确认', { type: 'warning' })
  await deleteUser(user.id)
  ElMessage.success('用户已删除')
  await load()
}

async function saveGroup() {
  const name = groupForm.name.trim()
  if (!name) {
    ElMessage.warning('请输入用户组名称')
    return
  }
  await createGroup({ name })
  ElMessage.success('用户组已创建')
  groupForm.name = ''
  await load()
}

async function saveGroupName(group: Group) {
  const nextName = (groupEditNames[group.id] || '').trim()
  if (!nextName || nextName === group.name) return
  await updateGroup(group.id, { name: nextName, is_admin_group: false })
  ElMessage.success('用户组名称已更新')
  await load()
}

async function removeGroup(group: Group) {
  await ElMessageBox.confirm('确认删除该用户组吗？组内成员会自动变为未分组。', '删除确认', { type: 'warning' })
  await deleteGroup(group.id)
  ElMessage.success('用户组已删除')
  await load()
}

async function load() {
  loading.value = true
  try {
    // 权限页真实用户量较大，列表按页加载；搜索拆分账号、姓名、邮箱、部门、角色和用户组。
    saveListQueryCache('admin-users', userFilters, userPage.value, userPageSize.value, auth.user?.id)
    const [userResult, groupResult] = await Promise.all([
      queryUsersPage(buildListPayload(userFilters, userPage.value, userPageSize.value)),
      listGroups()
    ])
    users.value = userResult.items
    userTotal.value = userResult.total
    userPage.value = userResult.page
    userPageSize.value = userResult.page_size
    groups.value = groupResult
    syncGroupEditNames()
  } finally {
    loading.value = false
  }
}

function applyUserSearch() {
  userPage.value = 1
  void load()
}

function resetUserSearch() {
  Object.assign(userFilters, defaultUserFilters)
  userPage.value = 1
  void load()
}

function changeUserPage(nextPage: number) {
  userPage.value = nextPage
  void load()
}

function changeUserPageSize(nextSize: number) {
  userPageSize.value = nextSize
  userPage.value = 1
  void load()
}

onMounted(load)
</script>
