import assert from 'node:assert/strict'
import { chromium } from '@playwright/test'

const { readFile } = await import('node:fs/promises')
const expectedCatalogue = JSON.parse(await readFile(new URL('../public/data/catalogue.json', import.meta.url), 'utf8'))
const base = process.env.SHAPELEX_URL || 'http://127.0.0.1:4173/'
const browser = await chromium.launch({ headless: true,
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) })
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, serviceWorkers: 'allow' })
const page = await context.newPage()
const pageErrors = []
page.on('pageerror', error => pageErrors.push(error.message))

try {
  await page.goto(base, { waitUntil: 'networkidle' })
  await page.locator('#catalogue-grid .term-card').first().waitFor()
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, undefined, { timeout: 120000 })
  const cached = await page.evaluate(async () => {
    const name = (await caches.keys()).find(name => name.startsWith('shapelex-static-'))
    const cache = await caches.open(name)
    const catalogue = await (await cache.match(new URL('data/catalogue.json', document.baseURI).href)).json()
    const requests = await cache.keys()
    return { count: catalogue.entries.length, paths: requests.map(request => new URL(request.url).pathname) }
  })
  assert.equal(cached.count, expectedCatalogue.entries.length)
  assert.equal(cached.paths.filter(path => path.endsWith('.svg') && path.includes('/plates/')).length, cached.count)
  assert.equal(cached.paths.filter(path => path.endsWith('.webp') && path.includes('/cards/')).length, cached.count)
  assert.equal(cached.paths.filter(path => path.endsWith('.webp') && path.includes('/thumbs/')).length, cached.count)
  assert.ok(cached.paths.every(path => !path.startsWith('/api/')))
  await page.screenshot({ path: '/tmp/shapelex-online-with-raster-cards.png' })

  await context.setOffline(true)
  await page.goto(base, { waitUntil: 'domcontentloaded' })
  await page.waitForFunction(() => [...document.querySelectorAll('.category-collage img')].filter(image => image.getBoundingClientRect().top < innerHeight).every(image => image.complete && image.naturalWidth === 160))
  await page.goto(new URL('/c/section', base).href, { waitUntil: 'domcontentloaded' })
  await page.locator('#catalogue-grid .term-card').first().waitFor()
  await page.waitForFunction(() => [...document.querySelectorAll('#catalogue-grid img')].filter(image => image.getBoundingClientRect().top < innerHeight).every(image => image.complete && image.naturalWidth === 480))
  await page.screenshot({ path: '/tmp/shapelex-offline-section-cards.png' })

  await page.goto(new URL('/i/ellipsoid', base).href, { waitUntil: 'domcontentloaded' })
  await page.locator('.dialog-plate').waitFor()
  await page.waitForFunction(() => { const image = document.querySelector('.dialog-plate'); return image.complete && image.naturalWidth > 0 })
  assert.match(await page.locator('.dialog-info').innerText(), /Ellipsoid/)
  await page.screenshot({ path: '/tmp/shapelex-offline-ellipsoid-detail.png' })

  await page.goto(new URL('/review', base).href, { waitUntil: 'domcontentloaded' })
  await page.getByRole('heading', { name: 'Review queue unavailable' }).waitFor()
  assert.equal(await page.locator('.review-card').count(), 0, 'offline review must not show cached decisions')
  assert.deepEqual(pageErrors, [])
  console.log('Real-browser offline checks passed: all catalogue masters/cards/thumbnails cached, fresh section and ellipsoid routes rendered offline, review data bypassed cache.')
} finally {
  await context.close()
  await browser.close()
}
