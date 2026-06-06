<template>
  <!-- 旧系统模板使用 24x24 线性 SVG 图标；这里保留同一套路径，便于页面按旧版视觉精确复刻。 -->
  <span class="svg-icon legacy-svg-icon" aria-hidden="true">
    <svg viewBox="0 0 24 24" focusable="false">
      <template v-if="name === 'plus'">
        <path d="M12 5v14M5 12h14"></path>
      </template>
      <template v-else-if="name === 'key'">
        <circle cx="7.5" cy="14.5" r="3.5"></circle>
        <path d="M10 12l8-8 2 2-2 2 2 2-2 2-2-2-3.5 3.5"></path>
      </template>
      <template v-else-if="name === 'user'">
        <path d="M20 21a8 8 0 0 0-16 0"></path>
        <circle cx="12" cy="8" r="4"></circle>
      </template>
      <template v-else-if="name === 'drafts'">
        <path d="M7 4h8l4 4v12H7z"></path>
        <path d="M15 4v4h4"></path>
        <path d="M10 13h6M10 17h4"></path>
      </template>
      <template v-else-if="name === 'shield'">
        <path d="M12 3l7 3v5c0 4.5-2.8 8.3-7 10-4.2-1.7-7-5.5-7-10V6l7-3z"></path>
        <path d="M9 12l2 2 4-4"></path>
      </template>
      <template v-else-if="name === 'magic'">
        <path d="M4 20l10-10"></path>
        <path d="M12 4l1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3z"></path>
        <path d="M19 3l.6 1.6L21 5.2l-1.4.6L19 7.4l-.6-1.6-1.4-.6 1.4-.6L19 3z"></path>
        <path d="M18 15l.7 1.8 1.8.7-1.8.7L18 21l-.7-1.8-1.8-.7 1.8-.7L18 15z"></path>
      </template>
      <template v-else-if="name === 'status-dot'">
        <circle cx="12" cy="12" r="5"></circle>
      </template>
      <template v-else-if="name === 'redo'">
        <path d="M20 8v5h-5"></path>
        <path d="M19 13a7 7 0 1 1-2-7"></path>
      </template>
      <template v-else-if="name === 'edit'">
        <path d="M14 5l5 5"></path>
        <path d="M4 20l1-4 11-11 3 3-11 11-4 1z"></path>
      </template>
      <template v-else-if="name === 'clock'">
        <circle cx="12" cy="12" r="8"></circle>
        <path d="M12 8v4l3 2"></path>
      </template>
      <template v-else-if="name === 'table'">
        <rect x="4" y="5" width="16" height="14" rx="1"></rect>
        <path d="M4 10h16M9 5v14"></path>
      </template>
      <template v-else-if="name === 'eye'">
        <path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6z"></path>
        <circle cx="12" cy="12" r="3"></circle>
      </template>
      <template v-else-if="name === 'layers'">
        <path d="M12 3l9 5-9 5-9-5 9-5z"></path>
        <path d="M5 12l7 4 7-4"></path>
        <path d="M5 16l7 4 7-4"></path>
      </template>
      <template v-else-if="name === 'trash'">
        <path d="M5 7h14"></path>
        <path d="M9 7V5h6v2"></path>
        <path d="M8 10l1 9h6l1-9"></path>
        <path d="M10.5 11.5v5M13.5 11.5v5"></path>
      </template>
      <template v-else-if="name === 'save'">
        <path d="M5 4h12l2 2v14H5V4z"></path>
        <path d="M8 4v6h8"></path>
        <path d="M8 16h8"></path>
      </template>
      <template v-else>
        <circle cx="12" cy="12" r="8"></circle>
      </template>
    </svg>
  </span>
</template>

<script setup lang="ts">
// 仅开放旧系统当前已复刻的图标名称，后续页面需要时再按原模板逐个补齐。
defineProps<{
  name:
    | 'plus'
    | 'key'
    | 'user'
    | 'drafts'
    | 'shield'
    | 'magic'
    | 'status-dot'
    | 'redo'
    | 'edit'
    | 'clock'
    | 'table'
    | 'eye'
    | 'layers'
    | 'trash'
    | 'save'
}>()
</script>
