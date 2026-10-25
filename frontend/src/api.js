export function apiFetch(url, options = {}) {
  const token = window.localStorage.getItem('blender_core_token') || ''
  const headers = new Headers(options.headers || {})
  if (token) {
    headers.set('X-Blender-Core-Token', token)
  }
  return fetch(url, { ...options, headers })
}
