// One persistent renderer; all text uses bundled fonts, never host fonts.
import { createInterface } from 'node:readline'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { Resvg } from '@resvg/resvg-js'

const files = [
  'Inter-Regular.ttf', 'Inter-SemiBold.ttf', 'Inter-Bold.ttf', 'Inter-Italic.ttf',
  'JetBrainsMono-Regular.ttf', 'JetBrainsMono-Bold.ttf', 'NotoSansSymbols.ttf', 'NotoSansSymbols2-Regular.ttf', 'NotoSansMath-Regular.ttf',
].map(name => fileURLToPath(new URL(`./fonts/${name}`, import.meta.url)))

for await (const input of createInterface({ input: process.stdin, crlfDelay: Infinity })) {
  try {
    const { svg, content } = JSON.parse(input)
    const renderer = new Resvg(content ?? readFileSync(svg), {
      background: '#fff',
      font: { fontFiles: files, loadSystemFonts: false, defaultFontFamily: 'Inter',
        sansSerifFamily: 'Inter', monospaceFamily: 'JetBrains Mono' },
      fitTo: { mode: 'width', value: 1600 },
    })
    const png = renderer.render()
    if (png.width !== 1600 || png.height !== 1200) throw new Error('Unexpected plate size')
    process.stdout.write(`${JSON.stringify({ png: png.asPng().toString('base64') })}\n`)
  } catch (error) {
    process.stdout.write(`${JSON.stringify({ error: error.message })}\n`)
  }
}
