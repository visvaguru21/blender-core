import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import vm from 'node:vm'

const catalogue = JSON.parse(await readFile(new URL('../public/data/catalogue.json', import.meta.url), 'utf8'))
const workerSource = await readFile(new URL('../service-worker.js', import.meta.url), 'utf8')

function createWorkerHarness() {
  const handlers = new Map()
  const stored = new Map()
  let online = true
  let activeRequests = 0
  let maxActiveRequests = 0
  const keyFor = value => typeof value === 'string' ? value : value.url
  const responseFor = async request => {
    activeRequests += 1
    maxActiveRequests = Math.max(maxActiveRequests, activeRequests)
    await new Promise(resolve => setTimeout(resolve, 0))
    try {
      const url = new URL(keyFor(request))
      if (!online) throw new Error('offline')
      if (url.pathname.endsWith('/data/catalogue.json')) {
        return new Response(JSON.stringify(catalogue), { headers: { 'content-type': 'application/json' } })
      }
      if (url.pathname.endsWith('/index.html')) return new Response('offline shell')
      return new Response('cached asset')
    } finally {
      activeRequests -= 1
    }
  }
  const cache = {
    async addAll(urls) {
      await Promise.all(urls.map(async url => this.put(url, await responseFor(url))))
    },
    async match(value) {
      const response = stored.get(keyFor(value))
      return response?.clone()
    },
    async put(value, response) {
      stored.set(keyFor(value), response.clone())
    },
  }
  const self = {
    location: { href: 'http://127.0.0.1:4173/service-worker.js', origin: 'http://127.0.0.1:4173' },
    clients: { claim: async () => {} },
    addEventListener: (name, handler) => handlers.set(name, handler),
    skipWaiting: async () => {},
  }
  const caches = { open: async () => cache, keys: async () => [], delete: async () => true }
  vm.runInNewContext(workerSource, { self, caches, fetch: responseFor, Request, Response, URL })
  return {
    handlers,
    stored,
    get maxActiveRequests() { return maxActiveRequests },
    setOnline(value) { online = value },
  }
}

test('PWA install caches the shell, catalogue, and every catalogue plate', async () => {
  const worker = createWorkerHarness()
  let installTask
  worker.handlers.get('install')({ waitUntil: task => { installTask = task } })
  await installTask
  assert.ok(worker.stored.has('http://127.0.0.1:4173/index.html'))
  assert.ok(worker.stored.has('http://127.0.0.1:4173/data/catalogue.json'))
  for (const entry of catalogue.entries) {
    assert.ok(worker.stored.has(`http://127.0.0.1:4173/plates/${encodeURIComponent(entry.id)}.svg`), entry.id)
    assert.ok(worker.stored.has(`http://127.0.0.1:4173/cards/${encodeURIComponent(entry.id)}.webp`), entry.id)
    assert.ok(worker.stored.has(`http://127.0.0.1:4173/thumbs/${encodeURIComponent(entry.id)}.webp`), entry.id)
  }
  assert.ok(worker.maxActiveRequests > 1)
  assert.ok(worker.maxActiveRequests <= 12, `cache installer made ${worker.maxActiveRequests} simultaneous fetches`)
})

test('offline navigation falls back to the cached application shell', async () => {
  const worker = createWorkerHarness()
  let installTask
  worker.handlers.get('install')({ waitUntil: task => { installTask = task } })
  await installTask
  worker.setOnline(false)

  let responseTask
  worker.handlers.get('fetch')({
    request: { url: 'http://127.0.0.1:4173/i/bevel', method: 'GET', mode: 'navigate' },
    respondWith: task => { responseTask = task },
  })
  assert.equal(await (await responseTask).text(), 'offline shell')
})

test('local review data and no-store requests always bypass the offline cache', () => {
  const worker = createWorkerHarness()
  for (const request of [
    { url: 'http://127.0.0.1:4173/api/review', method: 'GET' },
    { url: 'http://127.0.0.1:4173/data/catalogue.json', method: 'GET', cache: 'no-store' },
  ]) {
    let intercepted = false
    worker.handlers.get('fetch')({ request, respondWith: () => { intercepted = true } })
    assert.equal(intercepted, false, request.url)
  }
  assert.equal(worker.stored.size, 0)
})
