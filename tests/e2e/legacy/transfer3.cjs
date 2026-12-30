const {chromium}=require('playwright-core'),assert=require('node:assert/strict')
;(async()=>{const b=await chromium.launch({channel:'chrome'}),base='http://127.0.0.1:18643'
async function setup(){
 const c=await b.newContext();const p=await c.newPage()
 p.setDefaultTimeout(9000);p.on('dialog',d=>d.accept());await p.goto(base+'/field.html')
 await p.fill('#pass','QA test USB 3 only');await p.click('#unlock');await p.waitForSelector('#list button');await p.waitForSelector('#desk:not([inert])')
 return p}
try{
 const a=await setup(),z=await setup()
 await a.context().setOffline(true)
 await a.fill('#query','QA-6');await a.locator('#list button').first().click()
 await a.fill('#num','1');await a.click('#form button');await a.waitForSelector('#queue button')
 await a.locator('summary').click()
 const download=a.waitForEvent('download');await a.click('#save');const f=await (await download).path()
 await z.locator('summary').click()
 await z.setInputFiles('#load',f);await z.waitForSelector('#queue button');await z.click('#sync')
 await z.waitForSelector('#queue button',{state:'detached'})
 await a.context().setOffline(false);await a.click('#sync')
 await a.waitForSelector('#queue button',{state:'detached'})
 const r=await z.request.post(base+'/api/search',{headers:{origin:base},data:{q:'QA-6'}})
 assert.equal((await r.json()).items[0].qty,6)
 console.log('PASS encrypted transfer between contexts, replay after reconnect')
}finally{await b.close()}})()
