'use strict';
// Strict, flat, bounded ZIP subset. Never writes archive paths to disk.
const NovaZipReader=(()=>{
 const MAX=25*1024*1024, OUT=50*1024*1024, COUNT=100;
 const helper=typeof module!=='undefined'?require('./local-files.js'):NovaFiles;
 const bad=(s)=>{throw Error(s)};
 async function read(file){
  if(file.size>MAX||file.size<22)bad('ZIP size must be 22 bytes–25 MiB / ZIP boyutu geçersiz');
  const b=new Uint8Array(await file.arrayBuffer()),v=new DataView(b.buffer),u16=o=>v.getUint16(o,true),u32=o=>v.getUint32(o,true);
  let e=-1;for(let i=b.length-22;i>=Math.max(0,b.length-65557);i--)if(u32(i)===0x06054b50&&i+22+u16(i+20)===b.length){e=i;break}
  if(e<0)bad('Invalid ZIP directory / Geçersiz ZIP');
  let n=u16(e+10),size=u32(e+12),start=u32(e+16);if(u16(e+4)||u16(e+6)||u16(e+8)!==n||n<1||n>COUNT||start+size!==e)bad('Unsupported ZIP structure / Desteklenmeyen ZIP yapısı');
  let pos=start,total=0,names=new Set(),entries=[],ranges=[];
  const decode=(bytes,flags)=>{if(!(flags&2048)&&bytes.some(x=>x>=128))bad('Legacy filename encoding unsupported / Eski dosya adı kodlaması desteklenmiyor');return new TextDecoder('utf-8',{fatal:true}).decode(bytes)};
  for(let i=0;i<n;i++){
   if(pos+46>e||u32(pos)!==0x02014b50)bad('Invalid central directory');
   const flags=u16(pos+8),method=u16(pos+10),crc=u32(pos+16),packed=u32(pos+20),length=u32(pos+24),nl=u16(pos+28),xl=u16(pos+30),cl=u16(pos+32),attr=u32(pos+38),off=u32(pos+42),end=pos+46+nl+xl+cl;
   if(end>e||u16(pos+34)||flags&~0x80e||![0,8].includes(method)||!([0,0x8000].includes((attr>>>16)&0xf000))||(attr&16))bad('Encrypted, special or unsupported ZIP entry / Desteklenmeyen ZIP girdisi');
   const name=helper.safeName(decode(b.subarray(pos+46,pos+46+nl),flags)),fold=name.toLowerCase();if(names.has(fold))bad('Duplicate filename');names.add(fold);
   total+=length;if(total>OUT||length>OUT||packed>MAX||(method===0&&packed!==length))bad('Expanded size exceeds limit / Açılmış boyut sınırı');
   if(off+30>start||u32(off)!==0x04034b50||u16(off+6)!==flags||u16(off+8)!==method)bad('Invalid local ZIP header');
   const ln=u16(off+26),lx=u16(off+28),data=off+30+ln+lx,stop=data+packed;if(data>start||stop>start||decode(b.subarray(off+30,off+30+ln),flags).normalize('NFC')!==name)bad('Local ZIP header mismatch');
   if(!(flags&8)&&(u32(off+14)!==crc||u32(off+18)!==packed||u32(off+22)!==length))bad('Local ZIP size or CRC mismatch');
   ranges.push([off,stop]);entries.push({name,length,packed,method,crc,data:b.subarray(data,stop)});pos=end;
  }
  if(pos!==e)bad('Unexpected ZIP directory data');ranges.sort((a,b)=>a[0]-b[0]);for(let i=1;i<ranges.length;i++)if(ranges[i][0]<ranges[i-1][1])bad('Overlapping ZIP entries');
  return entries;
 }
 async function extract(entry){
  let raw;
  if(entry.method===0)raw=entry.data;
  else {if(typeof DecompressionStream!=='function')bad('Browser does not support DEFLATE / Tarayıcı desteklemiyor');let reader=new Blob([entry.data]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader(),parts=[],n=0;try{while(true){const {done,value}=await reader.read();if(done)break;n+=value.length;if(n>entry.length||n>OUT)bad('Expanded size exceeds declared limit');parts.push(value)}}finally{await reader.cancel().catch(()=>{});reader.releaseLock()}raw=new Uint8Array(n);let p=0;for(const x of parts){raw.set(x,p);p+=x.length}}
  if(raw.length!==entry.length||helper.crc32(raw)!==entry.crc)bad('ZIP CRC or length mismatch / ZIP bütünlük hatası');return new Blob([raw],{type:'application/octet-stream'});
 }
 return {read,extract};
})();
if(typeof module!=='undefined')module.exports=NovaZipReader;
if(typeof document!=='undefined')(()=>{const q=id=>document.getElementById(id),form=q('archive-form');if(!form)return;const input=q('archive-input'),go=q('archive-run'),status=q('archive-status'),results=q('archive-results'),drop=q('archive-drop');let files=[],urls=[],busy=false;
 function clear(){for(const u of urls)URL.revokeObjectURL(u);urls=[];results.replaceChildren()}
 function choose(fs){if(busy)return;clear();files=Array.from(fs);q('archive-selected').textContent=files.map(f=>f.name).join(', ');go.disabled=files.length!==1;status.textContent=''}
 input.addEventListener('change',()=>choose(input.files));drop.addEventListener('dragover',e=>e.preventDefault());drop.addEventListener('drop',e=>{e.preventDefault();choose(e.dataTransfer.files)});
 form.addEventListener('submit',async e=>{e.preventDefault();if(busy||files.length!==1)return;clear();busy=true;input.disabled=go.disabled=true;status.textContent='Processing / İşleniyor';try{const entries=await NovaZipReader.read(files[0]),mode=form.dataset.action;if(mode==='zip-extract'&&entries.length!==1)throw Error('Exactly one archive entry required / Tek dosyalı ZIP gerekli');const list=document.createElement('ul');for(const entry of entries){const li=document.createElement('li');li.textContent=`${entry.name} — ${entry.length} bytes `;if(mode!=='zip-list'){const blob=await NovaZipReader.extract(entry),a=document.createElement('a'),url=URL.createObjectURL(blob);urls.push(url);a.href=url;a.download=entry.name;a.textContent='Download / İndir';a.className='download-btn';li.append(a)}list.append(li)}results.append(list);status.textContent=`${entries.length} files / dosya · ${mode==='zip-list'?'Directory only, CRC not verified / Yalnızca liste, CRC doğrulanmadı':'CRC verified / CRC doğrulandı'}`}catch(err){clear();status.textContent=err.message||'Invalid archive / Geçersiz arşiv'}finally{busy=false;input.disabled=false;go.disabled=files.length!==1}});addEventListener('pagehide',clear)})();
