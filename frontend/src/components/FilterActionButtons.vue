<template>
  <!-- 列表筛选统一操作按钮：所有搜索/重置按钮均使用 Element Plus，避免页面各自手写样式。 -->
  <ElFormItem class="filter-action-buttons">
    <ElButton class="beo-search-button" type="primary" native-type="submit" :loading="loading">
      <ElIcon><Search /></ElIcon>
      <span>{{ searchText }}</span>
    </ElButton>
    <ElButton :disabled="resetDisabled || loading" @click="emit('reset')">
      <ElIcon><Refresh /></ElIcon>
      <span>{{ resetText }}</span>
    </ElButton>
  </ElFormItem>
</template>

<script setup lang="ts">
import { Refresh, Search } from '@element-plus/icons-vue'
import { ElButton, ElFormItem, ElIcon } from 'element-plus'

withDefaults(defineProps<{
  loading?: boolean
  resetDisabled?: boolean
  searchText?: string
  resetText?: string
}>(), {
  loading: false,
  resetDisabled: false,
  searchText: '搜索',
  resetText: '重置'
})

const emit = defineEmits<{
  (event: 'reset'): void
}>()
</script>
