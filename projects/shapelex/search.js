export function normalize(value) {
  return value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()
}

function distance(a, b) {
  if (!a || !b || Math.abs(a.length - b.length) > 3) return 99
  let previous = Array.from({ length: b.length + 1 }, (_, i) => i)
  for (let i = 1; i <= a.length; i++) {
    const row = [i]
    for (let j = 1; j <= b.length; j++) row[j] = Math.min(row[j - 1] + 1, previous[j] + 1, previous[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1))
    previous = row
  }
  return previous[b.length]
}

export function searchScore(entry, query) {
  const normalizedQuery = normalize(query)
  if (!normalizedQuery) return 0
  const fields = [entry.name, ...(entry.aliases || []), ...(entry.hiddenAliases || []), ...(entry.misspellings || [])].map(normalize)
  const tags = (entry.tags || []).map(normalize)
  const priorityTags = (entry.priorityTags || []).map(normalize)
  if (priorityTags.includes(normalizedQuery)) return 1200
  if (fields.includes(normalizedQuery)) return 1000
  if (fields.some(field => field.startsWith(normalizedQuery))) return 800
  if (fields.some(field => field.includes(normalizedQuery))) return 620
  if (tags.includes(normalizedQuery)) return 750
  if (tags.some(field => field.startsWith(normalizedQuery))) return 700
  const queryWords = normalizedQuery.split(' ')
  let best = 0
  for (const field of fields) {
    const words = field.split(' ')
    const hits = queryWords.map(queryWord => Math.max(...words.map(word => {
      const editDistance = distance(queryWord, word)
      return editDistance === 0 ? 30 : editDistance === 1 ? 20 : editDistance === 2 ? 10 : 0
    })))
    const phrase = queryWords.length > 1 && field.includes(queryWords.join(' '))
    if (hits.every(Boolean)) best = Math.max(best, (phrase ? 500 : 250) + hits.reduce((sum, hit) => sum + hit, 0))
  }
  return best
}
