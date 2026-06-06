<template>
  <!-- 登录页，对应旧系统 auth/login.html。 -->
  <div class="login-page">
    <div class="card login-card">
      <div class="login-header">
        <el-icon class="icon-login"><Calendar /></el-icon>
        <h2>BEO Meeting</h2>
        <p>采购会议与 Topic 材料管理</p>
      </div>
      <div class="login-body">
        <form @submit.prevent="submit">
          <div class="form-group">
            <label for="username">用户名</label>
            <input id="username" v-model="form.username" autocomplete="username" required autofocus />
          </div>
          <div class="form-group">
            <label for="password">密码</label>
            <input id="password" v-model="form.password" type="password" autocomplete="current-password" required />
          </div>
          <button class="btn" type="submit" :disabled="loading">
            <el-icon class="legacy-icon"><SwitchButton /></el-icon> 登录
          </button>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Calendar, SwitchButton } from '@element-plus/icons-vue'
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const loading = ref(false)
const form = reactive({ username: 'admin', password: 'admin123' })

async function submit() {
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    void router.push('/meetings')
  } finally {
    loading.value = false
  }
}
</script>
