import assert from 'node:assert/strict'
import { chromium } from '@playwright/test'
import { mkdir, writeFile } from 'node:fs/promises'
const base=process.env.SHAPELEX_URL||'http://127.0.0.1:4173/'
const output=process.env.SHAPELEX_TEST_OUTPUT||'/tmp/shapelex-responsive'
await mkdir(output,{recursive:true})
const browser=await chromium.launch({headless:true}),rows=[]
const context=await browser.newContext({serviceWorkers:'block'}),page=await context.newPage()
try{
 for(const width of [320,390,768,1024,1440]){
  await page.setViewportSize({width,height:900})
  for(const route of ['','c/locking','i/cotter-pin','review']){
   await page.goto(new URL(route,base).href,{waitUntil:'networkidle'})
   await page.locator('#catalogue-grid .term-card, .review-card, .dialog-plate').first().waitFor({state:'attached'})
   const size=await page.evaluate(()=>({viewport:innerWidth,documentWidth:document.documentElement.scrollWidth}))
   rows.push({route:route||'home',...size})
   assert.ok(size.documentWidth<=size.viewport+1,`${route||'home'}: ${size.documentWidth}px page exceeds ${size.viewport}px viewport`)
   const review=await page.locator('#review-nav').boundingBox()
   assert.ok(review&&review.x>=0&&review.x+review.width<=width+1,'Review navigation is outside the viewport')
   if(width===390)await page.screenshot({path:`${output}/${route.replaceAll('/','-')||'home'}.png`})
  }
 }
 console.log(`PASS: ${rows.length} route/viewport combinations fit their viewport and keep review navigation visible.`)
}finally{await writeFile(`${output}/results.json`,JSON.stringify(rows,null,2));await context.close();await browser.close()}
