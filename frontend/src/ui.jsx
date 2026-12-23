import React,{useState,useEffect} from 'react'

export async function api(route,data) {
  const response=await fetch('/api/'+route,{
    method:data===undefined?'GET':'POST',
    headers:{'Content-Type':'application/json','X-Fama':'1'},
    body:data===undefined?undefined:JSON.stringify(data)
  })
  const body=await response.json().catch(()=>({}))
  if(!response.ok) throw Error(typeof body.detail==='string'?body.detail:
    response.status===422?'Check the form entries. Complete every required field.':'The service could not complete that request.')
  return body
}
export function useLoad(route){
  const [data,set]=useState(null),[error,fail]=useState(''),[n,again]=useState(0)
  const [loaded,mark]=useState(null)
  useEffect(()=>{
    let active=true
    fail('');set(null)
    if(route)api(route).then(x=>{if(active){mark(route);set(x)}}).catch(e=>active&&fail(e.message))
    return ()=>{active=false}
  },[route,n])
  return [loaded===route?data:null,error,()=>again(i=>i+1)]
}
export const money=n=>'₦'+n.toLocaleString('en-NG',{maximumFractionDigits:2})
export const date=d=>new Date(d.slice(0,10)+'T12:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})
export function Notice({error,children}){
  return error?<p className="notice error" role="alert">{error}</p>:children?<p className="notice" role="status">{children}</p>:null
}
const paths={
 chat:'M20 15a4 4 0 0 1-4 4H9l-6 3V7a4 4 0 0 1 4-4h9a4 4 0 0 1 4 4z M7 9h9M7 13h5',
 market:'M3 20h18M5 16v-5m6 5V8m6 8V5M3 7l6-4 4 1 7-3',
 call:'M6 3h3l2 5-3 2q1 4 6 6l2-3 5 2v3q0 3-3 3C10 21 3 14 3 6q0-3 3-3Z',
 book:'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14',
 clock:'M3 12a9 9 0 1 0 3-6L3 9M3 4v5h5m4-2v6l3 1',
 user:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 0 1 16 0',
 arrow:'M4 12h16m-6-6 6 6-6 6',up:'M12 20V4M5 11l7-7 7 7',
 mic:'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0m-7 7v4',
 menu:'M3 5h18M3 12h18M3 19h18',x:'M5 5l14 14M5 19 19 5',
 leaf:'M20 3C18 8 1 1 4 16q2 6 10 4Q22 18 20 3M3 22l12-12',
 sun:'M17 12a5 5 0 1 0-10 0 5 5 0 1 0 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
 audio:'M3 9h4l5-4v14l-5-4H3zM16 9q3 3 0 6m3-9q6 6 0 12',
 admin:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 expert:'M3 5h18v15H3zM8 3v4M16 3v4M8 13l3 3 5-6',
 pin:'M19 10q0 5-7 12Q5 15 5 10a7 7 0 1 1 14 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
 plus:'M12 4v16M4 12h16',external:'M14 3h7v7M21 3 10 14m0-9H4v15h15v-6'
}
export function Icon({name,size=20}){
  return <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8"><path d={paths[name]}/></svg>
}
export function talk(text,lang='en'){
  if(!window.speechSynthesis)return
  speechSynthesis.cancel()
  const speech=new SpeechSynthesisUtterance(text)
  speech.lang='en-NG';speech.rate=lang==='pcm'?.85:.94
  speechSynthesis.speak(speech)
}
export function Mic({onText,error}){
  const [on,set]=useState(false)
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition
  function listen(){
    if(!Recognition)return error('This browser has no voice input. Type your question instead.')
    const r=new Recognition()
    r.lang='en-NG'
    r.onresult=e=>onText(e.results[0][0].transcript)
    r.onerror=()=>error('Could not hear you. Allow microphone access or type instead.')
    r.onend=()=>set(false)
    try{r.start();set(true)}catch{error('Please try again.')}
  }
  return <button disabled={on} className="icon mic" type="button" onClick={listen} title="Dictate using browser speech recognition" aria-label="Dictate a question"><Icon name="mic"/>{on?'Listening…':''}</button>
}
export function Sources({items=[]}){
  return items.length?<div className="sources">{items.map((r,i)=><details key={r.id}>
    <summary>[{i+1}] {r.title} · {r.publisher} · {r.version}</summary>
    <p>{r.body}</p><a href={r.link} target="_blank" rel="noreferrer">Open source <Icon name="external" size={15}/></a> · Source text page {r.page}
  </details>)}</div>:null
}
export function Title({over,title,children}){
  return <div className="title"><span className="eyebrow">{over}</span><h1>{title}</h1>{children}</div>
}
export function Modal({title,close,children}){
  const ref=React.useRef()
  useEffect(()=>{const d=ref.current;d.showModal();return ()=>d.close()},[])
  return <dialog ref={ref} aria-label={title} onCancel={close}>
    <div className="row between"><h2>{title}</h2><button aria-label="Close" className="icon" onClick={close}><Icon name="x"/></button></div>
    {children}</dialog>
}
