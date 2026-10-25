const CACHE = 'shapelex-static-v133-locking-plate-layout'
const BASE = new URL('.', self.location.href)
const local = path => new URL(path, BASE).href
const SHELL = ['.', 'index.html', 'styles.css?v=43', 'app.js?v=43', 'search.js', 'manifest.webmanifest', 'icon.svg', 'data/catalogue.json'].map(local)
const MAX_CACHE_REQUESTS = 12
async function cacheFiles(cache, urls) {
  const unique = [...new Set(urls)]
  let next = 0
  const worker = async () => {
    while (next < unique.length) {
      const url = unique[next++]
      if (await cache.match(url)) continue
      const response = await fetch(new Request(url, { cache: 'reload' }))
      if (!response.ok) throw new Error(`Could not cache ${url}: ${response.status}`)
      await cache.put(url, response)
    }
  }
  await Promise.all(Array.from({ length: Math.min(MAX_CACHE_REQUESTS, unique.length) }, worker))
}
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE)
    await cache.addAll(SHELL)
    const catalogue = await fetch(local('data/catalogue.json')).then(response => response.json())
    await cacheFiles(cache, catalogue.entries.flatMap(entry => [local(`plates/${encodeURIComponent(entry.id)}.svg`), local(`cards/${encodeURIComponent(entry.id)}.webp`), local(`thumbs/${encodeURIComponent(entry.id)}.webp`)]))
    await self.skipWaiting()
  })())
})
self.addEventListener('activate', event => event.waitUntil((async () => {
  for (const key of await caches.keys()) if (key.startsWith('shapelex-') && key !== CACHE) await caches.delete(key)
  await self.clients.claim()
})()))
self.addEventListener('fetch', event => {
  const request = event.request
  const url = new URL(request.url)
  if (request.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/') || request.cache === 'no-store') return
  event.respondWith((async () => {
    const cache = await caches.open(CACHE)
    const cached = await cache.match(request)
    if (url.href === local('data/catalogue.json')) {
      try {
        const response = await fetch(request)
        if (response.ok) { await cache.put(request, response.clone()); return response }
      } catch {}
      if (cached) return cached
    }
    if (cached) return cached
    try {
      const response = await fetch(request)
      if (response.ok) cache.put(request, response.clone())
      if (request.mode === 'navigate' && !response.ok) return await cache.match(local('index.html')) || response
      return response
    } catch {
      if (request.mode === 'navigate') return await cache.match(local('index.html')) || Response.error()
      return cached || Response.error()
    }
  })())
})
self.addEventListener('message', event => {
  if (event.data?.type !== 'CACHE_ALL') return
  event.waitUntil((async () => {
    try {
      const cache = await caches.open(CACHE)
      const catalogue = await cache.match(local('data/catalogue.json')).then(response => response.json())
      await cacheFiles(cache, catalogue.entries.flatMap(entry => [local(`plates/${encodeURIComponent(entry.id)}.svg`), local(`cards/${encodeURIComponent(entry.id)}.webp`), local(`thumbs/${encodeURIComponent(entry.id)}.webp`)]))
      event.ports[0]?.postMessage({ ok: true })
    } catch { event.ports[0]?.postMessage({ ok: false }) }
  })())
})
