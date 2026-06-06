export interface ListQueryPayload<TFilters extends Record<string, unknown>> {
  page: number
  page_size: number
  filters: TFilters
  sort?: Record<string, unknown>
}

interface CachedListQuery<TFilters extends Record<string, unknown>> {
  version?: number
  filters?: Partial<TFilters>
  page?: number
  page_size?: number
}

const CACHE_PREFIX = 'beo:list-query'
const LIST_QUERY_CACHE_VERSION = 2

function cacheKey(moduleKey: string, userId?: number | string | null) {
  return `${CACHE_PREFIX}:${userId || 'anonymous'}:${moduleKey}`
}

export function loadListQueryCache<TFilters extends Record<string, unknown>>(
  moduleKey: string,
  defaultFilters: TFilters,
  defaultPageSize = 10,
  userId?: number | string | null
) {
  // 列表查询缓存只保存在浏览器本地，避免刷新后丢失用户刚配置好的筛选条件。
  const fallback = { filters: { ...defaultFilters }, page: 1, page_size: defaultPageSize }
  try {
    const raw = localStorage.getItem(cacheKey(moduleKey, userId))
    if (!raw) return fallback
    const parsed = JSON.parse(raw) as CachedListQuery<TFilters>
    const cachedFilters = Object.fromEntries(
      Object.entries(parsed.filters || {}).filter(([key]) => Object.prototype.hasOwnProperty.call(defaultFilters, key))
    ) as Partial<TFilters>
    return {
      // 只恢复当前模块声明过的字段，避免旧版本缓存里的废弃条件继续提交到新接口。
      filters: { ...defaultFilters, ...cachedFilters },
      // 查询缓存版本变化时重置分页，确保“默认每页 10 条”不会被旧缓存里的 20/50 覆盖。
      page: parsed.version === LIST_QUERY_CACHE_VERSION ? Math.max(Number(parsed.page || 1), 1) : 1,
      page_size: parsed.version === LIST_QUERY_CACHE_VERSION ? Math.min(Math.max(Number(parsed.page_size || defaultPageSize), 1), 100) : defaultPageSize
    }
  } catch {
    return fallback
  }
}

export function saveListQueryCache<TFilters extends Record<string, unknown>>(
  moduleKey: string,
  filters: TFilters,
  page: number,
  pageSize: number,
  userId?: number | string | null
) {
  try {
    localStorage.setItem(cacheKey(moduleKey, userId), JSON.stringify({ version: LIST_QUERY_CACHE_VERSION, filters, page, page_size: pageSize }))
  } catch {
    // localStorage 被禁用时不影响主流程，最多只是刷新后不记住查询条件。
  }
}

export function buildListPayload<TFilters extends Record<string, unknown>>(
  filters: TFilters,
  page: number,
  pageSize: number
): ListQueryPayload<TFilters> {
  return { filters: { ...filters }, page, page_size: pageSize }
}
