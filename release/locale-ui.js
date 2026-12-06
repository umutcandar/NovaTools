'use strict';
(()=>{
 const doc=document.documentElement, data=globalThis.NovaLocaleData;
 const explicit=Boolean(doc.dataset.locale),lang=doc.dataset.locale||doc.lang||'en';
 const text=(value,fallback)=>{const v=String(value);const key=v.trim().split(' / ')[0];if(lang==='en'&&data?.ui?.[key])return key;return data?.ui?.[key]?.[lang]??(lang==='tr'&&fallback?fallback:v)};
 const title=(id,fallback)=>data?.titles?.[id]?.[lang]??fallback;
 globalThis.NovaLocale={explicit,lang,text,title};
 function init(){
  const select=document.querySelector('[data-language-selector]');if(select)select.addEventListener('change',()=>{if(/^[a-z0-9-]+(?:\.(?:tr|de|fr|es|pt|it|ar|ru|hi))?\.html$/.test(select.value)){const code=(select.value.match(/\.(tr|de|fr|es|pt|it|ar|ru|hi)\.html$/)||[])[1]||'en';try{localStorage.setItem('nova-lang',code)}catch{}location.href=select.value}});
  try{const pref=localStorage.getItem('nova-lang');const m=location.pathname.match(/\/([a-z0-9-]+)(?:\.(?:tr|de|fr|es|pt|it|ar|ru|hi))?\.html$/);if(pref&&pref!==lang&&/^(en|tr|de|fr|es|pt|it|ar|ru|hi)$/.test(pref)&&m&&!m[1].startsWith('index')){location.replace((pref==='en'?m[1]+'.html':m[1]+'.'+pref+'.html')+location.search+location.hash);return}}catch{}
  const hasTranslated=!!document.querySelector('.translated-guide'),effective=hasTranslated?lang:(lang==='tr'?'tr':'en');
  document.querySelectorAll('.tool-guide p[lang],.local-tools-note [lang]').forEach(p=>{if(p.lang&&p.lang!==effective)p.hidden=true});
  // Translate only known UI messages; never inspect or alter user input, output, or filenames.
  function update(){for(const el of document.querySelectorAll('.theme-toggle,.favorite-toggle,[role=status]:not(#result),button#run,a#download,.tool-guide h2,.tool-guide h3,.batch-panel h2,.local-tools-note h2')){
   const val=el.textContent.trim();if(!val)continue;const symbol=/^[☀☾★☆]\s*/u.exec(val)?.[0]||'';const rest=val.slice(symbol.length);const translated=text(rest);if(translated!==rest)el.textContent=symbol+translated;
  }}
  let pending=false;const observer=new MutationObserver(()=>{if(pending)return;pending=true;queueMicrotask(()=>{pending=false;update()})});observer.observe(document.body,{subtree:true,childList:true,characterData:true});update();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
