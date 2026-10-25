import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { writeFile } from 'node:fs/promises'
import { chromium } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const { readFile } = await import('node:fs/promises')
const expectedCatalogue = JSON.parse(await readFile(new URL('../public/data/catalogue.json', import.meta.url), 'utf8'))
const baseUrl = process.env.SHAPELEX_URL || 'http://127.0.0.1:4173/'
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}),
})
const pageErrors = []
const axeTags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']
const screenshotDiffScript = fileURLToPath(new URL('./assert_screenshot_diff.py', import.meta.url))

async function checkRoute(path, readySelector, label, axeScope, verify) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, serviceWorkers: 'block' })
  const page = await context.newPage()
  page.on('pageerror', error => pageErrors.push(error.message))
  try {
    await page.goto(new URL(path, baseUrl).toString(), { waitUntil: 'networkidle' })
    await page.locator(readySelector).waitFor({ state: 'attached' })
    const settleVisuals = () => page.evaluate(async () => {
      await document.fonts.ready
      const readyImages = [...document.images].filter(image => image.complete || image.loading !== 'lazy')
      await Promise.all(readyImages.map(image => image.decode().catch(() => {})))
    })
    await settleVisuals()
    console.log(`Loaded route: ${label}`)
    await verify?.(page)
    const first = await page.screenshot({ animations: 'disabled' })
    console.log(`Captured first screenshot: ${label}`)
    await page.reload({ waitUntil: 'networkidle' })
    await page.locator(readySelector).waitFor({ state: 'attached' })
    await settleVisuals()
    const second = await page.screenshot({ animations: 'disabled' })
    console.log(`Captured reload screenshot: ${label}`)
    const firstPath = `/tmp/shapelex-${label}-first.png`
    const reloadPath = `/tmp/shapelex-${label}-reload.png`
    await Promise.all([writeFile(firstPath, first), writeFile(reloadPath, second)])
    try {
      const comparison = execFileSync('python3', [screenshotDiffScript, firstPath, reloadPath], { encoding: 'utf8' })
      console.log(`Screenshot diff: ${label}: ${comparison.trim()}`)
    } catch (error) {
      assert.fail(`${label} screenshot drift exceeded the 0.5% plan threshold: ${error.stdout?.toString().trim() || error.message}`)
    }
    if (axeScope !== false) {
      let axe = new AxeBuilder({ page }).withTags(axeTags)
      if (axeScope) axe = axe.include(axeScope)
      const report = await axe.analyze()
      assert.deepEqual(report.violations.filter(item => ['serious', 'critical'].includes(item.impact)), [], `${label} has serious accessibility violations`)
    }
    console.log(`Passed route: ${label}`)
  } catch (error) {
    await page.screenshot({ path: `/tmp/shapelex-${label.replaceAll(/[^a-z0-9]+/gi, '-')}-failure.png` }).catch(() => {})
    throw error
  } finally {
    await context.close()
  }
}

try {
  await checkRoute('/compare?ids=bevel,bezel', '#route-panel .compare-card:nth-child(2)', 'comparison', false, async page => {
    assert.equal(await page.locator('#route-panel .compare-card').count(), 2)
    assert.ok(await page.locator('#route-panel').innerText().then(text => text.includes('Bevel') && text.includes('Bezel')))
    assert.ok(await page.locator('#route-panel [data-compare-id]').count() > 0, 'comparison picker should expose selectable related terms')
    assert.ok(await page.locator('#route-panel [data-compare-id]').evaluateAll(inputs => inputs.every(input => input.labels?.length > 0)), 'comparison picker checkboxes should have associated labels')
  })

  await checkRoute('/az', '#route-panel .az-group:nth-child(24)', 'A–Z', '#route-panel .route-heading, #route-panel .letter-jump, #route-panel .az-group:first-of-type', async page => {
    assert.equal(await page.locator('#route-panel .az-group').count(), 24)
    assert.match(await page.locator('#route-panel .route-heading').innerText(), new RegExp(`Browse all ${expectedCatalogue.entries.length} catalogue names`))
  })

  const favoritesContext = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, serviceWorkers: 'block' })
  const favoritesPage = await favoritesContext.newPage()
  favoritesPage.on('pageerror', error => pageErrors.push(error.message))
  await favoritesPage.goto(new URL('/', baseUrl).toString(), { waitUntil: 'networkidle' })
  await favoritesPage.evaluate(() => { localStorage.clear(); sessionStorage.clear() })
  await favoritesPage.reload({ waitUntil: 'networkidle' })
  await favoritesPage.getByRole('button', { name: 'Add Bevel to favorites' }).first().click()
  await favoritesPage.goto(new URL('/favorites', baseUrl).toString(), { waitUntil: 'networkidle' })
  await favoritesPage.getByRole('heading', { name: 'Your saved terms' }).waitFor()
  assert.ok(await favoritesPage.locator('#catalogue-grid').innerText().then(text => text.includes('Bevel')))
  const favoritesAxe = await new AxeBuilder({ page: favoritesPage }).withTags(axeTags).analyze()
  assert.deepEqual(favoritesAxe.violations.filter(item => ['serious', 'critical'].includes(item.impact)), [], 'favorites route has serious accessibility violations')
  await favoritesContext.close()
  console.log('Passed route: favorites (add, persist across route navigation, Axe)')

  await checkRoute('/print/edge', '#route-panel h2', 'print', undefined, async page => {
    assert.match(await page.locator('#route-panel').innerText(), /A4 · six plates per page/)
    assert.ok(await page.locator('#route-panel .print-plate').count() > 0)
  })

  await checkRoute('/review', '.review-card:nth-child(1)', 'review', undefined, async page => {
    assert.match(await page.locator('#route-panel').innerText(), /draft entries in this queue/)
    assert.equal(await page.locator('.review-card').count(), 25)
    await page.getByLabel('Review category').selectOption('solid')
    await page.locator('.review-card').first().waitFor({ state: 'attached' })
    assert.ok(await page.locator('.review-card').count() > 0)
    assert.ok(await page.locator('.review-card [data-review-revision]').evaluateAll(buttons => buttons.every(button => /^[a-f0-9]{64}$/.test(button.dataset.reviewRevision))))
    await page.getByLabel('Review category').selectOption('')
    await page.waitForFunction(() => document.querySelectorAll('.review-card').length === 25)
    assert.equal(await page.locator('.review-card').count(), 25)
  })

  assert.deepEqual(pageErrors, [], 'browser reported uncaught page errors')
  console.log('Additional route checks passed: compare, A–Z, favorites, print and local review. Each gets reload screenshot comparison; accessible names are checked directly on the large comparison picker, and other routes use Axe.')
} finally {
  await browser.close()
}
