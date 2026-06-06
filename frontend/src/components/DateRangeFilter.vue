<template>
  <!-- 统一列表日期范围筛选：使用 Element Plus 日期组件，保留开始/结束可单独填写的能力。 -->
  <ElFormItem :label="label" class="date-range-filter">
    <div class="date-range-filter__body">
      <ElDatePicker
        :model-value="startValue || undefined"
        type="date"
        value-format="YYYY-MM-DD"
        placeholder="开始日期"
        :aria-label="`${label} 从`"
        @update:model-value="emitStart"
      />
      <span class="date-range-filter__separator">至</span>
      <ElDatePicker
        :model-value="endValue || undefined"
        type="date"
        value-format="YYYY-MM-DD"
        placeholder="结束日期"
        :aria-label="`${label} 到`"
        @update:model-value="emitEnd"
      />
    </div>
  </ElFormItem>
</template>

<script setup lang="ts">
import { ElDatePicker, ElFormItem } from 'element-plus'

defineProps<{
  label: string
  startValue: string
  endValue: string
}>()

const emit = defineEmits<{
  (event: 'update:startValue', value: string): void
  (event: 'update:endValue', value: string): void
}>()

function normalizeDate(value: string | number | Date | null | undefined) {
  return typeof value === 'string' ? value : ''
}

function emitStart(value: string | number | Date | null | undefined) {
  emit('update:startValue', normalizeDate(value))
}

function emitEnd(value: string | number | Date | null | undefined) {
  emit('update:endValue', normalizeDate(value))
}
</script>
