import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const reportPath = process.argv[2]
assert.ok(reportPath, 'pass the Lighthouse JSON report path')
const report = JSON.parse(await readFile(reportPath, 'utf8'))
for (const category of ['performance', 'accessibility', 'best-practices', 'seo']) {
  const score = report.categories?.[category]?.score
  assert.equal(typeof score, 'number', `missing Lighthouse ${category} score`)
  assert.ok(score >= 0.9, `Lighthouse ${category} score is ${(score * 100).toFixed(0)}; required 90`)
}
console.log('Lighthouse gates passed:', Object.entries(report.categories)
  .filter(([name]) => ['performance', 'accessibility', 'best-practices', 'seo'].includes(name))
  .map(([name, category]) => `${name} ${Math.round(category.score * 100)}`).join(', '))
