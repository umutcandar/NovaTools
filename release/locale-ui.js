'use strict';
(()=>{
 const doc=document.documentElement, data=globalThis.NovaLocaleData;
 const explicit=Boolean(doc.dataset.locale),lang=doc.dataset.locale||doc.lang||'en';
 const text=(value,fallback)=>{const v=String(value);const key=v.trim().split(' / ')[0];return data?.ui?.[key]?.[lang]??(lang==='tr'&&fallback?fallback:v)};
 const title=(id,fallback)=>data?.titles?.[id]?.[lang]??fallback;
 globalThis.NovaLocale={explicit,lang,text,title};
 function init(){
  const select=document.querySelector('[data-language-selector]');if(select)select.addEventListener('change',()=>{if(/^[a-z0-9-]+(?:\.(?:tr|de|fr|es|pt|it|ar|ru|hi))?\.html$/.test(select.value))location.href=select.value});
  if(lang==='en'&&!explicit)return;
  // Translate only known UI messages; never inspect or alter user input, output, or filenames.
  function update(){for(const el of document.querySelectorAll('.theme-toggle,.favorite-toggle,[role=status]:not(#result),button#run,a#download')){
   const val=el.textContent.trim();if(!val)continue;const symbol=/^[☀☾★☆]\s*/u.exec(val)?.[0]||'';const rest=val.slice(symbol.length);const translated=text(rest);if(translated!==rest)el.textContent=symbol+translated;
  }}
  let pending=false;const observer=new MutationObserver(()=>{if(pending)return;pending=true;queueMicrotask(()=>{pending=false;update()})});observer.observe(document.body,{subtree:true,childList:true,characterData:true});update();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
