import assert from 'node:assert/strict'
import {chromium} from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
const browser=await chromium.launch({headless:true})
try{
 for(const width of [390,1440]){
  const context=await browser.newContext({viewport:{width,height:1000},serviceWorkers:'block'}),page=await context.newPage()
  await page.goto(process.env.SHAPELEX_URL||'http://127.0.0.1:4173/',{waitUntil:'networkidle'})
  await page.getByRole('link',{name:'shapelex',exact:true}).waitFor()
  const result=await new AxeBuilder({page}).withRules(['label-content-name-mismatch','target-size']).analyze()
  assert.deepEqual(result.violations,[],`${width}px: visible labels and touch targets`)
  for(const selector of ['.favorite-button','.copy-button']){
   const bounds=await page.locator(selector).first().boundingBox()
   assert.ok(bounds.width>=44&&bounds.height>=44,`${selector}: touch target is smaller than 44px`)
  }
  await context.close()
 }
 console.log('PASS: accessible names match visible labels and card action targets are at least 44×44px on phone and desktop.')
}finally{await browser.close()}
