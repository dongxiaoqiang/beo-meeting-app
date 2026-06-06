// 应用版本信息集中维护，Layout 页脚和后续部署检查都从这里读取。
export const appVersion = import.meta.env.VITE_APP_VERSION || '0.1.0'
export const releaseTime = import.meta.env.VITE_RELEASE_TIME || '2026-06-07'
export const poweredBy = 'Powered by CPSC I/DA'
