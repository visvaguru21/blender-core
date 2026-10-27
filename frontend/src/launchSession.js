export function consumeLaunchToken(location = window.location, history = window.history, storage = window.localStorage) {
  const fragment = new URLSearchParams(location.hash.slice(1))
  const token = fragment.get('access_token')
  if (token) {
    storage.setItem('blender_core_token', token)
    fragment.delete('access_token')
    const remainder = fragment.toString()
    history.replaceState(null, '', location.pathname + location.search + (remainder ? `#${remainder}` : ''))
  }
  return storage.getItem('blender_core_token') || ''
}
