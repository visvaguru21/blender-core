import { chromium } from '@playwright/test'
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
const browser=await chromium.launch({headless:true}),rows=[]
const context=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block',permissions:['clipboard-read','clipboard-write']}),page=await context.newPage()
try{
 await page.goto('http://127.0.0.1:4174/',{waitUntil:'networkidle'});await page.keyboard.press('Tab');assert.equal(await page.locator(':focus').innerText(),'Skip to catalogue');await page.keyboard.press('Enter');assert.equal(await page.locator(':focus').getAttribute('id'),'main-content');rows.push({name:'skip-link-focus',status:'PASS'})
 await page.keyboard.press('/');assert.equal(await page.locator(':focus').getAttribute('type'),'search');rows.push({name:'slash-search-focus',status:'PASS'})
 await page.keyboard.press('Escape');await page.locator('#main-content').focus();await page.keyboard.press('Control+k');await page.locator('#command-dialog[open]').waitFor();await page.locator('#command-search').fill('basil');await page.locator('[data-command-entry="bevel"]').waitFor();await page.locator('#command-search').press('Enter');assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),'Bevel');rows.push({name:'command-search-copies-canonical-name',status:'PASS'})
 await page.keyboard.press('Control+k');await page.locator('#command-search').fill('bezel');await page.locator('#command-search').press('Shift+Enter');await page.locator('#dialog-title').waitFor();assert.equal(await page.locator('#dialog-title').innerText(),'Bezel');rows.push({name:'command-search-opens-detail',status:'PASS'})
 await page.keyboard.press('Escape');assert.equal(await page.locator('dialog[open]').count(),0);rows.push({name:'escape-closes-detail',status:'PASS'})
}catch(e){rows.push({name:'keyboard-follow-up',status:'FAIL',error:e.message})}
const widths=[]
for(const width of [320,390,768,1024,1440]){await page.setViewportSize({width,height:900});await page.goto('http://127.0.0.1:4174/',{waitUntil:'networkidle'});widths.push(await page.evaluate(()=>({viewport:innerWidth,documentWidth:document.documentElement.scrollWidth}))) }
await writeFile(new URL('keyboard-and-responsive.json',import.meta.url),JSON.stringify({rows,widths},null,2));await context.close();await browser.close();console.log(JSON.stringify({rows,widths}))
