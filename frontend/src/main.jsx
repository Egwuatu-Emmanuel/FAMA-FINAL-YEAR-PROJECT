import React,{useState,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {api,date,Icon,Mic,Modal,Notice,Sources,talk,Title,useLoad} from './ui'
import {Market,MarketPeek} from './Market'
import {Admin,Expert} from './Staff'
import Landscape from './Landscape'
import './style.css'

function Account({ctx,reload,close}){
 const [mode,modeSet]=useState('login'),[phone,num]=useState(''),[password,pw]=useState(''),[code,otp]=useState(''),[demo,preview]=useState('')
 const [busy,wait]=useState(false),[error,fail]=useState('')
 async function act(role){
  fail('');wait(true)
  try{
   if(role) await api('auth/demo/'+role,{})
   else if(mode==='register'){
    const r=await api('auth/register',{phone,password})
    modeSet('verify');preview(r.demo_code);return
   }else{
    if(mode==='verify') await api('auth/verify',{phone,code})
    await api('auth/login',{phone,password})
   }
   await reload();close()
  }catch(e){fail(e.message)}finally{wait(false)}
 }
 return <Modal title={{register:'Create an account',login:'Sign in to FAMA',verify:'Verify your number'}[mode]} close={close}>
  {ctx.demo&&<p className="notice">Local demo. Use fictional details. No SMS will be sent.</p>}
  <form onSubmit={e=>{e.preventDefault();act()}}>
   {mode==='verify'?<><p>{demo?'Your demo code is '+demo:'We sent a six-digit code to '+phone+'.'}</p>
    <label>One-time code<input autoComplete="one-time-code" inputMode="numeric" value={code} onChange={e=>otp(e.target.value)} required/></label></>:<>
    <label>Mobile number<input type="tel" placeholder="0801 234 5678" autoComplete="tel" value={phone} onChange={e=>num(e.target.value)} required/></label>
    <label>Password<input type="password" placeholder="At least 10 characters" autoComplete={mode==='login'?'current-password':'new-password'} value={password} onChange={e=>pw(e.target.value)} required minLength="10"/></label></>}
   <Notice error={error}/>
   <button className="primary" disabled={busy}>{mode==='login'?'Sign in':mode==='register'?'Get verification code':'Verify & sign in'}</button>
   <button className="plain" type="button" onClick={()=>{modeSet(mode==='login'?'register':'login');fail('')}}>{mode==='login'?'Create a farmer account':'Back to sign in'}</button>
  </form>
  {ctx.demo&&mode==='login'&&<><hr/><p>Explore a demo workspace</p><div className="row">{['farmer','expert','admin'].map(r=><button className="outline cap" key={r} disabled={busy} onClick={()=>act(r)}>{r}</button>)}</div></>}
 </Modal>
}

function Reply({msg,go}){
 const [report,edit]=useState(false),[status,set]=useState(''),[err,fail]=useState('')
 async function submit(data){
  try{await api('feedback/'+msg.id,data);fail('');set(data.report?'Sent to the expert queue.':'Thanks for rating this reply.');edit(false)}
  catch(e){fail(e.message)}
 }
 return <article className="reply">
  <div className="bubble">{msg.question}</div>
  <div className="card">
   <div className="row"><img src="/sprout.svg" width="32" alt="FAMA"/><span className="eyebrow">{{referral:'Expert advice recommended',answer:'Source-based answer',excerpt:'Guide excerpt',price:'Market lookup'}[msg.kind]}</span></div>
   <p className="answer">{msg.answer}</p>
   {msg.kind==='excerpt'&&<small>Showing the matching guide text. The original language may differ from your selection.</small>}
   <Sources items={msg.sources}/>
   {msg.correction&&<p className="notice">Expert update · {msg.correction} {msg.correction_link&&<a href={msg.correction_link} target="_blank" rel="noreferrer">{msg.correction_title}</a>}</p>}
   <div className="row wrap">
    {window.speechSynthesis&&<button className="plain" onClick={()=>talk(msg.answer,msg.lang)}><Icon name="audio"/>Listen</button>}
    {msg.kind==='price'?<button className="plain" onClick={()=>go('market')}>View markets</button>:null}
    <button className="plain" onClick={()=>edit(!report)}>{msg.kind==='referral'?'Ask an expert':'Report an issue'}</button>
    <div className="row stars" role="group" aria-label="Rate this answer">{[1,2,3,4,5].map(n=><button aria-label={'Rate '+n+' out of 5'} onClick={()=>submit({rating:n})} key={n}>☆</button>)}</div>
   </div>
   {report&&<form onSubmit={e=>{e.preventDefault();submit({report:e.target.elements.reason.value})}}>
    <label>Share this question and reply with an expert<textarea name="reason" maxLength={500} required defaultValue={msg.kind==='referral'?'Please review this question.':''}/></label>
    <small>Signed-in users can find corrections in History. Guests can submit a report but cannot retrieve it later.</small>
    <button className="primary">Send for review</button>
   </form>}
   <Notice error={err}>{status}</Notice>
  </div>
 </article>
}

function Ask({ctx,go,language,rows,update,session}){
 const [q,type]=useState(''),[busy,wait]=useState(false),[err,fail]=useState('')
 const end=useRef(null)
 const pidgin=language==='pcm'
 const samples=pidgin?['How I go space maize?','How I fit store rice?','How much be maize per kg in Kano?']:['How far apart should I plant maize rows?','How do I store rice?','Price of maize per kg in Kano']
 async function send(question){
  if(!question.trim()||busy)return
  wait(true);fail('')
  const current=session.current
  try{const msg=await api('ask',{question,language});if(current===session.current){update(old=>[...old,msg]);type('')}}
  catch(e){fail(e.message)}finally{wait(false)}
 }
 useEffect(()=>{if(rows.length)end.current?.scrollIntoView({block:'nearest'})},[rows])
 return <>
  {rows.length===0?<section className="hero">
   <Landscape/>
   <div className="heroCopy"><div className="eyebrow"><Icon name="sun"/> Farm advisory</div>
    <h1>{pidgin?'Wetin you wan know about your farm?':'What’s happening on your farm?'}</h1>
    <p>{pidgin?'Ask for English or Nigerian Pidgin.':'Ask a question in English or Nigerian Pidgin.'}</p></div>
  </section>:<>
    <div className="row between"><h2>Farm conversation</h2><button className="outline" onClick={()=>update([])}><Icon name="plus"/>New chat</button></div>
    {rows.map(m=><Reply key={m.id} msg={m} go={go}/>)}
   </>}
  <form className="composer" onSubmit={e=>{e.preventDefault();send(q)}}>
    <textarea aria-label="Your farming question" value={q} onChange={e=>type(e.target.value)} disabled={busy} maxLength="500" rows="2"
      onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send(q)}}}
      placeholder={pidgin?'Ask your question here…':'Ask about a crop, livestock or market price…'}/>
    <div className="row between"><div className="row"><Mic error={fail} onText={type}/><small>{q.length}/500</small></div>
     <button className="primary" disabled={!q.trim()||busy}>{busy?'Checking…':'Ask FAMA'} <Icon name="up" size={18}/></button></div>
  </form>
  <Notice error={err}/>
  <div ref={end}/>
  {!rows.length?<><div className="ideas row wrap">{samples.map(s=><button key={s} disabled={busy} onClick={()=>send(s)}>{s}</button>)}</div>
    <div className="tiles"><MarketPeek go={go}/>
    <section className="card guidance"><div className="row between"><div className="badge"><Icon name="book"/></div><small>{ctx.guides.length} guides</small></div>
      <h2>Field library</h2><p>Read the sources behind your advice, from planting to harvest.</p><button className="plain" onClick={()=>go('book')}>Browse guides <Icon name="arrow"/></button></section></div></>:null}
  <p className="foot">Check the cited guidance with a local extension worker. Avoid entering personal information.</p>
 </>
}

function Call({ctx}){
 const [reply,set]=useState(null),[value,type]=useState(''),[busy,wait]=useState(false),[err,fail]=useState('')
 const sid=useRef(null)
 async function step(text=''){
  if(!reply||reply.stage==='end')sid.current=crypto.randomUUID()
  wait(true);fail('')
  try{
   const r=await api('simulator',{key:sid.current,value:text,nonce:reply?.stage==='end'?'':reply?.nonce||''})
   set(r);type('');talk(r.speech)
  }catch(e){fail(e.message);set(null)}finally{wait(false)}
 }
 useEffect(()=>()=>window.speechSynthesis?.cancel(),[])
 const active=reply&&reply.stage!=='end'
 return <><Title over="Voice advisory" title="Talk to FAMA"/>
  <div className="card narrow"><div className="badge"><Icon name="call"/></div>
   <h2>{ctx.demo?'Practice a phone call':'FAMA helpline'}</h2>
   {ctx.demo?<><p>This simulator uses the call menu with browser speech. Type or dictate a reply and confirm it. No phone charges or real SMS. Browser dictation may use an external speech service.</p>
    {reply&&<p role="status" className="notice">{reply.speech}</p>}
    {active?<><div className="row wrap">{[1,2,3,4,9].map(n=><button key={n} className="outline" disabled={busy} onClick={()=>step(String(n))}>{n}</button>)}</div>
      <form onSubmit={e=>{e.preventDefault();step(value)}}>
       <label>Your reply<input value={value} onChange={e=>type(e.target.value)} placeholder="Speak or type here" required/></label>
       <div className="row wrap"><Mic onText={type} error={fail}/><button className="primary" disabled={busy}>Send reply</button>
       <button type="button" className="plain danger" disabled={busy} onClick={()=>step('stop')}>End call</button></div>
      </form></>:<button className="primary" disabled={busy} onClick={()=>step()}>Start demo call</button>}</>:
    ctx.phone?<><p>Call the number, pick your language, then listen and confirm your question. Network charges may apply.</p><a className="primary" href={'tel:'+ctx.phone}>{ctx.phone}</a></>:<p>The phone number has not been connected yet. You can use Ask FAMA.</p>}
    <Notice error={err}/>
  </div></>
}

function History({go,login,user}){
 const [data,error]=useLoad(user?'history':null)
 return <><Title title="Your questions" over="History"/>
 {!user?<section className="card"><h2>Keep your replies in one place</h2><p>Sign in to save questions and receive expert corrections. Guest conversations disappear on reload.</p><button className="primary" onClick={login}>Sign in</button></section>:
 data?.length===0?<p>No saved questions yet.</p>:data?.map(m=><Reply key={m.id} msg={m} go={go}/>)}
 <Notice error={error}/></>
}
function Guides({ctx}){
 return <><Title over="Sources" title="Field library"><p>{ctx.demo?'Training notes link to the original publications. These examples are for practice.':'Approved publications used for advice.'}</p></Title>
 <div className="tiles">{ctx.guides.map(d=><section className="card" key={d.id}><span className="eyebrow">{d.publisher}</span>
  <h2>{d.title}</h2><p>{d.version}</p><a target="_blank" rel="noreferrer" href={d.link}>Open publication <Icon name="external" size={16}/></a></section>)}</div>
 {!ctx.guides.length&&<p>No sources have been approved yet.</p>}</>
}

function App(){
 const [ctx,set]=useState(),[page,select]=useState('chat'),[show,toggle]=useState(false),[menu,open]=useState(false),[error,fail]=useState('')
 const [language,choose]=useState('auto'),[rows,update]=useState([])
 const session=useRef(0)
 function go(p){select(p);open(false);window.scrollTo(0,0)}
 async function reload(reset=true){
  try{let next=await api('start');set(next);fail('')
   if(reset){session.current++;window.speechSynthesis?.cancel();update([]);go(['admin','expert'].includes(next.user?.role)?next.user.role:'chat')}}
  catch(e){fail(e.message)}
 }
 useEffect(()=>{reload()},[])
 if(!ctx)return <main><Notice error={error}>Opening FAMA…</Notice>{error&&<button onClick={()=>reload()}>Try again</button>}</main>
 const role=ctx.user?.role
 const nav={chat:'Ask FAMA',market:'Market prices',call:'Voice calls',book:'Field library',clock:'History'}
 if(role==='admin')nav.admin='Admin desk'
 if(role==='expert')nav.expert='Expert queue'
 const login=()=>toggle(true)
 return <div className="shell">
  {menu&&<button aria-label="Dismiss menu" className="scrim" onClick={()=>open(false)}/>}
  <aside className={menu?'shown':''}>
   <button className="logo" onClick={()=>go('chat')}><img alt="" width="44" src="/sprout.svg"/>FAMA</button>
   <nav>{Object.entries(nav).map(([key,label])=><button key={key} className={page===key?'current':''} aria-current={page===key?'page':undefined} onClick={()=>go(key)}>
    <Icon name={key}/>{label}</button>)}</nav>
   <div className="asideBottom">{ctx.demo&&<div className="demo"><span>Local demo</span><p>Practice guidance and sample prices only.</p></div>}
    <small>Farmer Advisory and<br/>Market Assistant · Nigeria</small></div>
  </aside>
  <div className="work">
   <header><div className="row"><button className="icon mobile" aria-label="Menu" onClick={()=>open(true)}><Icon name="menu"/></button>
    <strong>{nav[page]}</strong></div>
    <div className="row"><label className="language"><Icon name="globe" size={18}/><select value={language} onChange={e=>choose(e.target.value)} aria-label="Advisory language">
      <option value="auto">Auto</option><option value="en">English</option><option value="pcm">Pidgin</option>
     </select></label>
     {ctx.user?<button className="outline" onClick={async()=>{try{await api('logout',{});reload()}catch(e){fail(e.message)}}}><span className="desktop cap">{role} · </span>Sign out</button>:
     <button className="outline" onClick={login}><Icon name="user" size={17}/>Sign in</button>}</div>
   </header>
   <main>
    {ctx.demo&&<div className="mobileNote">Local demo · Practice data only</div>}
    <Notice error={error}/>
    {page==='chat'&&<Ask key={ctx.user?.id||'guest'} {...{ctx,go,language,rows,update,session}}/>}
    {page==='market'&&<Market {...{ctx,login}}/>}
    {page==='call'&&<Call ctx={ctx}/>}
    {page==='book'&&<Guides ctx={ctx}/>}
    {page==='clock'&&<History user={ctx.user} login={login} go={go}/>}
    {page==='admin'&&role==='admin'&&<Admin ctx={ctx} refresh={()=>reload(false)}/>}
    {page==='expert'&&role==='expert'&&<Expert ctx={ctx}/>}
   </main>
  </div>
  {show&&<Account ctx={ctx} reload={reload} close={()=>toggle(false)}/>}
 </div>
}
createRoot(document.getElementById('root')).render(<App/>)
