import React,{useState} from 'react'
import {api,Icon,Notice,money,date,Sources,Title,useLoad} from './ui'

export function Expert({ctx}){
 const [items,error,reload]=useLoad('reviews')
 const [err,fail]=useState(''),[busy,wait]=useState(false),[show,toggle]=useState(false)
 async function decide(e,id){
  e.preventDefault();fail('');wait(true)
  try{await api('reviews/'+id,Object.fromEntries(new FormData(e.target)));reload()}
  catch(ex){fail(ex.message)}finally{wait(false)}
 }
 const visible=items?.filter(r=>show?r.status!=='open':r.status==='open')
 return <><Title over="Extension services" title="Expert queue"/>
  <button className="outline" onClick={()=>toggle(!show)}>{show?'View open cases':'View completed reviews'}</button>
  <Notice error={err||error}/>
  {visible?.length===0&&<p>No cases in this queue.</p>}
  {visible?.map(r=><section className="card" key={r.id}>
   <small>{date(r.updated)} · {r.status}</small>
   <h2>{r.question||'Expired phone transcript'}</h2>
   <p>{r.answer}</p><Sources items={r.sources}/>
   <p className="notice">{r.reason}</p>
   {show?<p>{r.note}</p>:<form onSubmit={e=>decide(e,r.id)}>
    <label>Decision<select name="status"><option value="resolved">Send a correction with a source</option><option value="closed">Close as out of scope</option></select></label>
    <label>Approved source<select name="citation"><option value="">Choose a source for corrections</option>{ctx.guides.map(d=><option value={d.id} key={d.id}>{d.title} · {d.version}</option>)}</select></label>
    <label>Correction or reason<textarea name="note" rows="3" minLength="4" required/></label>
    <button className="primary" disabled={busy}>Complete review</button>
   </form>}
  </section>)}
 </>
}
function AddDoc({act,busy}){
 const [err,fail]=useState('')
 async function upload(e){
  e.preventDefault()
  const form=Object.fromEntries(new FormData(e.target)),file=form.file
  if(!file.size||file.size>5000000)return fail('Choose a readable PDF or text file under 5 MB.')
  const reader=new FileReader()
  reader.onload=()=>{delete form.file;fail('');act('documents',{...form,data:reader.result.split(',')[1],filename:file.name},'Uploaded. Check the extracted text before approval.')}
  reader.onerror=()=>fail('Could not read the file.')
  reader.readAsDataURL(file)
 }
 return <details className="card"><summary>Add a guide or new edition</summary>
  <form onSubmit={upload}>
   <p>For a revision use the same title and publisher. Approval retires the previous edition automatically.</p>
   {['title','publisher','version','topic','link'].map((n,i)=><label key={n}>{['Title','Publisher','Date or version','Tags including crop or animal','HTTPS publication link'][i]}<input name={n} type={i===4?'url':'text'} required/></label>)}
   <label>Text-readable PDF or UTF-8 text<input type="file" name="file" accept=".txt,.pdf" required/></label>
   <button disabled={busy} className="primary">Upload for review</button><Notice error={err}/>
  </form>
 </details>
}
function DocumentRow({doc,act,busy}){
 const [read,set]=useState(false)
 const [chunks,err]=useLoad(read?'admin/documents/'+doc.id:null)
 return <div className="card">
  <div className="row between wrap"><span className="tag">{doc.status}</span><small>{doc.chunks} passages</small></div>
  <h2>{doc.title}</h2><p>{doc.publisher} · {doc.version} · {doc.topic}</p>
  <div className="row wrap"><a href={doc.link} target="_blank" rel="noreferrer">Publication <Icon name="external" size={16}/></a>
   <button className="outline" onClick={()=>set(!read)}>{read?'Hide text':'Review text'}</button>
   {doc.status!=='retired'&&<button disabled={busy} className="plain danger" onClick={()=>{if(confirm('Retire this version from new searches?'))act('documents/'+doc.id+'/retired')}}>Retire</button>}
  </div>
  {read&&<><Notice error={err}/>{chunks?.map(p=><details key={p.seq}><summary>Page {p.page} · Passage {p.seq+1}</summary><p>{p.body}</p></details>)}
   {chunks?.length>0&&<button className="primary" disabled={busy} onClick={()=>{if(confirm('Have you checked the text, publisher, reuse rights and permission for model processing? This replaces the current approved edition.'))act('documents/'+doc.id+'/approved')}}>{doc.status==='approved'?'Reindex edition':'Approve this edition'}</button>}</>}
 </div>
}
function Catalog({data,act,busy}){
 const [kind,set]=useState('commodity')
 return <section className="card">
  <h2>Reference data</h2>
  <form onSubmit={e=>{e.preventDefault();act('catalog',Object.fromEntries(new FormData(e.target)))}}>
   <label>Type<select name="kind" value={kind} onChange={e=>set(e.target.value)}>{['commodity','market','state','unit'].map(k=><option key={k}>{k}</option>)}</select></label>
   {kind==='commodity'&&<label>Class<select name="parent"><option>crop</option><option>livestock</option></select></label>}
   {kind==='market'&&<label>State<select name="parent">{data.filter(d=>d.kind==='state'&&d.active).map(d=><option key={d.id}>{d.label}</option>)}</select></label>}
   {kind!=='unit'&&<><label>Name<input name="label" required maxLength={75}/></label><button className="primary" disabled={busy}>Add entry</button></>}
  </form>
  <p>Disable outdated entries to preserve past records. Add their replacements separately. Units have fixed conversions.</p>
  {data.filter(d=>d.kind===kind).map(d=><div className="row between line" key={d.id}>
   <span>{d.label} {d.parent?' · '+d.parent:''}</span>
   <button className="plain" disabled={busy} onClick={()=>act('catalog/'+d.id)}>{d.active?'Disable':'Enable'}</button></div>)}
 </section>
}
export function Admin({ctx,refresh}){
 const [a,error,reload]=useLoad('admin')
 const [tab,set]=useState('Overview'),[err,fail]=useState(''),[notice,note]=useState(''),[busy,wait]=useState(false)
 async function act(route,data={},success='Saved.'){
  wait(true);fail('');note('')
  try{const r=await api('admin/'+route,data);note(r.state||success);await refresh();reload()}
  catch(e){fail(e.message)}finally{wait(false)}
 }
 const total=(a?.events||[]).filter(r=>r.channel!=='market').reduce((n,r)=>n+r.n,0)
 const declined=(a?.events||[]).filter(r=>r.kind==='referral').reduce((n,r)=>n+r.n,0)
 const calls=a?.calls.reduce((n,r)=>n+r.n,0)
 return <>
  <Title title="Admin desk" over="Operations"/>
  <div className="row wrap tabs">{['Overview','Documents','Price reports','Catalogue','Activity'].map(t=><button key={t} className={t===tab?'primary':'outline'} onClick={()=>{set(t);fail('');note('')}}>{t}</button>)}</div>
  <Notice error={err||error}>{busy?'Working…':notice}</Notice>
  {a&&tab==='Overview'&&<>
   <div className="tiles">{[['Questions',total],['Referred',total?Math.round(100*declined/total)+'%':'—'],['Mean rating',a.ratings.n?Number(a.ratings.average).toFixed(1)+' / 5':'—'],['Calls',calls],['Open cases',a.queue],['Approved guides',ctx.guides.length]].map(([label,val])=>
    <div className="card" key={label}><small>{label}</small><div className="big">{val}</div></div>)}</div>
   <div className="card"><h2>Service status</h2><p>{a.backend} · {ctx.ai?'AI configured':'Excerpt mode'} · {a.reranker?'Cohere configured':'Local ranking'}</p>
    {a.calls.map((c,i)=><p key={i}>{c.n} calls · consent {c.consent} · SMS {c.sms||'not requested'}</p>)}
    <button className="outline" disabled={busy} onClick={()=>act('sync')}>Sync market prices</button>
    {a.syncs.map((s,i)=><p key={i}>{s.finished} · {s.source} · {s.state} · {s.added} rows</p>)}
   </div>
  </>}
  {a&&tab==='Documents'&&<><AddDoc {...{act,busy}}/>{a.docs.map(doc=><DocumentRow key={doc.id} {...{doc,act,busy}}/>)}</>}
  {a&&tab==='Price reports'&&<>
   {!a.reports.length&&<p>No farmer reports yet.</p>}
   {a.reports.map(p=><section key={p.id} className="card"><small>{p.status} · {date(p.observed)}</small><h2>{p.commodity} · {money(p.kobo/100)} / {p.unit}</h2>
    <p>{p.market}, {p.state} · {p.note}</p>
    {['pending','flagged'].includes(p.status)&&<div className="row wrap">{['approved','flagged','rejected'].map((v,i)=>
     <button className="outline" key={v} disabled={busy} onClick={()=>act('reports/'+p.id+'/'+v)}>{['Approve','Flag','Reject'][i]}</button>)}</div>}</section>)}
  </>}
  {a&&tab==='Catalogue'&&<Catalog data={a.catalog} {...{act,busy}}/>}
  {a&&tab==='Activity'&&<section className="card"><h2>Recent changes</h2>{a.audit.length===0&&<p>No changes yet.</p>}{a.audit.map((x,i)=><p className="line" key={i}>{x.at} · {x.event} · {x.target} · by {x.actor.slice(0,10)}</p>)}</section>}
 </>
}
