import { chromium } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { writeFile } from 'node:fs/promises'
const browser=await chromium.launch({headless:true}),rows=[]
try{for(const route of ['','c/locking','i/cotter-pin','review']){
const ctx=await browser.newContext({viewport:{width:390,height:844},serviceWorkers:'block'}),page=await ctx.newPage();await page.goto('http://127.0.0.1:4174/'+route,{waitUntil:'networkidle'});if(route==='review')await page.locator('.review-card').first().waitFor();if(route.startsWith('i/'))await page.locator('.dialog-plate').evaluate(i=>i.decode())
const layout=await page.evaluate(()=>({viewport:innerWidth,documentWidth:document.documentElement.scrollWidth,bodyWidth:document.body.scrollWidth,offenders:[...document.querySelectorAll('body *')].map(e=>{const r=e.getBoundingClientRect();return {tag:e.tagName,id:e.id,class:e.className,left:r.left,right:r.right,width:r.width}}).filter(e=>e.width>0&&e.right>innerWidth+1).slice(0,15)}))
const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();rows.push({route,layout,violations:axe.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))});console.log(route||'home',layout.documentWidth,'/',layout.viewport,axe.violations.map(v=>v.id));await ctx.close()
}}finally{await writeFile(new URL('mobile-audit.json',import.meta.url),JSON.stringify(rows,null,2));await browser.close()}
