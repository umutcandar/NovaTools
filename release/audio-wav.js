/* Browser-only WAV converter: PCM signed 16-bit, 44.1 kHz, mono/stereo. */
(()=>{'use strict';
const RATE=44100, MAX_SECONDS=120, MAX_INPUT=10*1024*1024;
function wav(buffer){const n=buffer.length,c=buffer.numberOfChannels,r=buffer.sampleRate;
 if(!Number.isInteger(n)||n<1||n>RATE*MAX_SECONDS||![1,2].includes(c)||r!==RATE)throw Error('Audio exceeds supported duration, channels or sample rate.');
 const bytes=n*c*2,out=new ArrayBuffer(44+bytes),v=new DataView(out),tag=(o,s)=>{for(let i=0;i<s.length;i++)v.setUint8(o+i,s.charCodeAt(i));};
 tag(0,'RIFF');v.setUint32(4,36+bytes,true);tag(8,'WAVE');tag(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,c,true);v.setUint32(24,r,true);v.setUint32(28,r*c*2,true);v.setUint16(32,c*2,true);v.setUint16(34,16,true);tag(36,'data');v.setUint32(40,bytes,true);
 const channels=Array.from({length:c},(_,i)=>buffer.getChannelData(i));let pos=44;
 for(let i=0;i<n;i++)for(let k=0;k<c;k++){const x=channels[k][i];if(!Number.isFinite(x))throw Error('Invalid audio sample.');const y=Math.max(-1,Math.min(1,x));v.setInt16(pos,Math.round(y<0?y*32768:y*32767),true);pos+=2;}return out;}
async function decode(file){if(!file||!file.size||file.size>MAX_INPUT)throw Error('Choose an audio file up to 10 MiB.');if(!/\.(wav|mp3|m4a|aac|flac|ogg|oga|opus|aif|aiff)$/i.test(file.name))throw Error('Choose a supported audio format.');const C=globalThis.OfflineAudioContext||globalThis.webkitOfflineAudioContext;if(!C)throw Error('Audio decoding is unavailable in this browser.');const ctx=new C(2,1,RATE);let decoded;try{decoded=await ctx.decodeAudioData(await file.arrayBuffer());}catch{throw Error('Unsupported or damaged audio file.');}return wav(decoded);}
if(typeof module!=='undefined')module.exports={wav,RATE,MAX_SECONDS,MAX_INPUT};
if(typeof document==='undefined')return;
const form=document.getElementById('wav-form');if(!form)return;const input=document.getElementById('wav-file'),run=document.getElementById('wav-run'),status=document.getElementById('wav-status'),link=document.getElementById('wav-download');let url=null,busy=false;
const tr=(en,t)=>globalThis.NovaLocale?.text(en,t)??en;
function clear(){if(url)URL.revokeObjectURL(url);url=null;link.hidden=true;link.removeAttribute('href');}
input.addEventListener('change',()=>{clear();status.textContent='';run.disabled=!input.files.length;});
form.addEventListener('submit',async e=>{e.preventDefault();if(busy||!input.files.length)return;clear();busy=true;input.disabled=true;run.disabled=true;status.textContent=tr('Converting…','Dönüştürülüyor…');try{const bytes=await decode(input.files[0]);url=URL.createObjectURL(new Blob([bytes],{type:'audio/wav'}));link.href=url;link.download='novatools-audio.wav';link.hidden=false;status.textContent=tr('Complete','Tamamlandı');}catch(e){status.textContent=tr(e.message,e.message);}finally{busy=false;input.disabled=false;run.disabled=!input.files.length;}});
window.addEventListener('pagehide',clear);
})();
