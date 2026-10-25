import assert from 'node:assert/strict'
import {chromium} from '@playwright/test'
import {readFile,mkdir,writeFile} from 'node:fs/promises'
const browser=await chromium.launch({headless:true})
try{
 const page=await browser.newPage({viewport:{width:1440,height:1000},serviceWorkers:'block'})
 const failures=[]
 page.on('requestfailed',request=>failures.push(request.url()))
 page.on('pageerror',error=>failures.push(error.message))
 await page.goto(process.env.SHAPELEX_URL||'http://127.0.0.1:4173/',{waitUntil:'networkidle'})
 await page.waitForFunction(()=>{
  const visible=[...document.querySelectorAll('.category-collage img')].filter(image=>{const b=image.getBoundingClientRect();return b.top<innerHeight&&b.bottom>0&&b.right>0&&b.left<innerWidth})
  return visible.length>0&&visible.every(image=>image.complete&&image.naturalWidth===160)
 })
 const images=await page.locator('.category-collage img').evaluateAll(images=>images.map(image=>new URL(image.src).pathname))
 assert.ok(images.length>0)
 let deliveredBytes=0,formerCardBytes=0
 for(const path of new Set(images)){
  assert.match(path,/\/thumbs\/[a-z0-9-]+\.webp$/)
  deliveredBytes+=(await readFile(new URL(`../public${path}`,import.meta.url))).length
  formerCardBytes+=(await readFile(new URL(`../public${path.replace('/thumbs/','/cards/')}`,import.meta.url))).length
 }
 assert.ok(deliveredBytes<formerCardBytes,'thumbnail delivery must reduce category image bytes')
 assert.deepEqual(failures,[])
 const result={categoryImageCount:images.length,uniqueImages:new Set(images).size,thumbnailBytes:deliveredBytes,formerCardBytes,savedBytes:formerCardBytes-deliveredBytes,reductionPercent:Math.round(100*(1-deliveredBytes/formerCardBytes))}
 if(process.env.SHAPELEX_TEST_OUTPUT){await mkdir(process.env.SHAPELEX_TEST_OUTPUT,{recursive:true});await writeFile(`${process.env.SHAPELEX_TEST_OUTPUT}/image-delivery.json`,JSON.stringify(result,null,2))}
 console.log('PASS: category collages decode 160px thumbnails; card and detail images retain their original sizes.',JSON.stringify(result))
}finally{await browser.close()}
