import React,{useState} from 'react'
import {api,Icon,Notice,money,date,useLoad,Title} from './ui'

function Chart({points,mini=false}){
 if(!points?.length)return null
 const values=points.map(p=>p.ngn)
 const lo=Math.min(...values),hi=Math.max(...values)
 const xy=values.map((n,i)=>[4+352*i/(values.length-1),hi===lo?53:95-84*(n-lo)/(hi-lo)])
 const line=xy.map(p=>p.join(',')).join(' ')
 const graph=<svg viewBox="0 0 360 108" className={mini?'spark':'chart'} role="img" aria-label={'Price trend in naira. '+points.map(p=>p.observed+' '+p.ngn).join(', ')}>
   <defs><linearGradient id="wash" x2="0" y2="1"><stop stopColor="#82ba45" stopOpacity=".37"/><stop offset="1" stopColor="#82ba45" stopOpacity="0"/></linearGradient></defs>
   <polygon fill="url(#wash)" points={'4,106 '+line+' 356,106'}/>
   <polyline points={line} stroke="#33784a" strokeWidth={mini?6:2.4} strokeLinejoin="round" fill="none"/>
   {xy.map(([x,y],i)=><circle key={x} cx={x} cy={y} r={mini?0:3} fill="#28613d"><title>{points[i].observed} · {money(values[i])}</title></circle>)}
 </svg>
 return mini?graph:<div className="trend">
   <div className="row between"><strong>Comparable observations</strong><small>{money(lo)} – {money(hi)}</small></div>
   {graph}
   <div className="row between"><small>{date(points[0].observed)}</small><small>{date(points.at(-1).observed)}</small></div>
   <details><summary>Show dated prices</summary>{points.map(p=><div key={p.id} className="row between line"><span>{date(p.observed)}</span>{money(p.ngn)}</div>)}</details>
 </div>
}
export function MarketPeek({go}){
 const [data,error]=useLoad('prices?commodity=Maize&unit=kg&state=Kano')
 const p=data?.price
 return <section className="card peek">
   <div className="row between"><div className="badge"><Icon name="market"/></div><small>{p?p.source:'Price lookup'}</small></div>
   <h2>Maize · Kano</h2>
   {p?<><div className="row between"><div><strong className="big">{money(p.ngn)}</strong> / kg</div><Chart mini points={data.trend}/></div>
    <small>{data.status==='stale'?'Older record · ':''}{p.market} · {date(p.observed)}</small></>:
    <p>{error||(data?'No approved observation yet.':'Checking market…')}</p>}
   <button className="plain" onClick={()=>go('market')}>Explore prices <Icon name="arrow"/></button>
 </section>
}
export function Market({ctx,login}){
 const list=k=>ctx.catalog.filter(r=>r.kind===k)
 const [report,toggle]=useState(false)
 const [c,setC]=useState(list('commodity').find(x=>x.label==='Maize')?.label||list('commodity')[0]?.label||'')
 const [u,setU]=useState('kg'),[s,setS]=useState(list('state').find(x=>x.label==='Kano')?.label||list('state')[0]?.label||'')
 const [m,setM]=useState(''),[sent,ok]=useState(''),[err,fail]=useState(''),[busy,wait]=useState(false)
 const animal=x=>list('commodity').find(i=>i.label===x)?.parent==='livestock'
 const [data,error]=useLoad(!report&&c&&s?'prices?'+new URLSearchParams({commodity:c,unit:u,state:s,market:m}):null)
 const p=data?.price
 function change(k,v){
  ok('');fail('')
  if(k==='commodity'){setC(v);setU(animal(v)?'head':'kg')}
  if(k==='unit')setU(v)
  if(k==='state'){setS(v);setM('')}
  if(k==='market')setM(v)
 }
 function field(k,label,val,options){
  return <label>{label}<select value={val} required={report} onChange={e=>change(k,e.target.value)}>
   {k==='market'&&<option value="">{report?'Choose a market':'All markets'}</option>}
   {options.map(o=><option key={o.id}>{o.label}</option>)}
  </select></label>
 }
 async function submit(e){
  e.preventDefault();if(!report||busy||ctx.user?.role!=='farmer')return
  wait(true);fail('');ok('')
  let form=e.target
  try{await api('reports',{commodity:c,unit:u,state:s,market:m,...Object.fromEntries(new FormData(form))})
   ok('Report sent for moderation. It will appear only after approval.');form.reset()}
  catch(ex){fail(ex.message)}finally{wait(false)}
 }
 return <>
  <Title title="Market prices" over="Crops & livestock"><p>Check a dated observation or report what you saw at the market.</p></Title>
  <div className="row wrap tabs">{['Find a price','Report a price'].map((t,i)=><button key={t} className={i===+report?'primary':'outline'} onClick={()=>{toggle(!!i);fail('');ok('')}}>{t}</button>)}</div>
  <div className="tiles">
  <form className="card" onSubmit={submit}>
   {field('commodity','Commodity',c,list('commodity'))}
   {field('unit','Unit',u,list('unit').filter(x=>(x.label==='head')===animal(c)))}
   {field('state','State / FCT',s,list('state'))}
   {field('market','Market',m,list('market').filter(x=>x.parent===s))}
   {!report?<small>Results update as you choose. All markets shows the latest single observation in the state.</small>:
    ctx.user?.role==='farmer'?<>
     <label>Amount in naira<input name="ngn" type="number" min=".01" step=".01" required/></label>
     <label>Date observed<input name="observed" type="date" defaultValue={ctx.today} max={ctx.today} required/></label>
     <label>Optional note<textarea name="note" maxLength="300" rows="2"/></label>
     <button className="primary" disabled={busy}>Submit report</button>
     <Notice error={err}>{sent}</Notice></>:<button type="button" className="primary" onClick={login}>Sign in as a farmer to report</button>}
  </form>
  {report?<div className="card"><h2>What happens next?</h2><p>An administrator checks the market, unit and observation date before the price becomes visible. Leave names and phone numbers out of your note.</p></div>:
  <section className="card" aria-live="polite">
   {p?<><div className="row between wrap"><span className="tag">{p.source}</span><span className="eyebrow">{data.age} days old</span></div>
    {data.status==='stale'&&<Notice>Older record only. No recent price is available.</Notice>}
    {data.fallback&&<Notice>Showing a different market in the same state.</Notice>}
    <h2>{p.commodity}</h2>
    <div><span className="big">{money(p.ngn)}</span> / {p.display_unit}</div>
    <p><Icon name="pin" size={16}/> {p.market}, {p.state} · {date(p.observed)}</p>
    {p.unit!==u&&<small>By weight from {money(p.kobo/100)} per {p.unit}. Packaging charges excluded.</small>}
    <small>Retrieved {date(p.fetched)} {p.link&&<a href={p.link} target="_blank" rel="noreferrer">View source</a>}</small>
    {data.trend.length?<Chart points={data.trend}/>:<p>At least three dates from the same market, source and original unit are needed for a trend.</p>}
   </>:<Notice error={error}>{data?'No approved price is available. Try another market or state.':'Checking prices…'}</Notice>}
  </section>}
  </div>
 </>
}
