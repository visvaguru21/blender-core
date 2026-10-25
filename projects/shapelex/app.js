import { searchScore } from './search.js'

const state = { entries: [], categories: [], view: 'all', category: '', query: '', sort: 'featured', favorites: new Set(readFavorites()), recent: readRecent(), route: null, reviewOffset: 0, reviewCategory: '', reviewPicture: '', referenceLibrary: { sources: [] }, lockingGroup: '', lockingGroups: [] }
const grid = document.querySelector('#catalogue-grid')
const routePanel = document.querySelector('#route-panel')
const search = document.querySelector('#search')
const dialog = document.querySelector('#entry-dialog')
const toast = document.querySelector('#toast')
let toastTimer
let visibleEntries = []
let virtualColumns = 0
let virtualRowHeight = 0
let virtualOriginY = 0
let virtualStart = -1
let virtualEnd = -1
let virtualScheduled = false

function readFavorites() {
  try { return JSON.parse(localStorage.getItem('shapelex:favorites') || '[]') } catch { return [] }
}
function readRecent() { try { return JSON.parse(localStorage.getItem('shapelex:recent') || '[]') } catch { return [] } }
function belongsToCategory(entry, id) { return entry.category === id || (entry.relatedCategories || []).includes(id) }
function categoryFor(id) { return state.categories.find(category => category.id === id)?.name || id }
function thumbnailUrl(entry) { return `./thumbs/${encodeURIComponent(entry.id)}.webp` }
function cardUrl(entry) { return `./cards/${encodeURIComponent(entry.id)}.webp` }
function plateUrl(entry) { return `./plates/${encodeURIComponent(entry.id)}.svg` }
function navigate(path, replace = false) {
  if (location.pathname + location.search !== path) history[replace ? 'replaceState' : 'pushState']({}, '', path)
  resolveRoute()
}
function resolveRoute() {
  const path = location.pathname.replace(/\/$/, '') || '/'
  const detail = path.match(/^\/i\/([a-z0-9-]+)$/i)
  const category = path.match(/^\/c\/([a-z0-9-]+)$/i)
  const print = path.match(/^\/print\/([a-z0-9-]+)$/i)
  if (detail) { state.route = { type: 'detail', id: decodeURIComponent(detail[1]) }; state.view = 'all'; state.category = '' }
  else if (category) { state.route = null; state.category = decodeURIComponent(category[1]); state.view = 'all' }
  else if (print) { state.route = { type: 'print', category: decodeURIComponent(print[1]) }; state.view = 'all'; state.category = print[1] }
  else if (path === '/compare') { state.route = { type: 'compare', ids: new URLSearchParams(location.search).get('ids')?.split(',').filter(Boolean).slice(0, 4) || [] }; state.view = 'compare'; state.category = '' }
  else if (path === '/review' && ['localhost', '127.0.0.1', '::1'].includes(location.hostname)) { state.route = { type: 'review' }; state.view = 'review'; state.category = '' }
  else if (path === '/az') { state.route = null; state.view = 'az'; state.category = '' }
  else if (path === '/favorites') { state.route = null; state.view = 'favorites'; state.category = '' }
  else { state.route = null; state.view = 'all'; state.category = '' }
  setActiveNav(); render()
  if (state.route?.type === 'detail') {
    const entry = state.entries.find(candidate => candidate.id === state.route.id)
    if (entry) showEntry(entry)
    else dialog.close()
  } else if (dialog.open) dialog.close()
}
function setToast(message) {
  if (dialog.open) {
    const feedback = dialog.querySelector('.copy-feedback')
    if (feedback) { feedback.textContent = message; feedback.classList.add('is-copied'); return }
  }
  toast.textContent = message
  toast.classList.add('is-visible')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => toast.classList.remove('is-visible'), 1800)
}
async function copyName(entry) {
  try {
    if (navigator.clipboard?.writeText) {
      try { await navigator.clipboard.writeText(entry.name) }
      catch { fallbackCopy(entry.name) }
    } else fallbackCopy(entry.name)
    setToast(`Copied “${entry.name}”`)
  } catch { setToast('Clipboard access was unavailable') }
}
function fallbackCopy(value) {
      const textarea = document.createElement('textarea')
      textarea.value = value
      textarea.className = 'clipboard-fallback'
      document.body.append(textarea); textarea.select()
      const ok = document.execCommand('copy'); textarea.remove()
      if (!ok) throw new Error('Clipboard unavailable')
}
function dimensionsTableMarkup(entry) {
  return `<table class="dimension-table"><caption>Sample dimensions</caption><tbody>${(entry.sampleDims || []).map(dim => `<tr><th scope="row">${escapeHtml(dim.label)}</th><td>${escapeHtml(dim.value)} ${dim.unit === 'mm' ? 'mm' : dim.unit === 'deg' ? '°' : dim.unit === 'count' ? 'items' : ''}</td></tr>`).join('')}</tbody></table>`
}
function escapeHtml(value) { return String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]) }
function relatedConfusions(entry) {
  return (entry.confusedWith || []).map(item => ({ entry: state.entries.find(candidate => candidate.id === item.id), difference: item.difference })).filter(item => item.entry)
}
function showEntry(entry, track = true) {
  if (track) {
    state.recent = [entry.id, ...state.recent.filter(id => id !== entry.id)].slice(0, 12)
    localStorage.setItem('shapelex:recent', JSON.stringify(state.recent))
  }
  const confused = relatedConfusions(entry)
  const reviewNote = entry.contentStatus === 'draft-imported'
    ? '<div class="draft-note"><strong>Imported draft</strong><span>Check the standard name, sample dimensions and illustration before treating this as reviewed.</span></div>'
    : ''
  document.querySelector('#dialog-content').innerHTML = `
    <div class="dialog-plate-frame"><img class="dialog-plate" src="${plateUrl(entry)}" alt="${escapeHtml(entry.name)} plate: ${escapeHtml(entry.definition)}" /><button type="button" data-zoom-plate aria-pressed="false">Zoom plate</button></div>
    <div class="dialog-info"><div class="dialog-meta">${escapeHtml(entry.code)} · ${escapeHtml(categoryFor(entry.category))}</div>
      <h2 id="dialog-title">${escapeHtml(entry.name)}</h2><p>${escapeHtml(entry.definition)}</p>
      ${entry.category === 'locking' ? '<p class="illustration-note">Conceptual mechanism reference. Manufacturing dimensions and fit are not specified.</p>' : dimensionsTableMarkup(entry)}
      ${lockingDetails(entry)}
      ${referenceReading(entry)}
      ${reviewNote}
      ${entry.geometryExpected && !entry.geometryRender ? '<p class="illustration-note">A model image is pending. The current picture is an illustrative reference.</p>' : ''}
      ${entry.notes ? `<p class="illustration-note"><strong>Illustration notes:</strong> ${escapeHtml(Array.isArray(entry.notes) ? entry.notes.join(' ') : entry.notes)}</p>` : ''}
      ${entry.cadModel?.constructionNote ? `<p>${escapeHtml(entry.cadModel.constructionNote)}</p>` : ''}
      ${entry.cadModel?.assemblyState ? `<p><strong>Shown position:</strong> ${escapeHtml(entry.cadModel.assemblyState)}</p>` : ''}
      ${entry.cadModel?.fitClearanceRangeMm ? `<p><strong>Diametral clearance range:</strong> ${entry.cadModel.fitClearanceRangeMm.map(value => Number(value).toFixed(3)).join(' to ')} mm. Negative values mean interference.</p>` : ''}
      ${entry.cadModel ? `<div class="geometry-note"><strong>${entry.cadModel.geometryKind === 'open-surface' ? 'Measured CAD surface available' : 'Measured CAD mesh available'}</strong><span>${entry.cadModel.geometryKind === 'open-surface' ? `The STL contains open surface geometry from a valid CAD source. Its bounds and surface area were checked independently (${Number(entry.cadModel.stlSurfaceAreaMm2).toFixed(1)} mm²).` : 'The STL has a valid CAD source and passed an independent watertight mesh check.'} ${entry.geometryRender ? 'Dimension labels and arrow lines are checked against the fixed-camera silhouette. Witness extensions and named-feature pointers still need visual review.' : 'The current plate is still an illustrative diagram.'}</span><a href="./${escapeHtml(entry.cadModel.file)}" download="${escapeHtml(entry.id)}.stl">Download STL</a></div>` : ''}
      ${(entry.aliases?.length) ? `<p><strong>Also known as:</strong> ${entry.aliases.map(escapeHtml).join(', ')}</p>` : ''}
      ${confused.length ? `<div class="confusion-box"><strong>Easy to mix up</strong><br />${confused.map(item => `<a href="/i/${escapeHtml(item.entry.id)}"><b>${escapeHtml(item.entry.name)}:</b> ${escapeHtml(item.difference)}</a>`).join('<br />')}<button type="button" class="text-button" data-compare-group="${escapeHtml(entry.id)}">Compare these terms</button></div>` : ''}
      <div class="dialog-actions"><button class="dialog-copy" type="button" data-copy="${escapeHtml(entry.id)}">Copy standard name</button><span class="dialog-meta copy-feedback">Copies “${escapeHtml(entry.name)}” only</span></div>
    </div>`
  if (!dialog.open) dialog.showModal()
}
function openEntry(entry) { navigate(`/i/${encodeURIComponent(entry.id)}`) }
function renderRoutePanel() {
  if (!state.route && state.view === 'az') {
    routePanel.hidden = false
    const entries = [...state.entries].sort((a, b) => a.name.localeCompare(b.name))
    const groups = Object.groupBy ? Object.groupBy(entries, entry => entry.name[0].toUpperCase()) : entries.reduce((result, entry) => ((result[entry.name[0].toUpperCase()] ||= []).push(entry), result), {})
    const letters = Object.keys(groups).sort()
    routePanel.innerHTML = `<div class="route-heading"><h2>A–Z index</h2><p>Browse all ${entries.length} catalogue names.</p><nav class="letter-jump" aria-label="Jump to letter">${letters.map(letter => `<a href="#letter-${letter}">${escapeHtml(letter)}</a>`).join('')}</nav></div><div class="az-list">${letters.map(letter => `<section id="letter-${letter}" class="az-group"><h3>${escapeHtml(letter)}</h3><ul>${groups[letter].map(entry => `<li><a href="/i/${escapeHtml(entry.id)}"><span>${escapeHtml(entry.name)}</span><small>${escapeHtml(categoryFor(entry.category))} · ${escapeHtml(entry.code)}</small></a></li>`).join('')}</ul></section>`).join('')}</div>`
    return
  }
  if (!state.route) { routePanel.hidden = true; return }
  const route = state.route
  routePanel.hidden = false
  if (route.type === 'review') { renderReviewQueue(); return }
  if (route.type === 'compare') {
    const entries = route.ids.map(id => state.entries.find(entry => entry.id === id)).filter(Boolean)
    routePanel.innerHTML = `<div class="route-heading"><a href="/" data-route-home>← Catalogue</a><h2>Compare terms</h2><p>Choose up to four related entries from a confusion group.</p></div><div class="compare-picker">${state.entries.filter(entry => entry.confusedWith?.length).slice(0, 200).map(entry => `<label><input type="checkbox" data-compare-id="${escapeHtml(entry.id)}" ${route.ids.includes(entry.id) ? 'checked' : ''} ${route.ids.length >= 4 && !route.ids.includes(entry.id) ? 'disabled' : ''}> ${escapeHtml(entry.name)}</label>`).join('')}</div><div class="compare-grid">${entries.map(entry => `<article class="compare-card"><img src="${plateUrl(entry)}" alt="${escapeHtml(entry.name)} plate"><p class="dialog-meta">${escapeHtml(entry.code)}</p><h3><a href="/i/${escapeHtml(entry.id)}">${escapeHtml(entry.name)}</a></h3><p>${escapeHtml(entry.definition)}</p><button type="button" data-copy="${escapeHtml(entry.id)}" class="copy-button">Copy name</button></article>`).join('')}</div>`
    routePanel.querySelectorAll('[data-compare-id]').forEach(input => input.addEventListener('change', () => {
      const ids = [...routePanel.querySelectorAll('[data-compare-id]:checked')].map(item => item.dataset.compareId)
      navigate(`/compare?ids=${encodeURIComponent(ids.join(','))}`)
    }))
    return
  }
  if (route.type === 'print') {
    const category = state.categories.find(item => item.id === route.category)
    const entries = state.entries.filter(entry => belongsToCategory(entry, route.category))
    routePanel.innerHTML = `<div class="route-heading no-print"><a href="/c/${escapeHtml(route.category)}">← ${escapeHtml(category?.name || route.category)}</a><h2>Print catalogue plates</h2><p>${entries.length} entries · A4 · six plates per page</p><button type="button" data-print-page>Print sheets</button></div><div class="print-sheet">${entries.map(entry => `<article class="print-plate"><img src="${plateUrl(entry)}" alt="${escapeHtml(entry.name)} plate"><strong>${escapeHtml(entry.name)}</strong><span>${escapeHtml(entry.code)}</span></article>`).join('')}</div>`
    return
  }
}
function makeCard(entry, position) {
  const card = document.createElement('article')
  card.className = 'term-card'
  card.setAttribute('role', 'listitem')
  card.setAttribute('aria-posinset', String(position + 1))
  card.setAttribute('aria-setsize', String(visibleEntries.length))
  card.tabIndex = 0
  card.setAttribute('aria-label', `${entry.name}. ${entry.definition}. Open details.`)
  const draftBadge = entry.contentStatus === 'draft-imported' ? '<span class="draft-badge">Draft</span>' : ''
  card.innerHTML = `<div class="plate-wrap"><img src="${cardUrl(entry)}" alt="${escapeHtml(entry.name)} illustrated catalogue plate" loading="lazy" /></div>
    <div class="card-body"><div class="card-top"><h3 class="term-name"><button type="button" class="name-copy" data-copy="${escapeHtml(entry.id)}" aria-label="Copy ${escapeHtml(entry.name)}">${escapeHtml(entry.name)}</button></h3><span class="term-code">${escapeHtml(entry.code)}${draftBadge}</span></div>
      <p class="term-definition">${escapeHtml(entry.definition)}</p><div class="card-actions"><span class="category-pill">${escapeHtml(entry.category === 'locking' ? 'Locks & latches' : categoryFor(entry.category))}${entry.cadModel ? entry.geometryRender ? ' · CAD rendered' : ' · CAD mesh' : ''}</span><div>
        <button class="copy-button" type="button" data-copy="${escapeHtml(entry.id)}" aria-label="Copy name: ${escapeHtml(entry.name)}"><span aria-hidden="true">▢</span> <span>Copy name</span></button>
        <button class="favorite-button ${state.favorites.has(entry.id) ? 'is-favorite' : ''}" type="button" data-favorite="${escapeHtml(entry.id)}" aria-label="${state.favorites.has(entry.id) ? 'Remove' : 'Add'} ${escapeHtml(entry.name)} ${state.favorites.has(entry.id) ? 'from' : 'to'} favorites">${state.favorites.has(entry.id) ? '♥' : '♡'}</button>
      </div></div></div>`
  card.addEventListener('click', event => { if (event.target.closest('.plate-wrap')) openEntry(entry) })
  card.addEventListener('keydown', event => { if ((event.key === 'Enter' || event.key === ' ') && event.target === card) { event.preventDefault(); openEntry(entry) } })
  return card
}
function filteredEntries() {
  let entries = [...state.entries]
  if (state.view === 'favorites') entries = entries.filter(entry => state.favorites.has(entry.id))
  if (state.category) entries = entries.filter(entry => belongsToCategory(entry, state.category))
  if (state.category === 'locking' && state.lockingGroup) entries = entries.filter(entry => entry.lockingGroup === state.lockingGroup)
  if (state.query) entries = entries.map((entry, index) => ({ entry, score: searchScore(entry, state.query), index })).filter(item => item.score > 0).sort((a, b) => b.score - a.score || a.index - b.index).map(item => item.entry)
  if (state.sort === 'az' || state.view === 'az') entries.sort((a, b) => a.name.localeCompare(b.name))
  else if (state.sort === 'code') entries.sort((a, b) => a.code.localeCompare(b.code))
  return entries
}
function columnCount() {
  return Math.max(1, getComputedStyle(grid).gridTemplateColumns.split(' ').length)
}
function scheduleVirtualWindow() {
  if (virtualScheduled) return
  virtualScheduled = true
  requestAnimationFrame(() => { virtualScheduled = false; drawVirtualWindow() })
}
function drawVirtualWindow() {
  if (!visibleEntries.length || !grid.isConnected) return
  const columns = columnCount()
  const gridTop = grid.getBoundingClientRect().top + window.scrollY
  const cards = [...grid.querySelectorAll('.term-card')]
  if (cards.length) {
    const firstRow = cards.slice(0, columns)
    const cardHeight = Math.max(...firstRow.map(card => card.getBoundingClientRect().height))
    const rowGap = parseFloat(getComputedStyle(grid).rowGap) || 0
    virtualRowHeight = cardHeight + rowGap
  }
  if (!virtualRowHeight) virtualRowHeight = 360
  virtualOriginY = gridTop
  const totalRows = Math.ceil(visibleEntries.length / columns)
  const firstVisibleRow = Math.max(0, Math.floor((window.scrollY - virtualOriginY) / virtualRowHeight))
  const rowsPerViewport = Math.ceil(window.innerHeight / virtualRowHeight)
  const startRow = Math.max(0, firstVisibleRow - 3)
  const endRow = Math.min(totalRows, firstVisibleRow + rowsPerViewport + 4)
  const start = startRow * columns
  const end = Math.min(visibleEntries.length, endRow * columns)
  if (columns === virtualColumns && start === virtualStart && end === virtualEnd) return
  virtualColumns = columns; virtualStart = start; virtualEnd = end
  const before = document.createElement('div')
  before.className = 'virtual-space'
  before.setAttribute('aria-hidden', 'true')
  before.style.height = `${startRow * virtualRowHeight}px`
  const after = document.createElement('div')
  after.className = 'virtual-space'
  after.setAttribute('aria-hidden', 'true')
  after.style.height = `${Math.max(0, totalRows - endRow) * virtualRowHeight}px`
  const cardsInWindow = visibleEntries.slice(start, end).map((entry, i) => makeCard(entry, start + i))
  grid.replaceChildren(before, ...cardsInWindow, after)
}
function renderGrid(entries) {
  visibleEntries = entries
  virtualColumns = 0; virtualStart = -1; virtualEnd = -1; virtualRowHeight = 0
  const initial = entries.slice(0, Math.min(entries.length, 72))
  grid.setAttribute('role', 'list')
  grid.replaceChildren(...initial.map((entry, index) => makeCard(entry, index)))
  requestAnimationFrame(() => { drawVirtualWindow() })
}
function render() {
  const routed = Boolean(state.route) || state.view === 'az'
  for (const selector of ['.hero', '.toolbar', '#active-filter', '.results-heading', '#empty-state', '#catalogue-grid']) document.querySelector(selector).hidden = routed
  document.querySelector('.content-foot').hidden = routed
  renderHomePanels()
  renderRoutePanel()
  renderLockingControls(routed)
  if (routed) return
  const entries = filteredEntries()
  renderGrid(entries)
  document.querySelector('#result-count').textContent = `${entries.length} ${entries.length === 1 ? 'term' : 'terms'}`
  document.querySelector('#empty-state').hidden = entries.length !== 0
  grid.hidden = entries.length === 0
  document.querySelector('#clear-search').hidden = !state.query
  const filter = document.querySelector('#active-filter')
  const label = state.category ? categoryFor(state.category) : state.view === 'favorites' ? 'Favorites' : state.view === 'az' ? 'A–Z index' : ''
  filter.hidden = !label
  filter.innerHTML = label ? `${escapeHtml(label)} <button type="button" aria-label="Clear filter">×</button>${state.category ? `<a class="text-button" href="/print/${encodeURIComponent(state.category)}">Print this category</a>` : ''}` : ''
  filter.querySelector('button')?.addEventListener('click', () => { state.category = ''; state.view = 'all'; setActiveNav(); render() })
  filter.querySelector('a')?.addEventListener('click', event => { event.preventDefault(); navigate(event.currentTarget.getAttribute('href')) })
  const title = state.query ? `Results for “${state.query}”` : state.category ? categoryFor(state.category) : state.view === 'favorites' ? 'Your saved terms' : state.view === 'az' ? 'A–Z index' : 'Explore the vocabulary'
  document.querySelector('#view-title').textContent = title
  document.querySelector('#view-kicker').textContent = state.query ? 'SEARCH RESULTS' : state.category ? 'CATEGORY' : state.view === 'favorites' ? 'YOUR COLLECTION' : state.view === 'az' ? 'BROWSE BY NAME' : 'THE STARTING SET'
  document.querySelector('#view-note').textContent = state.query ? 'Names, aliases and common misspellings' : 'Select a card to see its catalogue plate'
  document.querySelector('#favorite-count').textContent = String(state.favorites.size)
}
function renderLockingControls(routed) {
  const panel = document.querySelector('#locking-controls')
  panel.hidden = routed || state.category !== 'locking'
  if (panel.hidden) return
  const members = state.entries.filter(entry => belongsToCategory(entry, 'locking'))
  const group = state.lockingGroups.find(item => item.id === state.lockingGroup)
  panel.innerHTML = `<label for="locking-family">Mechanism family</label><select id="locking-family"><option value="">All ${members.length} mechanisms</option>${state.lockingGroups.map(item => `<option value="${escapeHtml(item.id)}" ${state.lockingGroup === item.id ? 'selected' : ''}>${escapeHtml(item.name)} (${members.filter(entry => entry.lockingGroup === item.id).length})</option>`).join('')}</select><p>${escapeHtml(group ? group.note : 'Browse how parts hold and release. New plates are conceptual schematics; manufacturing dimensions are not specified.')}</p>`
  panel.querySelector('select').addEventListener('change', event => { state.lockingGroup = event.target.value; render() })
}
function lockingDetails(entry) {
  if (!entry.lockingGroup) return ''
  const group = state.lockingGroups.find(item => item.id === entry.lockingGroup)
  const relatives = state.entries.filter(item => item.id !== entry.id && item.lockingGroup === entry.lockingGroup).slice(0, 8)
  return `<section class="locking-details"><h3>${escapeHtml(group?.name || 'Locking mechanism')}</h3><dl><dt>How it holds</dt><dd>${escapeHtml(entry.retentionPrinciple || '')}</dd><dt>How it releases</dt><dd>${escapeHtml(entry.releaseAction || '')}</dd>${entry.lockingFeature ? `<dt>Key feature</dt><dd>${escapeHtml(entry.lockingFeature)}</dd>` : ''}</dl>${group?.note ? `<p>${escapeHtml(group.note)}</p>` : ''}<p><a href="/c/locking">Browse all locking mechanisms</a></p>${relatives.length ? `<p><strong>Related mechanisms:</strong> ${relatives.map(item => `<a href="/i/${escapeHtml(item.id)}">${escapeHtml(item.name)}</a>`).join(' · ')}</p>` : ''}${entry.referenceUrls?.length ? `<p><strong>Family references:</strong> ${entry.referenceUrls.map((url, i) => `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">Reference ${i + 1}</a>`).join(' · ')}</p>` : ''}</section>`
}
function referenceReading(entry) {
  const sources = (state.referenceLibrary.sources || []).filter(source => source.categories.includes(entry.category) && source.url.startsWith('https://'))
  if (!sources.length) return ''
  return `<details class="reference-reading"><summary>Reference reading</summary><p>Family documents for terminology review.</p><ul>${sources.map(source => `<li><a href="${escapeHtml(source.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(source.title)}</a><p>${escapeHtml(source.scope)}</p></li>`).join('')}</ul></details>`
}
function reviewPictureState(entry) {
  return entry.geometryRender ? 'ready' : entry.cadModel || entry.geometryExpected ? 'pending' : 'diagram'
}
function setActiveNav() {
  document.querySelectorAll('.nav-item').forEach(button => button.classList.toggle('is-active', button.dataset.view === state.view))
  document.querySelectorAll('.category-item').forEach(button => button.classList.toggle('is-active', button.dataset.category === state.category))
}
function renderCategories() {
  const nav = document.querySelector('#category-nav')
  nav.replaceChildren(...state.categories.map(category => {
    const button = document.createElement('button')
    button.className = 'category-item'
    button.dataset.category = category.id
    button.innerHTML = `<span class="category-code">${escapeHtml(category.code)}</span><span class="category-name">${escapeHtml(category.name)}</span><span class="category-total">${category.count}</span>`
    button.addEventListener('click', () => navigate(`/c/${encodeURIComponent(category.id)}`))
    return button
  }))
  document.querySelector('#category-count').textContent = `${state.categories.length}`
  document.querySelector('#category-tiles').innerHTML = state.categories.map(category => {
    const entries = state.entries.filter(entry => belongsToCategory(entry, category.id))
    const collage = entries.slice(0, 4).map(entry => `<img src="${thumbnailUrl(entry)}" loading="lazy" alt="">`).join('')
    return `<a class="category-tile" href="/c/${encodeURIComponent(category.id)}"><span class="category-collage">${collage}</span><span><strong>${escapeHtml(category.name)}</strong><small>${category.count} terms</small></span></a>`
  }).join('')
}
let reviewRenderToken = 0
async function renderReviewQueue() {
  const token = ++reviewRenderToken
  routePanel.innerHTML = '<div class="route-heading"><h2>Review imported drafts</h2><p>Loading the local review queue…</p></div>'
  try {
    const response = await fetch('/api/review', { cache: 'no-store' })
    const data = await response.json()
    if (!response.ok) throw new Error(data.error || `Review server returned ${response.status}`)
    if (token !== reviewRenderToken || state.route?.type !== 'review') return
    const drafts = data.entries.filter(entry => (!state.reviewCategory || belongsToCategory(entry, state.reviewCategory)) && (!state.reviewPicture || reviewPictureState(entry) === state.reviewPicture))
    const start = Math.min(state.reviewOffset, Math.max(0, Math.floor((drafts.length - 1) / 25) * 25))
    state.reviewOffset = start
    const entries = drafts.slice(start, start + 25)
    const categories = state.categories.map(category => `<option value="${escapeHtml(category.id)}" ${state.reviewCategory === category.id ? 'selected' : ''}>${escapeHtml(category.name)}</option>`).join('')
    routePanel.innerHTML = `<div class="route-heading"><h2>Review imported drafts</h2>
      <p>${drafts.length} draft entries in this queue. Approval records a decision for this entry and picture.</p>
      <label>Review category <select data-review-category><option value="">All categories</option>${categories}</select></label>
      <label>Picture <select data-review-picture><option value="">All pictures</option><option value="ready" ${state.reviewPicture === 'ready' ? 'selected' : ''}>Model image ready</option><option value="diagram" ${state.reviewPicture === 'diagram' ? 'selected' : ''}>Reference diagram</option><option value="pending" ${state.reviewPicture === 'pending' ? 'selected' : ''}>Model image pending</option></select></label>
      <div class="review-pager"><button type="button" data-review-page="prev" ${start === 0 ? 'disabled' : ''}>Previous</button>
      <span>${drafts.length ? start + 1 : 0}–${Math.min(start + 25, drafts.length)} of ${drafts.length}</span>
      <button type="button" data-review-page="next" ${start + 25 >= drafts.length ? 'disabled' : ''}>Next</button></div></div>
      <div class="review-list">${entries.map(entry => {
        const review = data.reviews[entry.id] || {}
        const revision = escapeHtml(entry.reviewFingerprint)
        return `<article class="review-card" data-review-card="${escapeHtml(entry.id)}"><img src="${plateUrl(entry)}" alt="${escapeHtml(entry.name)} plate"><div>
          <small>${escapeHtml(entry.code)} · ${escapeHtml(categoryFor(entry.category))} · ${escapeHtml(review.status || 'not reviewed')}${review.reviewedBy ? ` by ${escapeHtml(review.reviewedBy)}` : ''}</small>
          <h3>${escapeHtml(entry.name)}</h3><p>${escapeHtml(entry.definition)}</p>
          <p>${({ ready: 'Model image ready', pending: 'Model image pending', diagram: 'Reference diagram' })[reviewPictureState(entry)]}</p>
          <p class="review-dims">${(entry.sampleDims || []).map(dim => `${escapeHtml(dim.label)} ${escapeHtml(dim.value)} ${escapeHtml(dim.unit)}`).join(' · ')}</p>
          <a href="/i/${escapeHtml(entry.id)}" target="_blank" rel="noopener">Open detail</a>
          ${referenceReading(entry)}
          <label>Review note (optional)<textarea maxlength="500" data-review-note="${escapeHtml(entry.id)}">${escapeHtml(review.note || '')}</textarea></label>
          <div class="review-actions"><button type="button" data-review-action="approved" data-review-id="${escapeHtml(entry.id)}" data-review-revision="${revision}">Approve</button>
          <button type="button" data-review-action="rejected" data-review-id="${escapeHtml(entry.id)}" data-review-revision="${revision}">Reject</button></div></div></article>`
      }).join('') || '<p>There are no unapproved drafts in this queue.</p>'}</div>`
  } catch (error) {
    if (token !== reviewRenderToken) return
    routePanel.innerHTML = `<div class="route-heading"><h2>Review queue unavailable</h2><p>${escapeHtml(error.message)}</p></div>`
  }
}
routePanel.addEventListener('change', event => {
  if (event.target.matches('[data-review-picture]')) {
    state.reviewPicture = event.target.value
    state.reviewOffset = 0
    renderReviewQueue()
    return
  }
  if (!event.target.matches('[data-review-category]')) return
  state.reviewCategory = event.target.value
  state.reviewOffset = 0
  renderReviewQueue()
})
function renderHomePanels() {
  const home = !state.route && state.view === 'all' && !state.category && !state.query
  document.querySelector('#category-tiles').hidden = !home
  const recent = state.recent.map(id => state.entries.find(entry => entry.id === id)).filter(Boolean)
  const strip = document.querySelector('#recent-strip')
  strip.hidden = !home || recent.length === 0
  strip.innerHTML = recent.length ? `<strong>Recently viewed</strong>${recent.slice(0, 8).map(entry => `<a href="/i/${escapeHtml(entry.id)}">${escapeHtml(entry.name)}</a>`).join('')}` : ''
}
document.addEventListener('click', event => {
  const pageButton = event.target.closest('[data-review-page]')
  if (pageButton) { state.reviewOffset = Math.max(0, state.reviewOffset + (pageButton.dataset.reviewPage === 'next' ? 25 : -25)); renderRoutePanel(); return }
  const reviewButton = event.target.closest('[data-review-action]')
  if (reviewButton) {
    const id = reviewButton.dataset.reviewId
    const note = routePanel.querySelector(`[data-review-note="${CSS.escape(id)}"]`)?.value || ''
    reviewButton.disabled = true
    fetch(`/api/review/${encodeURIComponent(id)}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status: reviewButton.dataset.reviewAction, note, fingerprint: reviewButton.dataset.reviewRevision }) })
      .then(async response => { if (!response.ok) { const error = await response.json(); throw new Error(error.error || `Review save failed (${response.status})`) } setToast('Review decision saved locally'); renderRoutePanel() })
      .catch(error => { reviewButton.disabled = false; setToast(error.message) })
    return
  }
  const compare = event.target.closest('[data-compare-group]')
  if (compare) {
    const entry = state.entries.find(item => item.id === compare.dataset.compareGroup)
    const ids = [entry?.id, ...(entry?.confusedWith || []).map(item => item.id)].filter(Boolean).slice(0, 4)
    navigate(`/compare?ids=${encodeURIComponent(ids.join(','))}`); dialog.close(); return
  }
  const zoom = event.target.closest('[data-zoom-plate]')
  if (zoom) {
    const image = dialog.querySelector('.dialog-plate')
    const expanded = image.classList.toggle('is-zoomed')
    zoom.setAttribute('aria-pressed', String(expanded)); zoom.textContent = expanded ? 'Fit plate' : 'Zoom plate'
    return
  }
  const localRouteLink = event.target.closest('a[href^="/i/"],a[href^="/c/"],a[href^="/favorites"],a[href^="/az"],a[href^="/compare"],a[href="/"]')
  if (localRouteLink && !event.metaKey && !event.ctrlKey && !event.shiftKey && event.button === 0) { event.preventDefault(); navigate(localRouteLink.getAttribute('href')); return }
  if (event.target.closest('[data-print-page]')) { window.print(); return }
  const copy = event.target.closest('[data-copy]')
  if (copy) { event.stopPropagation(); const entry = state.entries.find(item => item.id === copy.dataset.copy); if (entry) copyName(entry); return }
  const favorite = event.target.closest('[data-favorite]')
  if (favorite) {
    event.stopPropagation(); toggleFavorite(favorite.dataset.favorite); return
  }
}, true)
document.querySelectorAll('.nav-item').forEach(button => button.addEventListener('click', () => {
  const view = button.dataset.view
  if (view === 'az') return navigate('/az')
  if (view === 'favorites') return navigate('/favorites')
  if (view === 'compare') return navigate('/compare')
  if (view === 'review') return navigate('/review')
  navigate('/')
}))
search.addEventListener('input', () => { state.query = search.value.trim(); render() })
document.querySelector('#clear-search').addEventListener('click', () => { search.value = ''; state.query = ''; search.focus(); render() })
document.querySelector('#sort').addEventListener('change', event => { state.sort = event.target.value; render() })
const cardSize = document.querySelector('#card-size')
cardSize.value = localStorage.getItem('shapelex:card-size') || 'm'
grid.dataset.size = cardSize.value
cardSize.addEventListener('change', () => { grid.dataset.size = cardSize.value; localStorage.setItem('shapelex:card-size', cardSize.value); scheduleVirtualWindow() })
const themeButton = document.querySelector('#theme-button')
function applyTheme(theme) { document.documentElement.dataset.theme = theme; themeButton.setAttribute('aria-pressed', String(theme === 'dark')); themeButton.querySelector('span').textContent = theme === 'dark' ? 'Light mode' : 'Dark mode'; localStorage.setItem('shapelex:theme', theme) }
applyTheme(localStorage.getItem('shapelex:theme') || 'light')
themeButton.addEventListener('click', () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'))
document.querySelector('#reset-filters').addEventListener('click', () => { search.value = ''; state.query = ''; navigate('/') })
document.querySelector('.dialog-close').addEventListener('click', () => { dialog.close(); if (state.route?.type === 'detail') navigate('/', true) })
dialog.addEventListener('close', () => { if (state.route?.type === 'detail') navigate('/', true) })
document.querySelector('.command-close').addEventListener('click', () => document.querySelector('#command-dialog').close())
document.querySelector('.skip-link').addEventListener('click', event => {
  const target = document.querySelector('#main-content')
  if (!target) return
  event.preventDefault()
  history.replaceState({}, '', '#main-content')
  target.focus()
})
dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close() })
document.addEventListener('keydown', event => {
  if (event.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) { event.preventDefault(); search.focus() }
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); openCommandPalette() }
  if (event.key.toLowerCase() === 'c' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) {
    const copyControl = dialog.open ? dialog.querySelector('[data-copy]') : document.activeElement.closest('.term-card')?.querySelector('[data-copy]')
    const entry = state.entries.find(item => item.id === copyControl?.dataset.copy)
    if (entry) copyName(entry)
  }
  if (event.key.toLowerCase() === 'f' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName) && !dialog.open) {
    const card = document.activeElement.closest('.term-card')
    const id = card?.querySelector('[data-favorite]')?.dataset.favorite
    if (id) { event.preventDefault(); toggleFavorite(id) }
  }
  if (['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp'].includes(event.key) && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName) && !dialog.open) {
    const focusedCard = document.activeElement.closest('.term-card')
    const current = focusedCard ? Number(focusedCard.getAttribute('aria-posinset')) - 1 : -1
    if (current >= 0) {
      const offset = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : event.key === 'ArrowDown' ? columnCount() : -columnCount()
      const target = Math.max(0, Math.min(visibleEntries.length - 1, current + offset))
      let next = grid.querySelector(`[aria-posinset="${target + 1}"]`)
      if (next) next.focus()
      else {
        window.scrollTo(0, virtualOriginY + Math.floor(target / columnCount()) * virtualRowHeight)
        requestAnimationFrame(() => { drawVirtualWindow(); requestAnimationFrame(() => grid.querySelector(`[aria-posinset="${target + 1}"]`)?.focus()) })
      }
      event.preventDefault()
    }
  }
})
function toggleFavorite(id) {
  if (state.favorites.has(id)) state.favorites.delete(id); else state.favorites.add(id)
  localStorage.setItem('shapelex:favorites', JSON.stringify([...state.favorites])); render()
}
function openCommandPalette() {
  const command = document.querySelector('#command-dialog')
  const input = document.querySelector('#command-search')
  const results = document.querySelector('#command-results')
  const draw = () => {
    const query = input.value.trim()
    const matches = (query ? state.entries.map((entry, index) => ({ entry, score: searchScore(entry, query), index })).filter(item => item.score).sort((a, b) => b.score - a.score || a.index - b.index).map(item => item.entry) : state.entries).slice(0, 12)
    results.innerHTML = matches.map(entry => `<button type="button" role="option" data-command-entry="${escapeHtml(entry.id)}"><span>${escapeHtml(entry.name)}</span><small>${escapeHtml(entry.code)}</small></button>`).join('')
  }
  if (!command.open) command.showModal()
  input.value = state.query; draw(); input.focus(); input.select()
  input.oninput = draw
  input.onkeydown = event => {
    if (event.key === 'Enter') { event.preventDefault(); const entry = state.entries.find(item => item.id === results.querySelector('[data-command-entry]')?.dataset.commandEntry); if (entry) { command.close(); if (event.shiftKey) openEntry(entry); else copyName(entry) } }
  }
  results.onclick = event => { const button = event.target.closest('[data-command-entry]'); const entry = state.entries.find(item => item.id === button?.dataset.commandEntry); if (entry) { command.close(); copyName(entry) } }
}
document.querySelector('#offline-button').addEventListener('click', async () => {
  try {
    const registration = await navigator.serviceWorker.ready
    const channel = new MessageChannel()
    channel.port1.onmessage = event => setToast(event.data?.ok ? 'All catalogue plates saved for offline use' : 'Offline save could not finish')
    registration.active.postMessage({ type: 'CACHE_ALL' }, [channel.port2])
  } catch { setToast('Open ShapeLex on a local web server to enable offline mode') }
})

async function start() {
  try {
    const response = await fetch('./data/catalogue.json')
    if (!response.ok) throw new Error(`Catalogue request failed (${response.status})`)
    const catalogue = await response.json()
    state.entries = catalogue.entries
    state.categories = catalogue.categories
    state.lockingGroups = catalogue.lockingGroups || []
    state.referenceLibrary = catalogue.referenceLibrary || { sources: [] }
    document.querySelector('#review-nav').hidden = !['localhost', '127.0.0.1', '::1'].includes(location.hostname)
    document.querySelector('#all-count').textContent = String(state.entries.length)
    renderCategories(); resolveRoute()
    document.querySelector('#footer-year').textContent = new Date().getFullYear()
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('./service-worker.js').catch(() => {})
  } catch {
    document.querySelector('#view-title').textContent = 'Catalogue is not built yet'
    document.querySelector('#view-note').textContent = 'Run the build_catalog.py script, then refresh this page.'
    document.querySelector('#catalogue-grid').hidden = true
  }
}
start()
window.addEventListener('popstate', resolveRoute)
window.addEventListener('scroll', scheduleVirtualWindow, { passive: true })
window.addEventListener('resize', scheduleVirtualWindow)
if ('ResizeObserver' in window) new ResizeObserver(scheduleVirtualWindow).observe(grid)
