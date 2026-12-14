'use strict';
(()=>{
const supportedLanguages = new Set(['en', 'tr', 'de', 'fr', 'es', 'pt', 'it', 'ar', 'ru', 'hi']);
const homePath = lang => lang === 'en' ? 'index.html' : `index-${lang}.html`;
if (/(?:^|\/)(?:index\.html)?$/.test(location.pathname)) {
  let preference;
  try { preference = localStorage.getItem('nova-lang'); } catch {}
  const browserLanguage = (navigator.languages?.[0] || navigator.language || 'en')
    .toLowerCase().split('-')[0];
  const target = supportedLanguages.has(preference) ? preference : browserLanguage;
  if (target !== 'en' && supportedLanguages.has(target)) {
    location.replace(homePath(target) + location.search + location.hash);
    return;
  }
}
const input=document.querySelector('#search'),cards=[...document.querySelectorAll('[data-category]')].filter(e=>e.tagName==='A'),buttons=[...document.querySelectorAll('button[data-filter]')],count=document.querySelector('#match-count'),empty=document.querySelector('#empty');
const restored = history.state?.novaDirectory;
let cat = buttons.some(button => button.dataset.filter === restored?.category) ? restored.category : 'all';
if (typeof restored?.query === 'string') input.value = restored.query;
const lang=document.documentElement.lang||'en',trFallback={'Recent tools':'Son kullanılanlar','Clear':'Temizle'};
const t=k=>lang==='en'?k:(globalThis.NovaLocaleData?.ui?.[k]?.[lang]??(lang==='tr'?trFallback[k]:k));
const norm=s=>s.toLocaleLowerCase('tr').replace(/ı/g,'i').normalize('NFKD').replace(/\p{M}/gu,'').trim();
const idOf=a=>a.getAttribute('href').split('?')[0].replace(/(?:\.(?:tr|de|fr|es|pt|it|ar|ru|hi))?\.html$/,'');
const favorites=()=>{try{const a=JSON.parse(localStorage.getItem('nova-favorites-v1')||'[]');return Array.isArray(a)?a:[]}catch{return []}};
function update(){let n=0;const favs=favorites();const words=norm(input.value).split(/\s+/);for(const card of cards){const id=idOf(card);const hay=norm(card.textContent+' '+card.dataset.search);const show=(cat==='all'||card.dataset.category===cat||(cat==='favorites'&&favs.includes(id)))&&words.every(word=>hay.includes(word));card.hidden=!show;n+=Number(show)}count.textContent=n+' / '+cards.length;empty.hidden=n!==0;for(const b of buttons)b.setAttribute('aria-pressed',String(b.dataset.filter===cat))}
function addCounts(){for(const b of buttons){const f=b.dataset.filter;const n=f==='all'?cards.length:f==='favorites'?favorites().length:cards.filter(c=>c.dataset.category===f).length;const span=document.createElement('span');span.className='filter-count';span.textContent=n;b.append(' ',span)}}
function addRecent(){let ids=[];try{ids=JSON.parse(localStorage.getItem('nova-recent-v1')||'[]')}catch{}if(!Array.isArray(ids))return;const map=new Map(cards.map(c=>[idOf(c),c]));const valid=[...new Set(ids.filter(id=>typeof id==='string'&&map.has(id)))].slice(0,6);if(!valid.length)return;const sec=document.createElement('section');sec.className='recent-tools';const head=document.createElement('div');head.className='recent-head';const h=document.createElement('h2');h.textContent=t('Recent tools');const clear=document.createElement('button');clear.type='button';clear.className='recent-clear';clear.textContent=t('Clear');clear.addEventListener('click',()=>{try{localStorage.removeItem('nova-recent-v1')}catch{}sec.remove()});head.append(h,clear);const chips=document.createElement('div');chips.className='recent-chips';for(const id of valid){const card=map.get(id);const a=document.createElement('a');a.className='recent-chip';a.href=card.getAttribute('href');a.textContent=card.querySelector('strong')?.textContent||id;chips.append(a)}sec.append(head,chips);document.querySelector('.filters')?.before(sec)}
function updateDirectory() {
  update();
  // Keep the query on this history entry so it stays out of shared URLs.
  try {
    history.replaceState({
      ...history.state,
      novaDirectory: { query: input.value, category: cat },
    }, '');
  } catch {
    // Filtering still works when the browser limits history updates.
  }
}

input.addEventListener('input',updateDirectory);
document.querySelector('#reset-search').addEventListener('click', () => {
  input.value = '';
  cat = 'all';
  updateDirectory();
  input.focus();
});
document.addEventListener('keydown',e=>{const tag=(document.activeElement&&document.activeElement.tagName)||'';if(e.key==='/'&&!/INPUT|TEXTAREA|SELECT/.test(tag)){e.preventDefault();input.focus();input.select()}else if(e.key==='Escape'&&document.activeElement===input){input.value='';updateDirectory();input.blur()}});
for(const b of buttons)b.addEventListener('click',()=>{cat=b.dataset.filter;updateDirectory()});
document.querySelector('#language').addEventListener('change', event => {
  const lang = event.target.value;
  if (!supportedLanguages.has(lang)) return;
  try { localStorage.setItem('nova-lang', lang); } catch {}
  location.href = homePath(lang);
});
addCounts();addRecent();update()})();
