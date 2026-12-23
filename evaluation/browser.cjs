// Playwright sends every API request through an isolated ASGI test client.
const {chromium}=require('playwright')
const {spawn}=require('node:child_process')
const {createInterface}=require('node:readline')
const assert=require('node:assert/strict')
const path=require('node:path')

async function test(browser,width){
 const proc=spawn(process.env.FAMA_PYTHON||'python',['-u','evaluation/browser_api.py'],{
  windowsHide:true,env:{...process.env,FAMA_MODE:'demo',PYTHONUTF8:'1'},stdio:['pipe','pipe','inherit']})
 const pending=[],errors=[]
 createInterface({input:proc.stdout}).on('line',l=>pending.shift()(JSON.parse(l)))
 const send=(path,data)=>new Promise(resolve=>{
  pending.push(resolve)
  proc.stdin.write(JSON.stringify([path,data])+'\n')
 })
 const dist=path.resolve('frontend/dist')
 const p=await browser.newPage({viewport:{width,height:850},serviceWorkers:'block'})
 p.setDefaultTimeout(6500)
 p.on('pageerror',e=>errors.push(e.message))
 await p.addInitScript(()=>{Object.defineProperty(window,'speechSynthesis',{value:undefined})})
 await p.route('**/*',async route=>{
  const u=new URL(route.request().url())
  if(u.origin!=='https://fama.test')return route.abort()
  if(u.pathname.startsWith('/api/')){
   const json=await send(u.pathname+u.search,route.request().postDataJSON())
   if(json.test_error)errors.push(json.test_error)
   return route.fulfill({json})
  }
  const file=path.resolve(dist,u.pathname==='/'?'index.html':u.pathname.slice(1))
  if(!file.startsWith(dist+path.sep))return route.abort()
  await route.fulfill({path:file})
 })
 const button=name=>p.getByRole('button',{name,exact:true}).click()
 const has=t=>p.getByText(t,{exact:false}).first().waitFor()
 const nav=async name=>{if(width<=900)await button('Menu');await p.getByRole('navigation').getByText(name,{exact:true}).click()}
 const sign=async role=>{await button('Sign in');await button(role);await has('Sign out')}
 const logout=async()=>{await p.getByRole('button',{name:/sign out/i}).click();await has('Sign in')}
 const fits=async name=>{assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' overflow')
  if(process.env.FAMA_SHOTS)await p.screenshot({path:path.join(process.env.FAMA_SHOTS,name+width+'.png'),fullPage:true})}
 try{
  await p.goto('https://fama.test/')
  await has('Dawanau');await fits('home')
  await button('How far apart should I plant maize rows?')
  await has('75 cm')
  await p.locator('summary').first().click()
  await button('Rate 5 out of 5');await has('Thanks for rating')
  await fits('chat')
  await sign('farmer')
  await p.locator('.composer textarea').fill('What pesticide dose is safe?')
  await p.locator('.composer button.primary').click()
  await button('Ask an expert');await button('Send for review');await has('Sent to the expert queue')
  await nav('Market prices');await has('Comparable observations');await fits('prices')
  await button('Report a price')
  await p.getByRole('combobox',{name:'Market',exact:true}).selectOption('Dawanau')
  await p.locator('[name=ngn]').fill('876')
  await button('Submit report');await has('Report sent')
  await logout();await sign('expert');await has('Please review this question')
  await p.locator('select[name=citation]').selectOption({index:1})
  await p.locator('textarea[name=note]').fill('Please contact your extension worker.')
  await button('Complete review');await has('No cases')
  await logout();await sign('admin');await has('Service status');await fits('admin')
  await button('Price reports');await button('Approve');await has('approved')
  await button('Documents');await has('Review text');await button('Catalogue');await has('Reference data')
  await logout();await sign('farmer');await nav('History');await has('Expert update')
  await nav('Voice calls');await button('Start demo call');await has('Welcome to FAMA')
  await button('1');await has('May we keep');await button('2');await has('What would you')
  await p.getByLabel('Your reply').fill('How do I store rice?')
  await button('Send reply');await has('I heard');await button('1');await has('IRRI')
  await button('3');await has('SMS simulated');await fits('phone')
  await button('End call');await has('Goodbye')
  assert.deepEqual(errors,[])
  console.log('PASS',width,'chat, feedback, market, expert, admin, history and phone')
 }catch(e){
   console.log('Errors',errors,'screen',(await p.locator('body').innerText()).slice(-580));throw e
 }finally{proc.stdin.end();await p.close()}
}
;(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.FAMA_BROWSER||undefined})
 try{for(const w of [1366,360])await test(browser,w)}finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,650));process.exitCode=1})
