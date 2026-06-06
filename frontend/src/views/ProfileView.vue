<template>
  <!-- 个人信息和修改密码页，对应旧系统 auth/profile.html 与 auth/change_password。 -->
  <section class="page">
    <div class="page-header">
      <div>
        <h1><el-icon class="legacy-icon icon-title"><User /></el-icon> 个人信息</h1>
        <p class="muted">当前登录账号信息</p>
      </div>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Tickets /></el-icon> 账号信息</div>
      <table class="profile-table">
        <tbody>
          <tr><td>用户名</td><td>{{ auth.user?.username || '-' }}</td></tr>
          <tr><td>显示名称</td><td>{{ auth.user?.display_name || '-' }}</td></tr>
          <tr><td>邮箱</td><td>{{ auth.user?.email || '-' }}</td></tr>
          <tr><td>部门</td><td>{{ auth.user?.dept || '-' }}</td></tr>
          <tr><td>角色</td><td>{{ auth.user ? roleText(auth.user.role) : '-' }}</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Edit /></el-icon> 资料维护</div>
      <form class="profile-form" @submit.prevent="saveProfile">
        <div class="grid grid-3">
          <div class="form-group"><label>显示名称</label><input v-model="profileForm.display_name" required /></div>
          <div class="form-group"><label>邮箱</label><input v-model="profileForm.email" type="email" /></div>
          <div class="form-group"><label>部门</label><input v-model="profileForm.dept" /></div>
        </div>
        <button class="btn" type="submit" :disabled="profileSaving"><el-icon class="legacy-icon"><Check /></el-icon> 保存资料</button>
      </form>
    </div>

    <div class="card">
      <div class="card-title"><el-icon class="legacy-icon"><Key /></el-icon> 修改密码</div>
      <form class="password-form" @submit.prevent="savePassword">
        <div class="grid grid-3">
          <div class="form-group"><label>旧密码</label><input v-model="form.old_password" type="password" required /></div>
          <div class="form-group"><label>新密码</label><input v-model="form.new_password" type="password" required /></div>
          <div class="form-group"><label>确认新密码</label><input v-model="form.confirm_password" type="password" required /></div>
        </div>
        <button class="btn btn-success" type="submit" :disabled="saving"><el-icon class="legacy-icon"><Check /></el-icon> 保存</button>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Check, Edit, Key, Tickets, User } from '@element-plus/icons-vue'
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { changePassword, updateProfile } from '../api/auth'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const saving = ref(false)
const profileSaving = ref(false)
const form = reactive({ old_password: '', new_password: '', confirm_password: '' })
const profileForm = reactive({ display_name: '', email: '', dept: '' })

function roleText(role: string) {
  return ({ admin: '管理员', group_leader: '组长', user: '普通用户' } as Record<string, string>)[role] || role
}

async function savePassword() {
  // 旧系统改密成功后要求重新登录，新系统保持相同处理。
  saving.value = true
  try {
    await changePassword(form)
    ElMessage.success('密码修改成功，请重新登录')
    auth.logout()
    void router.push('/login')
  } finally {
    saving.value = false
  }
}

async function saveProfile() {
  profileSaving.value = true
  try {
    auth.user = await updateProfile(profileForm)
    ElMessage.success('个人资料已保存')
  } finally {
    profileSaving.value = false
  }
}

onMounted(() => {
  Object.assign(profileForm, {
    display_name: auth.user?.display_name || '',
    email: auth.user?.email || '',
    dept: auth.user?.dept || ''
  })
})
</script>
