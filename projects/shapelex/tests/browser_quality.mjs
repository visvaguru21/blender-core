import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { chromium } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const { readFile } = await import('node:fs/promises')
const expectedCatalogue = JSON.parse(await readFile(new URL('../public/data/catalogue.json', import.meta.url), 'utf8'))
const baseUrl = process.env.SHAPELEX_URL || 'http://127.0.0.1:4173/'
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}),
})
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  deviceScaleFactor: 1,
  permissions: ['clipboard-read', 'clipboard-write'],
  serviceWorkers: 'block',
})
const page = await context.newPage()
const screenshotHash = bytes => createHash('sha256').update(bytes).digest('hex')
const pageErrors = []
const failedRequests = []
page.on('requestfailed', request => failedRequests.push({url:request.url(),error:request.failure()?.errorText}))
const settlePlateImages = async () => {
  await page.evaluate(async () => {
    await document.fonts.ready
    const images = [...document.querySelectorAll('img')]
    // Full-page capture includes initially off-screen, lazy card images.
    for (const image of images) image.loading = 'eager'
    // Switching lazy images to eager can invalidate an in-flight decode.
    // First observe loaded pixels, then decode the stable image sources.
  })
  await page.waitForFunction(() => [...document.images].every(image => image.complete && image.naturalWidth > 0))
  await page.evaluate(async () => {
    await Promise.all([...document.images].map(image => image.decode()))
  })
}
let catalogueEncoding = ''
page.on('pageerror', error => pageErrors.push(error.message))
page.on('response', response => {
  if (response.url().endsWith('/data/catalogue.json')) catalogueEncoding = response.headers()['content-encoding'] || ''
})

try {
  await page.goto(baseUrl, { waitUntil: 'networkidle' })
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await page.reload({ waitUntil: 'networkidle' })
  await page.getByRole('searchbox', { name: 'Search names, aliases, and misspellings' }).waitFor()
  await page.getByRole('heading', { name: /Find the word/ }).waitFor()
  assert.equal(await page.locator('#result-count').innerText(), `${expectedCatalogue.entries.length} terms`)
  if (process.env.SHAPELEX_EXPECT_GZIP !== 'false') {
    assert.equal(catalogueEncoding, 'gzip', 'large catalogue request should use its precompressed transfer')
  }

  await settlePlateImages()
  const firstScreenshot = await page.screenshot({ animations: 'disabled', fullPage: true })
  await page.reload({ waitUntil: 'networkidle' })
  await settlePlateImages()
  const secondScreenshot = await page.screenshot({ animations: 'disabled', fullPage: true })
  assert.equal(screenshotHash(secondScreenshot), screenshotHash(firstScreenshot), 'home screenshot changed after a clean reload')

  const search = page.getByRole('searchbox', { name: 'Search names, aliases, and misspellings' })
  await search.fill('basil')
  await page.getByRole('button', { name: 'Copy Bevel' }).first().waitFor()
  await page.getByRole('button', { name: 'Copy Bezel' }).first().waitFor()
  assert.ok(await page.locator('#catalogue-grid [role="listitem"]').count() >= 2)
  const topAliasMatches = await page.locator('#catalogue-grid .term-card').evaluateAll(cards => cards.slice(0, 2).map(card => card.querySelector('.name-copy').textContent))
  assert.deepEqual(topAliasMatches, ['Bevel', 'Bezel'])
  await page.getByRole('button', { name: 'Copy Bevel' }).first().press('c')
  await page.waitForFunction(async () => (await navigator.clipboard.readText()) === 'Bevel')
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), 'Bevel')

  const categories = await page.locator('#category-nav .category-item').evaluateAll(buttons => buttons.map(button => ({
    id: button.dataset.category,
    name: button.querySelector('.category-name').textContent,
    count: button.querySelector('.category-total').textContent,
  })))
  assert.equal(categories.length, expectedCatalogue.categories.length)
  for (const category of categories) {
    await page.goto(new URL(`/c/${category.id}`, baseUrl).toString(), { waitUntil: 'domcontentloaded' })
    await page.getByRole('heading', { name: category.name, exact: true }).waitFor()
    assert.match(await page.locator('#result-count').innerText(), new RegExp(`^${category.count} terms$`))
    const categoryAxe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
    const seriousCategoryViolations = categoryAxe.violations.filter(item => ['serious', 'critical'].includes(item.impact))
    assert.deepEqual(seriousCategoryViolations, [], `${category.name} category has serious accessibility violations`)
  }

  await page.goto(new URL('/i/bezel', baseUrl).toString(), { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: 'Bezel' }).waitFor()
  const detailAxe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  const seriousDetailViolations = detailAxe.violations.filter(item => ['serious', 'critical'].includes(item.impact))
  assert.deepEqual(seriousDetailViolations, [], 'detail route has serious accessibility violations')
  await page.getByRole('button', { name: 'Close details' }).click()
  await page.goto(new URL('/i/helicoid', baseUrl).toString(), { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: 'Helicoid', exact: true }).waitFor()
  const surfaceNote = page.locator('.geometry-note')
  await surfaceNote.getByText('Measured CAD surface available').waitFor()
  assert.match(await surfaceNote.innerText(), /open surface geometry.*bounds and surface area were checked independently/i)
  assert.match(await surfaceNote.innerText(), /\d+\.\d+ mm²/)
  assert.equal(await surfaceNote.getByRole('link', { name: 'Download STL' }).getAttribute('download'), 'helicoid.stl')
  const surfaceAxe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  assert.deepEqual(surfaceAxe.violations.filter(item => ['serious', 'critical'].includes(item.impact)), [], 'open-surface detail route has serious accessibility violations')
  await page.getByRole('button', { name: 'Close details' }).click()
  await page.locator('#theme-button').click()
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark')
  await page.goto(new URL('/i/bezel', baseUrl).toString(), { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: 'Bezel', exact: true }).waitFor()
  await page.reload({ waitUntil: 'networkidle' })
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark', 'theme should persist across reload')
  const darkDetailAxe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  const seriousDarkDetailViolations = darkDetailAxe.violations.filter(item => ['serious', 'critical'].includes(item.impact))
  assert.deepEqual(seriousDarkDetailViolations, [], 'dark Bezel detail has serious accessibility violations')

  assert.deepEqual(pageErrors, [], 'browser reported uncaught page errors')
  const checks = ['home', ...(process.env.SHAPELEX_EXPECT_GZIP === 'false' ? [] : ['gzip']), 'alias ranking and clipboard', 'all configured categories', 'Bezel and open-surface details', 'theme persistence']
  console.log(`Browser quality checks passed: ${checks.join(', ')}.`)
} catch (error) {
  console.error('Failed requests:',JSON.stringify(failedRequests))
  console.error('Undecoded images:',JSON.stringify(await page.locator('img').evaluateAll(images=>images.filter(image=>!image.complete||!image.naturalWidth).map(image=>({src:image.src,complete:image.complete,width:image.naturalWidth})))))
  await page.screenshot({ path: '/tmp/shapelex-browser-failure.png', fullPage: true }).catch(() => {})
  throw error
} finally {
  await context.close().catch(() => {})
  await browser.close()
}
