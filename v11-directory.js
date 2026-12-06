'use strict';
const search=document.getElementById('search');
const normalizeSearch=value=>value.toLocaleLowerCase('tr').replace(/ı/g,'i').normalize('NFKD').replace(/\p{M}/gu,'').trim();
function filterDirectory(){const value=normalizeSearch(search.value);for(const section of document.querySelectorAll('.new-directory')){let n=0;for(const a of section.querySelectorAll('a')){a.hidden=!normalizeSearch(a.textContent+' '+(a.dataset.search||'')).includes(value);if(!a.hidden)n++;}section.hidden=n===0;}const count=[...document.querySelectorAll('.new-directory a')].filter(a=>!a.hidden).length;document.getElementById('match-count').textContent=count+' tools / araç';}
search.addEventListener('input',filterDirectory);filterDirectory();
