"use strict";
const positive=n=>{if(n<=0)throw Error('Positive value required / Pozitif değer gerekli');return n};
const nonneg=n=>{if(n<0)throw Error('Nonnegative value required / Negatif değer olamaz');return n};
const range=(n,min,max)=>{if(n<min||n>max)throw Error('Value out of range / Değer aralık dışında');return n};
const textLocale=()=>globalThis.NovaLocale?.lang||'tr';
function wordFrequency(s){const counts=new Map();for(const x of new Intl.Segmenter(textLocale(),{granularity:'word'}).segment(s)){if(x.isWordLike){let w=x.segment.toLocaleLowerCase(textLocale());counts.set(w,(counts.get(w)||0)+1);}}return JSON.stringify(Object.fromEntries([...counts].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0],textLocale()))));}
function decodeEntities(s){const named={amp:'&',lt:'<',gt:'>',quot:'"',apos:"'"};return s.replace(/&(#(?:x[0-9a-f]+|[0-9]+)|amp|lt|gt|quot|apos);/gi,(m,v)=>{if(v[0]!=='#')return named[v.toLowerCase()];let n=v[1].toLowerCase()==='x'?parseInt(v.slice(2),16):parseInt(v.slice(1),10);return n>0x10ffff||n<1||(n>=0xd800&&n<=0xdfff)?m:String.fromCodePoint(n);});}
function uuid(){const c=globalThis.crypto||(typeof require==='function'?require('node:crypto').webcrypto:null);if(!c)throw Error('Cryptographic random generator unavailable');if(c.randomUUID)return c.randomUUID();let a=c.getRandomValues(new Uint8Array(16));a[6]=(a[6]&15)|64;a[8]=(a[8]&63)|128;let h=Array.from(a,b=>b.toString(16).padStart(2,"0")).join("");return [h.slice(0,8),h.slice(8,12),h.slice(12,16),h.slice(16,20),h.slice(20)].join("-");}
const calculators={
"percent-change":(a,b)=>((b-a)/Math.abs(a)*100),
"discount":(a,b)=>(nonneg(a)*(1-range(b,0,100)/100)),
"vat":(a,b)=>(nonneg(a)*(1+nonneg(b)/100)),
"unit-price":(a,b)=>(nonneg(a)/positive(b)),
"average":(a,b,c)=>((a+b+c)/3),
"median":(a,b,c)=>([a,b,c].sort((x,y)=>x-y)[1]),
"ratio":(a,b,c)=>(b*c/a),
"speed":(a,b)=>(nonneg(a)/positive(b)),
"density":(a,b)=>(nonneg(a)/positive(b)),
"mass-volume":(a,b)=>(nonneg(a)*nonneg(b)),
"celsius-fahrenheit":(a)=>(a*9/5+32),
"fahrenheit-celsius":(a)=>((a-32)*5/9),
"liters-gallons":(a)=>(nonneg(a)/3.785411784),
"cm-inches":(a)=>(nonneg(a)/2.54),
"km-miles":(a)=>(nonneg(a)/1.609344),
"energy-kwh":(a,b)=>(nonneg(a)*nonneg(b)/1000)
};
const textOps={
"title-case":s=>s.toLocaleLowerCase(textLocale()).replace(/(^|[^\p{L}])(\p{L})/gu,(_,a,b)=>a+b.toLocaleUpperCase(textLocale())),
"sentence-count":s=>String([...new Intl.Segmenter(textLocale(),{granularity:'sentence'}).segment(s)].filter(x=>x.segment.trim()).length),
"normalize-space":s=>s.replace(/\s+/gu,' ').trim(),
"word-frequency":s=>wordFrequency(s),
"extract-emails":s=>[...new Set(s.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi)||[])].join('\n'),
"extract-urls":s=>[...new Set((s.match(/https?:\/\/[^\s<>"']+/gi)||[]).map(x=>x.replace(/[.,;!?]+$/,'')))].join('\n'),
"markdown-escape":s=>s.replace(/[\\`*_{}\[\]()#+\-.!|>]/g,'\\$&'),
"html-unescape":s=>decodeEntities(s),
"uuid-generator":s=>uuid(),
"regex-escape":s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')
};
function calculate(id,values){if(!Object.hasOwn(calculators,id)||values.length!==calculators[id].length||values.some(v=>!Number.isFinite(v)))throw Error('Invalid input / Geçersiz girdi');let v=calculators[id](...values);if(!Number.isFinite(v))throw Error('Undefined or too large / Tanımsız veya çok büyük');return v;}
if(typeof module!=='undefined')module.exports={calculate,textOps};
if(typeof document!=='undefined'){
 const q=id=>document.getElementById(id),status=q('status');
 if(q('calc-form'))q('calc-form').addEventListener('input',()=>{q('calc-output').textContent='';status.textContent=''});
 if(q('calc-form'))q('calc-form').addEventListener('submit',e=>{e.preventDefault();q('calc-output').textContent='';try{let a=[...e.target.querySelectorAll('input')].map(i=>i.value.trim()===''?NaN:Number(i.value));q('calc-output').textContent=String(Number(calculate(e.target.dataset.action,a).toPrecision(12)));status.textContent='Ready / Hazır';}catch(err){status.textContent=err.message;}});
 if(q('text-form')){q('text-input').addEventListener('input',()=>{q('text-output').value='';status.textContent=''});q('text-form').addEventListener('submit',e=>{e.preventDefault();q('text-output').value='';try{let s=q('text-input').value;if(s.length>200000)throw Error('Input too long / Girdi çok uzun');q('text-output').value=textOps[e.target.dataset.action](s);status.textContent='Ready / Hazır';}catch(err){status.textContent=err.message;}});q('copy-text').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(q('text-output').value);status.textContent='Copied / Kopyalandı';}catch{q('text-output').select();status.textContent='Select and copy / Seç ve kopyala';}});}
}
