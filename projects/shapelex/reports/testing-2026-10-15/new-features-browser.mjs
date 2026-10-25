import { chromium } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import assert from 'node:assert/strict'
import { readFile, writeFile } from 'node:fs/promises'
const out=new URL('./',import.meta.url),base='http://127.0.0.1:4174/'
const data=JSON.parse(await readFile(new URL('../../public/data/catalogue.json',import.meta.url)))
const rows=[];const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block',permissions:['clipboard-read','clipboard-write']})
const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message))
async function run(name,fn){try{await fn();rows.push({name,status:'PASS'})}catch(e){rows.push({name,status:'FAIL',error:e.message});await page.screenshot({path:new URL(name+'.png',out).pathname,fullPage:true}).catch(()=>{})}await writeFile(new URL('new-features-browser.json',out),JSON.stringify({rows,pageErrors:errors},null,2));console.log(rows.at(-1).name,rows.at(-1).status)}
try{
await run('locking-family-filters',async()=>{
 await page.goto(new URL('c/locking',base).href);await page.locator('#locking-family').waitFor()
 const members=data.entries.filter(e=>e.category==='locking'||e.relatedCategories?.includes('locking'))
 assert.equal(await page.locator('#result-count').innerText(),`${members.length} terms`)
 for(const group of data.lockingGroups){await page.locator('#locking-family').selectOption(group.id);const n=members.filter(e=>e.lockingGroup===group.id).length;assert.equal(await page.locator('#result-count').innerText(),`${n} terms`,group.id)}
 await page.locator('#locking-family').selectOption('');assert.equal(await page.locator('#result-count').innerText(),`${members.length} terms`)
})
await run('locking-detail-and-copy',async()=>{
 const entry=data.entries.find(e=>e.category==='locking');await page.goto(new URL('i/'+entry.id,base).href);await page.locator('#dialog-title').waitFor()
 assert.equal(await page.locator('#dialog-title').innerText(),entry.name);assert.ok((await page.locator('.locking-details').innerText()).includes(entry.retentionPrinciple))
 await page.getByRole('button',{name:'Copy standard name',exact:true}).click();assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),entry.name)
 await page.getByRole('button',{name:'Zoom plate',exact:true}).click();assert.equal(await page.locator('[data-zoom-plate]').getAttribute('aria-pressed'),'true')
})
await run('review-picture-filters',async()=>{
 await page.goto(new URL('review',base).href);await page.locator('[data-review-picture]').waitFor()
 for(const [choice,kind] of [['ready',true],['diagram',false]]){
  await page.locator('[data-review-picture]').selectOption(choice);await page.locator('.review-card').first().waitFor()
  const ids=await page.locator('.review-card').evaluateAll(cards=>cards.map(c=>c.dataset.reviewCard));assert.ok(ids.length>0);assert.ok(ids.every(id=>Boolean(data.entries.find(e=>e.id===id).geometryRender)===kind))
 }
 await page.locator('[data-review-picture]').selectOption('pending');await page.getByText('There are no unapproved drafts in this queue.',{exact:true}).waitFor();assert.equal(await page.locator('.review-card').count(),0)
})
await run('reference-reading-links',async()=>{
 await page.goto(new URL('i/prong-setting',base).href);await page.locator('.reference-reading').waitFor();await page.locator('.reference-reading summary').click()
 assert.ok(await page.locator('.reference-reading a').count()>0);assert.ok((await page.locator('.reference-reading a').evaluateAll(links=>links.map(a=>a.href))).every(h=>h.startsWith('https://')))
 const a=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();assert.deepEqual(a.violations.filter(v=>['serious','critical'].includes(v.impact)),[])
})
await page.setViewportSize({width:390,height:844})
for(const route of ['','c/locking','i/cotter-pin','review'])await run('mobile-'+(route.replaceAll('/','-')||'home'),async()=>{
 await page.goto(new URL(route,base).href);await page.locator('#result-count').waitFor({state:'attached'});if(route==='review')await page.locator('.review-card').first().waitFor();if(route.startsWith('i/'))await page.locator('.dialog-plate').evaluate(i=>i.decode())
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Page has horizontal overflow')
 const a=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();assert.deepEqual(a.violations.filter(v=>['serious','critical'].includes(v.impact)),[])
 await page.screenshot({path:new URL('mobile-'+(route.replaceAll('/','-')||'home')+'.png',out).pathname})
})
await run('no-uncaught-page-errors',async()=>assert.deepEqual(errors,[]))
}finally{await writeFile(new URL('new-features-browser.json',out),JSON.stringify({rows,pageErrors:errors},null,2));await context.close();await browser.close()}
