import React from 'react'
// Original illustration. Paths stay local so the chat can load without an image CDN.
export default function Landscape(){
 return <svg viewBox="0 0 550 280" preserveAspectRatio="xMaxYMax slice" className="landscape" aria-hidden="true">
  <defs>
    <linearGradient id="sky" x1="0" x2="0" y2="1"><stop stopColor="#b8d8ad"/><stop offset=".82" stopColor="#ffdf9b"/></linearGradient>
    <linearGradient id="fade"><stop stopColor="#164939"/><stop offset="1" stopColor="#164939" stopOpacity="0"/></linearGradient>
    <g id="tree"><path d="M-4 0l2-36-17-20 17 13 3-18 2 21 19-21L4-33 6 0" fill="#214938"/>
    <path d="M-46-54Q-63-69-30-72Q-24-89-2-82Q13-91 28-75Q54-74 48-62Q44-55 20-55Q4-51-9-55Q-34-48-46-54" fill="#21523b"/>
    <path d="M-48-65Q-41-72-30-72Q-24-89-2-82Q13-91 28-75Q4-66-12-72Q-27-62-48-65" fill="#437649"/></g>
    <g id="plants"><path d="M0 0Q-3-28 4-56Q9-31 3-24Q5-42 22-45L3-15Q-4-36-18-37L0-11Q-11-27-23-17L0 0Q19-24 27-23L3 0Z"/></g>
  </defs>
  <path fill="url(#sky)" d="M0 0h550v280H0z"/>
  <circle cx="365" cy="96" r="58" fill="#fff1b4"/>
  <path fill="#ffedbc" d="M140 68q8-12 43-10 2-14 31-11 11-23 46-4 28-5 43 13l23 4Z M411 91l33-7q11-11 28-6 18-21 52-7l30 9Z"/>
  <path stroke="#476945" strokeWidth="2" fill="none" d="M308 36q7-4 12 3 5-8 12-6m-48-7q6-2 9 3 3-6 9-5m47 29q5-3 10 3 5-6 10-4"/>
  <path fill="#a3b66c" d="M0 140Q90 80 210 116T410 105T560 85V280H0Z"/>
  <path fill="#6f9658" d="M0 174Q180 81 370 153L550 116V280H0Z"/>
  <path fill="#376f4b" d="M0 163Q101 121 245 160Q341 185 426 134L550 109V280H0Z"/>
  <path fill="#d3ce68" d="M0 160Q284 181 550 126V280H0Z"/>
  <g transform="translate(337 160)"><path fill="#ffdd97" d="M-23 0v-26h43V0"/><path fill="#aa5c38" d="M-34-23l33-22 32 21z"/><path d="M-8 0v-17H3V0M10-17h7v9h-7" fill="#64442b"/></g>
  <use href="#tree" transform="translate(282 164) scale(.57)"/>
  <use href="#tree" transform="translate(473 150) scale(1.04)"/>
  <path fill="#9cb44f" d="M40 160Q277 162 550 254V280H0Z"/>
  <path fill="#508742" d="M0 193Q196 155 550 271v9H0Z"/>
  <path fill="#f6c063" d="M0 192Q200 129 550 228V280Q220 161 0 203"/>
  <path fill="#759a40" d="M550 155Q348 157 168 280H550Z"/>
  {Array.from({length:9},(_,i)=><path key={i} fill={i%2?'#9ab648':'#488045'} d={'M550 '+(158+6*i)+' Q390 '+(165+5*i)+' '+(162+i*54)+' 280h32Q400 '+(174+6*i)+' 550 '+(161+6*i)}/>)}
  <path fill="#285f40" d="M0 178Q208 158 430 280H0Z"/>
  <path fill="#163f33" d="M0 246Q197 191 330 280H0Z"/>
  {[0,1,2,3,4,5,6,7].map(i=><use key={i} href="#plants" fill={i%2?'#255d3a':'#184e36'} transform={'translate('+(344+32*i)+' 288) scale('+(i*.085+.48)+')'}/>)}
  <path fill="url(#fade)" d="M0 0h210v280H0z"/>
 </svg>
}
