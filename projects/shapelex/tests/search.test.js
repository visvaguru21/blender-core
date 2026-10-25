import test from 'node:test'
import assert from 'node:assert/strict'
import { searchScore } from '../search.js'
import { readFile } from 'node:fs/promises'

const catalogue = JSON.parse(await readFile(new URL('../public/data/catalogue.json', import.meta.url), 'utf8'))
const find = id => catalogue.entries.find(entry => entry.id === id)
const results = query => catalogue.entries.map((entry, index) => ({ entry, score: searchScore(entry, query), index })).filter(item => item.score).sort((a, b) => b.score - a.score || a.index - b.index).map(item => item.entry.id)

test('common mishearing basil finds both Bevel and Bezel at the top', () => {
  assert.deepEqual(results('basil').slice(0, 2), ['bevel', 'bezel'])
})

test('software phrase maps to tool-neutral Face offset', () => {
  assert.equal(results('press pull')[0], 'face-offset')
})

test('software command maps to tool-neutral Thicken', () => {
  assert.equal(results('solidify')[0], 'thicken')
})

test('canonical accents and punctuation normalize', () => {
  assert.ok(searchScore(find('bezier-curve'), 'bezier curve') > 0)
})

test('typo-tolerant search finds a canonical name', () => {
  assert.ok(results('counterbore')[0] === 'counterbore')
  assert.ok(results('counterbour').includes('counterbore'))
})

test('plan synonym searches rank their intended standard terms', () => {
  const expected = new Map([
    ['rounded edge', 'fillet'], ['slanted edge', 'chamfer'],
    ['pill shape', 'stadium'], ['screw head flush cone', 'countersink'],
    ['stepped hole', 'counterbore'], ['raised text', 'emboss'],
    ['hollow out', 'shell'], ['taper for mould', 'draft-angle'],
    ['s curve edge', 'ogee'], ['rim around screen', 'bezel'],
    ['cone gear', 'bevel-gear'], ['allen', 'hex-socket-drive'],
    ['skirting', 'baseboard'], ['rebate', 'rabbet'],
    ['soccer ball', 'truncated-icosahedron'], ['cooling tower', 'hyperboloid'],
  ])
  for (const [query, id] of expected) assert.equal(results(query)[0], id, query)
  assert.deepEqual(results('pill shape').slice(0, 2), ['stadium', 'capsule'])
  assert.deepEqual(results('stepped hole').slice(0, 2), ['counterbore', 'stepped-hole'])
})

test('all twenty implementation-plan search queries keep their required top results', () => {
  const cases = [
    ['basil', ['bevel', 'bezel']],
    ['bezle', ['bezel']],
    ['press pull', ['face-offset']],
    ['solidify', ['thicken']],
    ['rounded edge', ['fillet']],
    ['slanted edge', ['chamfer']],
    ['pill shape', ['stadium', 'capsule']],
    ['screw head flush cone', ['countersink']],
    ['stepped hole', ['counterbore', 'stepped-hole']],
    ['raised text', ['emboss']],
    ['hollow out', ['shell']],
    ['taper for mould', ['draft-angle']],
    ['s curve edge', ['ogee']],
    ['rim around screen', ['bezel']],
    ['cone gear', ['bevel-gear']],
    ['allen', ['hex-socket-drive', 'socket-head-cap-screw']],
    ['skirting', ['baseboard']],
    ['rebate', ['rabbet']],
    ['soccer ball', ['truncated-icosahedron']],
    ['cooling tower', ['hyperboloid']],
  ]
  for (const [query, expected] of cases) {
    assert.deepEqual(results(query).slice(0, expected.length), expected, query)
  }
})

test('search regressions cover at least three canonical terms and one alias in every category', () => {
  const categories = new Map()
  for (const entry of catalogue.entries) {
    if (!categories.has(entry.category)) categories.set(entry.category, [])
    categories.get(entry.category).push(entry)
  }
  assert.equal(categories.size, catalogue.categories.length)

  for (const [category, entries] of categories) {
    assert.ok(entries.length >= 3, `${category} needs at least three regression terms`)
    const cases = entries.slice(0, 3).map(entry => [entry.name, entry.id])
    const aliasEntry = entries.find(entry =>
      [...(entry.aliases || []), ...(entry.hiddenAliases || []), ...(entry.misspellings || [])]
        .some(alias => alias.length >= 4 || alias.includes(' ')))
    assert.ok(aliasEntry, `${category} needs an alias regression term`)
    const alias = [...(aliasEntry.aliases || []), ...(aliasEntry.hiddenAliases || []), ...(aliasEntry.misspellings || [])]
      .find(value => value.length >= 4 || value.includes(' '))
    cases.push([alias, aliasEntry.id])

    for (const [query, expectedId] of cases) {
      assert.equal(results(query)[0], expectedId, `${category}: ${query}`)
    }
  }
})

test('locking alternate names resolve to their canonical mechanisms',()=>{
  for(const [query,id] of [['quarter turn panel fastener','quarter-turn-fastener'],['over-centre latch','over-center-latch'],['ball locking pin','ball-lock-pin'],['side squeeze buckle','side-release-buckle'],['bayonet twist coupling','bayonet-coupling']])assert.equal(results(query)[0],id,query)
})
