<template>
  <!-- 一体化远程用户选择器：单选/多选都通过输入框触发远程搜索，适配 2w 用户规模。 -->
  <ElSelect
    :model-value="selectValue"
    class="user-remote-select"
    :class="{ 'user-remote-select-multiple': multiple }"
    :multiple="multiple"
    filterable
    remote
    clearable
    reserve-keyword
    :collapse-tags="false"
    :remote-method="remoteSearch"
    :loading="loading"
    :disabled="disabled"
    :placeholder="placeholder"
    :no-data-text="keyword ? '没有匹配的用户' : '输入姓名、账号或邮箱搜索'"
    popper-class="user-remote-popper"
    @change="handleChange"
    @clear="handleClear"
    @visible-change="handleVisibleChange"
  >
    <ElOption v-if="!multiple" :label="emptyText" :value="NULL_VALUE" />
    <ElOption v-for="user in mergedOptions" :key="user.id" :label="compactUserLabel(user)" :value="user.id">
      <div class="user-option-row">
        <span class="user-option-avatar">{{ avatarText(user) }}</span>
        <span class="user-option-main">
          <strong>{{ user.display_name }}</strong>
          <small>{{ user.username }}<template v-if="user.email"> · {{ user.email }}</template></small>
        </span>
        <span v-if="user.dept || user.group_name" class="user-option-meta">{{ user.dept || user.group_name }}</span>
      </div>
    </ElOption>
  </ElSelect>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElOption, ElSelect } from 'element-plus'
import { listUserOptions, type UserOption } from '../api/users'

const NULL_VALUE = '__none__'

const props = withDefaults(defineProps<{
  modelValue: number | number[] | null
  multiple?: boolean
  placeholder?: string
  emptyText?: string
  limit?: number
  excludeIds?: number[]
  disabled?: boolean
}>(), {
  multiple: false,
  placeholder: '按姓名、账号、邮箱搜索',
  emptyText: '未指定',
  limit: 30,
  excludeIds: () => [],
  disabled: false
})

const emit = defineEmits<{
  (event: 'update:modelValue', value: number | number[] | null): void
  (event: 'selected', value: UserOption | UserOption[] | null): void
}>()

const keyword = ref('')
const loading = ref(false)
const options = ref<UserOption[]>([])
const selectedCache = ref<UserOption[]>([])
let searchTimer: number | null = null
let requestSeq = 0

const selectedIds = computed(() => {
  if (props.multiple) return Array.isArray(props.modelValue) ? props.modelValue.map(Number).filter(Boolean) : []
  return props.modelValue ? [Number(props.modelValue)] : []
})

const selectValue = computed(() => {
  if (props.multiple) return selectedIds.value
  return selectedIds.value[0] || NULL_VALUE
})

const mergedOptions = computed(() => {
  // 已选缓存优先合并，保证编辑页回显值即使不在当前搜索结果中也能显示。
  const excluded = new Set(props.excludeIds || [])
  const map = new Map<number, UserOption>()
  for (const user of selectedCache.value) map.set(user.id, user)
  for (const user of options.value) {
    if (!excluded.has(user.id) || selectedIds.value.includes(user.id)) map.set(user.id, user)
  }
  return Array.from(map.values())
})

const selectedUsers = computed(() => {
  const map = new Map(mergedOptions.value.map((user) => [user.id, user]))
  return selectedIds.value.map((id) => map.get(id)).filter((user): user is UserOption => Boolean(user))
})

function compactUserLabel(user: UserOption) {
  const meta = user.dept || user.group_name || user.username
  return `${user.display_name}（${meta}）`
}

function avatarText(user: UserOption) {
  return (user.display_name || user.username || '?').slice(0, 1).toUpperCase()
}

function remoteSearch(query: string) {
  keyword.value = query
  if (searchTimer) window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    void fetchOptions(query)
  }, 220)
}

async function fetchOptions(query = keyword.value) {
  const seq = ++requestSeq
  loading.value = true
  try {
    const users = await listUserOptions({ q: query, ids: selectedIds.value, limit: props.limit })
    if (seq !== requestSeq) return
    options.value = users
    syncSelectedCache(options.value)
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

async function fetchSelectedUsers() {
  if (!selectedIds.value.length) {
    selectedCache.value = []
    emitSelected()
    return
  }
  const users = await listUserOptions({ ids: selectedIds.value, limit: Math.max(props.limit, selectedIds.value.length) })
  syncSelectedCache(users)
  emitSelected()
}

function syncSelectedCache(users: UserOption[]) {
  const map = new Map<number, UserOption>()
  for (const user of selectedCache.value) map.set(user.id, user)
  for (const user of users) map.set(user.id, user)
  selectedCache.value = selectedIds.value.map((id) => map.get(id)).filter((user): user is UserOption => Boolean(user))
}

function handleChange(value: number | string | Array<number | string>) {
  if (props.multiple) {
    const values = Array.isArray(value) ? value.map(Number).filter(Boolean) : []
    emit('update:modelValue', values)
    emit('selected', mergedOptions.value.filter((user) => values.includes(user.id)))
    return
  }
  const nextValue = value === NULL_VALUE ? null : Number(value) || null
  emit('update:modelValue', nextValue)
  emit('selected', mergedOptions.value.find((user) => user.id === nextValue) || null)
}

function handleClear() {
  emit('update:modelValue', props.multiple ? [] : null)
  emit('selected', props.multiple ? [] : null)
}

function handleVisibleChange(open: boolean) {
  if (open && !options.value.length) void fetchOptions()
}

function emitSelected() {
  emit('selected', props.multiple ? selectedUsers.value : selectedUsers.value[0] || null)
}

watch(() => selectedIds.value.join(','), () => {
  void fetchSelectedUsers()
})

watch(() => (props.excludeIds || []).join(','), () => {
  void fetchOptions()
})

onMounted(() => {
  void fetchOptions()
  void fetchSelectedUsers()
})

onBeforeUnmount(() => {
  if (searchTimer) window.clearTimeout(searchTimer)
})
</script>
