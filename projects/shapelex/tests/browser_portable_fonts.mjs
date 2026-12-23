// Standalone SVG must load its fonts without any external resource request.
import assert from 'node:assert/strict'
import { chromium } from '@playwright/test'
import { spawnSync } from 'node:child_process'
const fixture = spawnSync('python3', ['-c', `import sys;sys.path.insert(0,'scripts');from portable_fonts import embed_plate_fonts;print(embed_plate_fonts('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="100"><style>text{font-family:"JetBrains Mono","Noto Sans Symbols";font-size:22px;font-weight:700}</style><text id="measurement" x="10" y="50">⌴11</text></svg>'))`], { encoding: 'utf8' })
assert.equal(fixture.status, 0, fixture.stderr)
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage()
  const external = []
  await page.route('**/*', route => { external.push(route.request().url()); return route.abort() })
  // Unique CSS aliases ensure installed host fonts cannot satisfy this test.
  const svg = fixture.stdout.replaceAll('JetBrains Mono', 'ShapeLexPortableMono').replaceAll('Noto Sans Symbols', 'ShapeLexPortableSymbols')
  await page.setContent(svg)
  await page.evaluate(() => document.fonts.ready)
  const result = await page.evaluate(() => ({
    width: document.querySelector('#measurement').getComputedTextLength(),
    loaded: [...document.fonts].filter(font => font.status === 'loaded').map(font => font.family),
  }))
  assert.ok(result.loaded.includes('ShapeLexPortableMono'))
  assert.ok(result.loaded.includes('ShapeLexPortableSymbols'))
  const metrics = spawnSync('python3', ['-c', "import sys;sys.path.insert(0,'scripts');from portable_fonts import fallback_text_width;print(fallback_text_width('⌴11','JetBrainsMono-Bold.ttf',22))"], { encoding: 'utf8' })
  assert.equal(metrics.status, 0, metrics.stderr)
  // Allow up to 0.5 px for integer-pixel glyph advance rounding on Linux FreeType
  // (e.g., 42 vs 42.140625 px); missing fallback fonts differ by multiple pixels.
  assert.ok(Math.abs(result.width - Number(metrics.stdout)) < 0.5, JSON.stringify({ ...result, expected: Number(metrics.stdout) }))
  const documentPixels = await page.locator('svg').screenshot()
  await page.setContent(`<img alt="portable plate" src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}">`)
  await page.locator('img').evaluate(image => image.decode())
  const imagePixels = await page.locator('img').screenshot()
  assert.deepEqual(imagePixels, documentPixels, 'embedded SVG image typography differs from independently loaded SVG document')
  const missingFonts = svg.replace(/@font-face\{[^}]+\}/g, '')
  await page.setContent(`<img alt="negative control" src="data:image/svg+xml;base64,${Buffer.from(missingFonts).toString('base64')}">`)
  await page.locator('img').evaluate(image => image.decode())
  assert.notDeepEqual(await page.locator('img').screenshot(), imagePixels, 'negative control did not expose missing embedded fonts')
  assert.deepEqual(external, [])
  console.log('PASS: standalone SVG loaded embedded engineering-symbol fonts, matched actual advances, and made no external requests.')
} finally { await browser.close() }
