'use strict';
(()=>{
const q=id=>document.getElementById(id), form=q('image-form'), input=q('image-input'), drop=q('image-drop'), run=q('image-run'), canvas=q('preview'), download=q('image-download'), status=q('status'), info=q('image-info'), action=form.dataset.action;
let file=null,url=null,busy=false;
const max=25*1024*1024, pixels=16000000;
function reset(){if(url)URL.revokeObjectURL(url);url=null;download.hidden=true;download.removeAttribute('href');canvas.hidden=true;canvas.width=canvas.height=1;info.textContent='';}
function choose(files){if(busy)return;reset();file=files.length===1?files[0]:null;q('selected').textContent=file?`${file.name} — ${(file.size/1024).toFixed(1)} KiB`:'';status.textContent=files.length>1?'Choose one image / Tek görsel seçin':'';run.disabled=!file;}
input.addEventListener('change',()=>choose(input.files));
for(const type of ['dragenter','dragover','dragleave','drop'])drop.addEventListener(type,e=>{e.preventDefault();drop.classList.toggle('dragging',type==='dragenter'||type==='dragover');if(type==='drop')choose(e.dataTransfer.files);});
if(q('amount'))q('amount').addEventListener('input',()=>{q('amount-value').textContent=q('amount').value+'%';if(!busy){reset();status.textContent=''}});
form.addEventListener('submit',async e=>{e.preventDefault();if(!file||busy)return;busy=true;run.disabled=input.disabled=true;if(q('amount'))q('amount').disabled=true;reset();status.textContent='Processing / İşleniyor';let im;try{
 if(file.size===0||file.size>max)throw Error('Invalid file size / Geçersiz dosya boyutu');
 if(!/^(image\/(png|jpeg|webp|gif|bmp|x-ms-bmp))$/.test(file.type))throw Error('Unsupported image / Desteklenmeyen görsel');
 im=await createImageBitmap(file);let w=im.width,h=im.height;if(!w||!h||w*h>pixels||w>8192||h>8192)throw Error('Image exceeds dimensions limit / Görsel boyut sınırını aşıyor');
 if(action==='image-dimensions'){info.textContent=`${w} × ${h} px · ${file.size} bytes`;status.textContent='Ready / Hazır';return;}
 let cw=w,ch=h;if(action==='image-rotate-90'){cw=h;ch=w;}if(action==='image-square-crop'){cw=ch=Math.min(w,h);}if(action==='image-thumbnail'){let f=Math.min(1,256/Math.max(w,h));cw=Math.max(1,Math.round(w*f));ch=Math.max(1,Math.round(h*f));}
 canvas.width=cw;canvas.height=ch;const ctx=canvas.getContext('2d',{willReadFrequently:true});
 if(action==='image-flip-h'){ctx.translate(cw,0);ctx.scale(-1,1);}if(action==='image-flip-v'){ctx.translate(0,ch);ctx.scale(1,-1);}if(action==='image-rotate-90'){ctx.translate(cw,0);ctx.rotate(Math.PI/2);}if(action==='image-rotate-180'){ctx.translate(cw,ch);ctx.rotate(Math.PI);}
 if(action==='image-square-crop')ctx.drawImage(im,Math.floor((w-cw)/2),Math.floor((h-ch)/2),cw,ch,0,0,cw,ch);else if(action==='image-thumbnail')ctx.drawImage(im,0,0,cw,ch);else ctx.drawImage(im,0,0);
 if(['image-grayscale','image-invert','image-sepia','image-brightness','image-contrast'].includes(action)){
 const data=ctx.getImageData(0,0,cw,ch), d=data.data, factor=Number(q('amount')?.value||100)/100;if(!Number.isFinite(factor)||factor<0||factor>2)throw Error('Invalid filter amount');
 for(let i=0;i<d.length;i+=4){let r=d[i],g=d[i+1],b=d[i+2];switch(action){case 'image-grayscale':d[i]=d[i+1]=d[i+2]=.2126*r+.7152*g+.0722*b;break;case 'image-invert':d[i]=255-r;d[i+1]=255-g;d[i+2]=255-b;break;case 'image-sepia':d[i]=.393*r+.769*g+.189*b;d[i+1]=.349*r+.686*g+.168*b;d[i+2]=.272*r+.534*g+.131*b;break;case 'image-brightness':d[i]=r*factor;d[i+1]=g*factor;d[i+2]=b*factor;break;case 'image-contrast':d[i]=(r-128)*factor+128;d[i+1]=(g-128)*factor+128;d[i+2]=(b-128)*factor+128;break;}}ctx.putImageData(data,0,0);
 }
 let blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('PNG encoding failed')),'image/png'));url=URL.createObjectURL(blob);download.href=url;download.download=action+'.png';download.hidden=false;canvas.hidden=false;info.textContent=`${cw} × ${ch} px · ${(blob.size/1024).toFixed(1)} KiB`;status.textContent='Ready / Hazır';
 }catch(err){reset();status.textContent=err.message||'Image decoding failed';}finally{if(im)im.close();busy=false;run.disabled=!file;input.disabled=false;if(q('amount'))q('amount').disabled=false;}});
 addEventListener('pagehide',reset);
})();
