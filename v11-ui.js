'use strict';
const q=id=>document.getElementById(id), form=q('convert-form'), input=q('upload'), drop=q('drop'), status=q('status'), output=q('output'), go=q('go');
const action=form.dataset.action, multi=['zip-many','batch-convert'].includes(action), max=25*1024*1024;
let files=[], urls=[];
function clear(){for(const url of urls)URL.revokeObjectURL(url);urls=[];output.replaceChildren();}
function choose(newFiles){files=Array.from(newFiles);clear();q('selected').textContent=files.map(f=>`${f.name} (${(f.size/1024).toFixed(1)} KB)`).join('\n');status.textContent='';go.disabled=!files.length;}
input.addEventListener('change',()=>choose(input.files));
for(const event of ['dragenter','dragover','dragleave','drop'])drop.addEventListener(event,e=>{e.preventDefault();drop.classList.toggle('dragging',event==='dragenter'||event==='dragover');if(event==='drop'&&!go.dataset.busy)choose(e.dataTransfer.files);});
function b64(bytes){let s='';for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(s);}
function link(blob,name){let a=document.createElement('a');let url=URL.createObjectURL(blob);urls.push(url);a.href=url;a.download=name;a.textContent='Download / İndir: '+name;a.className='download-btn';output.append(a);}
form.addEventListener('submit',async e=>{e.preventDefault();clear();if(!files.length)return;let current=files.slice();if(current.length>(multi?(action==='batch-convert'?5:20):1)||current.reduce((n,f)=>n+f.size,0)>max||current.some(f=>!f.size)){status.textContent='Invalid file count or size (25 MB total). / Dosya sayısı veya boyutu geçersiz.';return;}go.disabled=true;go.dataset.busy='1';input.disabled=true;status.textContent='Processing… / İşleniyor…';try{
let options={};for(const key of ['password','text','target'])if(q(key))options[key]=q(key).value;
let body=multi?JSON.stringify(await Promise.all(current.map(async f=>({name:f.name,data:b64(new Uint8Array(await f.arrayBuffer()))})))):current[0];
let response=await fetch('/v11/'+action,{method:'POST',headers:{'X-Nova-Options':b64(new TextEncoder().encode(JSON.stringify(options)))},body});if(!response.ok)throw Error(`Conversion failed (${response.status}). Check format, password, table detection and limits. / Dosyayı ve sınırları kontrol edin.`);
if(action==='unzip-many'){for(const file of await response.json()){let bytes=Uint8Array.from(atob(file.data),c=>c.charCodeAt(0));link(new Blob([bytes]),file.name);}}else{let m=response.headers.get('Content-Disposition')?.match(/filename\*=UTF-8''(.+)$/);link(await response.blob(),m?decodeURIComponent(m[1]):'converted');}status.textContent='Ready / Hazır';
}catch(err){status.textContent=err.message;}finally{go.disabled=false;delete go.dataset.busy;input.disabled=false;if(q('password'))q('password').value='';}});
addEventListener('pagehide',clear);
