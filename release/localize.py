"""Static locale variants. Keep unrevised explanatory text clearly marked and noindex."""
from pathlib import Path
import html, json, re
ROOT=Path(__file__).resolve().parent
LANGS=['en','tr','de','fr','es','pt','it','ar','ru','hi']
EXTRA=LANGS[2:]

def read_table(name,cols):
 rows={}
 for line in (ROOT/name).read_text().splitlines():
  if not line or line.startswith('#'):continue
  k,*v=line.split('|');assert k not in rows and len(v)==len(cols) and all(v),(name,k,len(v))
  rows[k]=dict(zip(cols,v))
 return rows

def localize(out,cards,domain=None,publish=False,full_local=False):
 out=Path(out);langs=json.loads((ROOT/'i18n.json').read_text());titles=read_table('titles.tsv',EXTRA);ui=read_table('ui.tsv',LANGS[1:]);guides=read_table('guide-translations.tsv',EXTRA);policy=read_table('policy-text.tsv',LANGS[1:]);assert {c['id'] for c in cards}<=set(titles);titles={c['id']:titles[c['id']] for c in cards}
 for c in cards:titles[c['id']].update(en=c['en'],tr=c['tr'])
 for i,key in [(3,'Search tools'),(4,'All tools'),(5,'Images'),(11,'Privacy'),(12,'About')]:ui[key]={l:langs[l][i] for l in LANGS[1:]}
 ui['Find a tool…']=ui['Search tools'];ui['Band']={l:v for l,v in zip(LANGS[1:],['Bant','Ring','Bande','Banda','Faixa','Banda','حلقة','Полоса','बैंड'])}
 def esc(x):return html.escape(str(x),quote=True)
 def path(id,lang):return f'{id}.html' if lang=='en' else f'{id}.{lang}.html'
 def home(lang):return 'index.html' if lang=='en' else f'index-{lang}.html'
 def translate(value,lang):
  a=value.strip();key=a.split(' / ')[0];return ui.get(key,{}).get(lang,value)
 def control(id,lang):
  opts=''.join(f'<option value="{path(id,l)}"'+(' selected' if l==lang else '')+f'>{esc(langs[l][0])}</option>' for l in LANGS)
  return f'<div class="locale-control"><label for="tool-language">{esc(ui["Language"].get(lang,"Language"))}</label><select id="tool-language" data-language-selector>{opts}</select></div>'
 def title_lookup(lang):
  return {v['en']:v[lang] for v in titles.values()} | {v['tr']:v[lang] for v in titles.values()}
 def patch_links(s,lang):
  def repl(m):
   target=m[1];ident=target.removesuffix('.html')
   if target=='index.html':return f'href="{home(lang)}"'
   if ident in titles:return f'href="{path(ident,lang)}"'
   if target in ('privacy.html','about.html'):return f'href="{target}?lang={lang}"'
   return m[0]
  return re.sub(r'href="([a-z0-9-]+\.html)(?:\?lang=(?:en|tr))?"',repl,s)
 # JS dictionary (not JSON fetched from network). No external calls.
 (out/'locale-data.js').write_text('globalThis.NovaLocaleData='+json.dumps({'titles':titles,'ui':ui},ensure_ascii=False,separators=(',',':'))+';\n')
 for f in ['locale-ui.js','policy-ui.js']: (out/f).write_text((ROOT/f).read_text())
 app=out/'app.js';s=app.read_text();s=s.replace('const t=(a,b)=>tr?b:a;',"const t=(a,b)=>globalThis.NovaLocale?.explicit ? globalThis.NovaLocale.text(a,b) : (tr?b:a);const toolLabel=x=>globalThis.NovaLocale?.explicit ? globalThis.NovaLocale.title(x[0],x[tr?2:1]) : x[tr?2:1];")
 s=s.replace('document.documentElement.lang=tr?\'tr\':\'en\';',"document.documentElement.lang=globalThis.NovaLocale?.explicit?globalThis.NovaLocale.lang:(tr?'tr':'en');")
 s=s.replace("x[tr?2:1]", "toolLabel(x)")
 # Undo self-recursion introduced by replacing the old label expression globally.
 s=s.replace("globalThis.NovaLocale.title(x[0],toolLabel(x)) : toolLabel(x)","globalThis.NovaLocale.title(x[0],x[tr?2:1]) : x[tr?2:1]")
 s=s.replace('let requestedLanguage=new URLSearchParams(location.search).get("lang")','let requestedLanguage=globalThis.NovaLocale?.explicit?globalThis.NovaLocale.lang:new URLSearchParams(location.search).get("lang")')
 s=s.replace('(requestedLanguage!=="en"&&storedLanguage()==="tr")','(!requestedLanguage&&storedLanguage()==="tr")')
 # Respect locale for case conversions, but leave machine formats and formula outputs unchanged.
 s=s.replace("toLocaleUpperCase(tr?'tr':'en')", "toLocaleUpperCase(globalThis.NovaLocale?.explicit?globalThis.NovaLocale.lang:(tr?'tr':'en'))").replace("toLocaleLowerCase(tr?'tr':'en')", "toLocaleLowerCase(globalThis.NovaLocale?.explicit?globalThis.NovaLocale.lang:(tr?'tr':'en'))")
 s=s.replace('new Option(n,i)','new Option(globalThis.NovaLocale?.explicit?globalThis.NovaLocale.text(n):n,i)')
 app.write_text(s)
 scripts='<script src="locale-data.js"></script><script src="locale-ui.js"></script>'
 for c in cards:
  id=c['id'];f=out/path(id,'en');base=f.read_text()
  # Base page remains compatible with legacy test harness and query parameters.
  base=base.replace('</header>',control(id,'en')+'</header>',1)
  base=re.sub(r'<html\b[^>]*>','<html lang="en" dir="ltr" data-locale="en">',base,count=1)
  if c.get('local_only'):base=base.replace('</main>','<p class="locale-note">Local development only. Not a public service.</p></main>',1)
  base=base.replace('</head>',scripts+'</head>',1)
  f.write_text(base)
  for lang in LANGS[1:]:
   s=base.replace(control(id,'en'),control(id,lang),1)
   s=re.sub(r'<html\b[^>]*>',f'<html lang="{lang}" dir="{"rtl" if lang=="ar" else "ltr"}" data-locale="{lang}">',s,count=1)
   # Don't blindly replace substring noindex,follow.
   s=re.sub(r'<meta name="robots" content="[^"]*">','<meta name="robots" content="noindex,nofollow">',s,count=1)
   title=titles[id][lang];s=re.sub(r'<title>.*?</title>',lambda _:f'<title>{esc(title)} | NovaTools · {esc(langs[lang][0])}</title>',s,count=1)
   note_key="Local development only. Not a public service." if c.get('local_only') else "Processed in your browser; no upload."
   s=re.sub(r'<meta name="description" content="[^"]*">',lambda _:f'<meta name="description" content="{esc(guides[id][lang] if lang in EXTRA and id in guides and not c.get("local_only") else title+" — "+ui[note_key][lang])}">',s,count=1)
   s=re.sub(r'<link rel="canonical" href="[^"]*">','',s)
   if domain:s=s.replace('</head>',f'<link rel="canonical" href="{esc(domain+"/"+path(id,lang))}"></head>',1)
   # Preserve detailed guides, mark fallback languages; Turkish guide shown first for TR.
   if lang=='tr':s=re.sub(r'(<p lang="en">[^<]*</p>)(<p lang="tr">[^<]*</p>)',r'\2\1',s)
   lookup=title_lookup(lang)
   def node(m):
    v=html.unescape(m[1]);a=v.strip()
    if not a:return m[0]
    new=lookup.get(a,translate(a,lang))
    if new==a:return m[0]
    return '>'+esc(new)+'<'
   s=re.sub(r'>([^<>]+)<',node,s)
   # Ensure the primary h1 is translated even if the source differed from the catalog.
   s=re.sub(r'(<h1[^>]*>).*?(</h1>)',lambda m:m[1]+esc(title)+m[2],s,count=1)
   def attr(m):return m[1]+'="'+esc(translate(html.unescape(m[2]),lang))+'"'
   s=re.sub(r'(aria-label|placeholder)="([^"]+)"',attr,s)
   s=patch_links(s,lang)
   if lang in EXTRA and id in guides:
    # Preserve the original detailed English and Turkish references, add the actual localized guide first.
    s=s.replace('<p lang="en">',f'<p class="translated-guide" lang="{lang}">{esc(guides[id][lang])}</p><p lang="en">',1)
   s=s.replace('</main>',f'<p class="locale-note">{esc(ui["Detailed instructions and some messages remain in English or Turkish."][lang])}</p></main>',1)
   (out/path(id,lang)).write_text(s)
 # Localized landing names and links for all 10 languages.
 for lang in LANGS:
  f=out/home(lang);s=f.read_text()
  def tile(m):
   ident=m[1];body=m[2];title=titles[ident][lang]
   body=re.sub(r'<strong>.*?</strong>',lambda _:f'<strong>{esc(title)}</strong>',body,count=1)
   if lang not in ('en','tr'):body=re.sub(r'<small>.*?</small>',lambda _:f'<small lang="en">{esc(titles[ident]["en"])}</small>',body,count=1)
   return f'<a href="{path(ident,lang)}"'+body+'</a>'
  s=re.sub(r'<a href="([a-z0-9-]+)\.html(?:\?lang=(?:en|tr))?"( data-category=.*?</strong>.*?</small>)</a>',tile,s)
  s=re.sub(
   r'(<a class="quick-chip" href="([a-z0-9-]+)\.html"><span aria-hidden="true">[^<]+</span>)[^<]+</a>',
   lambda m: m[1]+esc(titles[m[2]][lang])+'</a>',
   s,
  )
  s=s.replace('<p class="privacy-note">'+esc(langs[lang][-1])+'</p>', '<p class="privacy-note">'+esc(ui['Detailed instructions and some messages remain in English or Turkish.'].get(lang,'Detailed instructions and some messages remain in English or Turkish.'))+'</p>')
  if full_local:s=s.replace('Local development only. Not a public service.',esc(ui['Local development only. Not a public service.'].get(lang,'Local development only. Not a public service.')))
  s=s.replace('>Language</label>','>'+esc(ui['Language'].get(lang,'Language'))+'</label>')
  s=s.replace('>Reset search and filters</button>', '>'+esc(translate('Reset search and filters',lang))+'</button>')
  s=patch_links(s,lang)
  s=s.replace('</head>',scripts+'</head>',1);f.write_text(s)
 # Policy content is shared through language-specific query links, avoiding duplicate indexable pages.
 for kind in ('privacy','about'):
  f=out/(kind+'.html');s=f.read_text();original=re.search(r'<section class="tool-panel">(.*?)</section>',s,re.S).group(1)
  heading='Privacy' if kind=='privacy' else 'About';heading_index=11 if kind=='privacy' else 12
  english=re.sub(r'<h1>.*?</h1>',f'<h1>{heading}</h1>',original,count=1)
  if publish:english=english.split('<h2>Operator / İşletmeci</h2>')[0]
  # Keep operator contact in a single shared block in every language.
  operator_block=''
  if publish:
   match=re.search(r'<h2>Operator / İşletmeci</h2>.*$',original,re.S);operator_block=match.group(0) if match else ''
  opts=''.join(f'<option value="{l}">{esc(langs[l][0])}</option>' for l in LANGS)
  sections=[f'<section data-policy-lang="en" lang="en">{english}</section>']
  for lang in LANGS[1:]:
   body=policy['local' if full_local else kind][lang];sections.append(f'<section data-policy-lang="{lang}" lang="{lang}" hidden><h1>{esc(langs[lang][heading_index])}</h1><p>{esc(body)}</p></section>')
  replacement='<section class="tool-panel"><label for="policy-language">Language / Dil</label><select id="policy-language">'+opts+'</select>'+''.join(sections)+operator_block+'</section>'
  s=re.sub(r'<section class="tool-panel">.*?</section>',lambda _:replacement,s,count=1,flags=re.S).replace('href="index.html"','id="policy-home" href="index.html"',1).replace('</body>','<script src="policy-ui.js" defer></script></body>',1)
  f.write_text(s)
 css=out/'style.css';css.write_text(css.read_text()+'\n.locale-control{display:flex;align-items:center;gap:.5rem;flex-wrap:wrap}.locale-control select{max-width:10rem}.locale-control label{font-size:.8rem;margin:0}.locale-note{font-size:.85rem;max-width:72ch;margin:1rem auto;padding:0 1rem;color:inherit}html[data-locale] #lang{display:none}html[dir=rtl] input[type=number],html[dir=rtl] input[type=file],html[dir=rtl] output{direction:ltr}header{flex-wrap:wrap}\n')
