'use strict';
const localOps={
 'line-count':s=>String(s===''?0:s.split(/\r\n|\n|\r/).length),
 'remove-duplicates':s=>[...new Set(s.split(/\r\n|\n|\r/))].join('\n'),
 'sort-lines':s=>s.split(/\r\n|\n|\r/).sort((a,b)=>a<b?-1:a>b?1:0).join('\n'),
 'remove-empty-lines':s=>s.split(/\r\n|\n|\r/).filter(x=>x.trim()).join('\n'),
 'trim-lines':s=>s.split(/\r\n|\n|\r/).map(x=>x.trim()).join('\n'),
 'reverse-text':s=>Array.from(new Intl.Segmenter(undefined,{granularity:'grapheme'}).segment(s),x=>x.segment).reverse().join(''),
 'character-count':s=>String(Array.from(new Intl.Segmenter(undefined,{granularity:'grapheme'}).segment(s)).length),
 'slug-generator':s=>s.toLocaleLowerCase('tr').replace(/ı/g,'i').normalize('NFKD').replace(/\p{M}/gu,'').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,''),
 'text-to-binary':s=>Array.from(new TextEncoder().encode(s),b=>b.toString(2).padStart(8,'0')).join(' '),
 'binary-to-text':s=>{let t=s.trim();if(!t)return '';if(!/^[01]{8}(?:\s+[01]{8})*$/.test(t))throw Error('Use groups of exactly eight binary digits.');return new TextDecoder('utf-8',{fatal:true}).decode(Uint8Array.from(t.split(/\s+/),x=>parseInt(x,2)));},
 'json-validate':s=>{JSON.parse(s);return 'Valid JSON / Geçerli JSON';},
 'unicode-normalize':s=>s.normalize('NFC'),
 'text-to-codepoints':s=>Array.from(s,c=>'U+'+c.codePointAt(0).toString(16).toUpperCase().padStart(4,'0')).join(' '),
 'codepoints-to-text':s=>{if(!s.trim())return '';return s.trim().split(/\s+/).map(x=>{if(!/^U\+[0-9a-f]{1,6}$/i.test(x))throw Error('Invalid code point');let n=parseInt(x.slice(2),16);if(n>0x10ffff||(n>=0xd800&&n<=0xdfff))throw Error('Invalid Unicode scalar');return String.fromCodePoint(n)}).join('');}
};
if(typeof module!=='undefined')module.exports=localOps;
if(typeof document!=='undefined'){
 const form=document.getElementById('local-form'), input=document.getElementById('text-input'), result=document.getElementById('text-output'), status=document.getElementById('status');
 input.addEventListener('input',()=>{result.value='';status.textContent=''});
 form.addEventListener('submit',e=>{e.preventDefault();result.value='';try{if(input.value.length>200000)throw Error('Text limit: 200,000 UTF-16 units');result.value=localOps[form.dataset.action](input.value);status.textContent='Ready / Hazır';}catch(err){status.textContent=err.message;}});
 document.getElementById('download-text').addEventListener('click',()=>{let u=URL.createObjectURL(new Blob([result.value],{type:'text/plain;charset=utf-8'})),a=document.createElement('a');a.href=u;a.download='novatools.txt';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);});
}
