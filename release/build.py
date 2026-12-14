"""Build an isolated static preview; never copies server conversion code or secrets."""
from pathlib import Path
import argparse, json, re, html, shutil
from html.parser import HTMLParser
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
try:
 from .enhance import LOCAL,local_page,enhance
except ImportError:
 from enhance import LOCAL,local_page,enhance
ROOT=Path(__file__).resolve().parents[1]
EXCLUDE=set('qr heic merge split pdfjpg jpgpdf rotate delete reverse pdftext pdfpng pdfcompress txtpdf'.split())
CONVERSION_ASSETS=(
 "browser-conversions.js","pdf-spreadsheet.js","heic-worker.js","libheif.js","pdf-password-worker.js",
 "qpdf-core.js","qpdf-data.js","ocr-worker.js","ocr-engine-worker.js","tesseract.min.js","tesseract-worker.js",
 "tesseract-core.js","media-worker.js","mediabunny.js","mp3-encoder.js",
 "mp3-encoder-worker.js","flac-encoder.js","flac-encoder-worker.js",
)
ASSETS=['style.css','converters.js','app.js','v11-local.js','v12-local.js','v12-image.js','v12-theme.js']
class Catalog(HTMLParser):
 def __init__(self):super().__init__();self.section=-1;self.card=None;self.small=False;self.cards=[]
 def handle_starttag(self,tag,attrs):
  d=dict(attrs)
  if tag=='section' and d.get('class')=='new-directory':self.section+=1
  if tag=='a' and 'data-search' in d:self.card={'id':d['href'].removesuffix('.html'),'search':d['data-search'],'en':'','tr':'','section':self.section}
  if tag=='small' and self.card:self.small=True
 def handle_data(self,data):
  if self.card:self.card['tr' if self.small else 'en']+=data
 def handle_endtag(self,tag):
  if tag=='small':self.small=False
  if tag=='a' and self.card:self.cards.append(self.card);self.card=None

def build(out,domain=None,*,publish=False,operator=None,contact=None,full_local=False):
 if full_local and (publish or domain):raise ValueError("Local engines cannot be included in public/domain builds")
 out=Path(out).resolve();assert out!=ROOT and ROOT not in out.parents, 'Use a separate output directory outside the source tree.'
 if out.exists() and any(out.iterdir()):raise ValueError('Output directory must be empty')
 if domain:
  u=urlsplit(domain)
  if u.scheme!='https' or not u.hostname or not re.fullmatch(r'[a-zA-Z0-9.-]+',u.netloc) or '.' not in u.hostname or u.path not in ('','/') or u.query or u.fragment:raise ValueError('Use a verified HTTPS origin, without path, port, credentials or query.')
  domain=domain.rstrip('/')
 if publish and (not domain or not operator or not contact or not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+",contact) or domain.endswith((".invalid",".test",".localhost",".example"))):raise ValueError("Publish requires a real HTTPS domain, operator name and valid contact email.")
 out.mkdir(parents=True,exist_ok=True)
 p=Catalog();p.feed((ROOT/'index.html').read_text());assert len(p.cards)==125
 cards=[x for x in p.cards if x['section'] not in (1,2) and x['id'] not in EXCLUDE]
 for c in cards:
  s=c['section'];a=c['search'];c['category']='image' if s==4 or (s==0 and ('Image' in a or c['id']=='bmp')) else 'calc' if s==5 or (s==0 and 'Calculator' in a) else 'text' if s in (3,6) or (s==0 and ('Conversion' in a or c['id'] in ('words','base64'))) else 'utility'
 for key,(en,tr,category) in LOCAL.items():cards.append(dict(id=key,en=en,tr=tr,search=tr+" "+en,section=7,category=category))
 for a in ASSETS:shutil.copyfile(ROOT/a,out/a)
 for a in ("local-files.js","tool-experience.js","zip-reader.js","v16-local.js","qr-vendor.js","THIRD-PARTY.txt","batch-image.js","audio-wav.js","pdf-tools.js","pdf-worker.js","pdf-lib.min.js","pdf-reader.js","pdfjs.js","pdfjs-worker.js","favicon.svg",*CONVERSION_ASSETS):shutil.copyfile(ROOT/"release"/a,out/a)
 for model in (ROOT/'release').glob('ocr-model-*.js'):shutil.copyfile(model,out/model.name)
 app=(out/'app.js').read_text();legacy={c['id'] for c in cards if c['section']==0}
 start=app.index('const tools=')+len('const tools=');end=app.index(';const t=',start)
 import ast
 arr=ast.literal_eval(app[start:end]);arr=[x for x in arr if x[0] in legacy]
 app=app[:start]+json.dumps(arr,ensure_ascii=False)+app[end:]
 app=app.replace('PDF, image, media, text and calculation tools. Some conversions use the local preview server.','Image, text and calculation tools. Files stay in your browser.').replace('PDF, görsel, medya, metin ve hesaplama araçları. Bazı dönüşümler yerel test sunucusunu kullanır.','Görsel, metin ve hesaplama araçları. Dosyalar tarayıcınızda kalır.').replace('Browser tools process locally; server tools upload to the local preview server.','Files are processed locally.').replace('Tarayıcı araçları yerel çalışır; sunucu araçları dosyaları yerel test sunucusuna gönderir.','Dosyalar tarayıcıda işlenir.')
 (out/'app.js').write_text(app)
 css=(ROOT/'release/landing.css').read_text();(out/'style.css').write_text((out/'style.css').read_text()+'\n'+css)
 shutil.copyfile(ROOT/'release/landing.js',out/'landing.js')
 def e(s):return html.escape(str(s),quote=True)
 def meta(name):return f'<link rel="canonical" href="{e(domain+"/"+name)}">' if domain else ''
 for c in cards:
  name=c['id']+'.html';s=local_page(c['id']) if c['id'] in LOCAL else (ROOT/name).read_text();assert not re.search(r'<script(?![^>]*\bsrc=)[^>]*>',s,re.I),name
  if c['section']==0:
   s=s.replace('<body data-tool=', '<body class="legacy-tool" data-tool=')
   s=re.sub(r'<nav aria-label="All tools">.*?</nav>', '', s, flags=re.S)
  s=s.replace('</head>',meta(name)+'</head>',1)
  (out/name).write_text(s)
 langs=json.loads((ROOT/'release/i18n.json').read_text());assert len(langs)==10
 for lang,t in langs.items():
  label,headline,desc,search,all_,images,text,calc,utility,found,empty,privacy,about,preview,lim=t
  name='index.html' if lang=='en' else 'index-'+lang+'.html';catlabels=dict(image=images,text=text,calc=calc,utility=utility)
  opts=''.join(f'<option value="{k}"'+(' selected' if k==lang else '')+f'>{e(v[0])}</option>' for k,v in langs.items())
  filters=''.join(f'<button type="button" data-filter="{k}" aria-pressed="false">{e(v)}</button>' for k,v in [('all',all_),*catlabels.items()])
  grid=''.join(f'<a href="{c["id"]}.html'+('?lang='+lang if lang in ('en','tr') and c['section']==0 else '')+f'" data-category="{c["category"]}" data-search="{e(c["search"])}"><span class="category-tag">{e(catlabels[c["category"]])}</span><strong>{e(c["tr"] if lang=="tr" else c["en"])}</strong><small>{e(c["en"] if lang=="tr" else c["tr"])}</small></a>' for c in cards)
  by_id={c['id']:c for c in cards};quick_ids=[('pdf-word','📄'),('20kb','🗜️'),('png','🖼️'),('jpeg','📷'),('words','🔤'),('percent','🧮'),('zip-create','🗂️')];quick='<div class="quick-actions">'+''.join(f'<a class="quick-chip" href="{qid}.html"><span aria-hidden="true">{ico}</span>{e(by_id[qid]["en"])}</a>' for qid,ico in quick_ids if qid in by_id)+'</div>'
  empty_state=(f'<div id="empty" class="directory-empty" hidden><p>{e(empty)}</p>'
               '<button id="reset-search" type="button">Reset search and filters</button></div>')
  s=f'<!doctype html><html lang="{lang}" dir="{"rtl" if lang=="ar" else "ltr"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><meta name="description" content="{e(desc)}"><title>{e(headline)} | NovaTools</title>{meta(name)}<link rel="stylesheet" href="style.css"></head><body><a class="skip-link" href="#directory">{e(all_)}</a><header><b><a href="{name}"><span class="brandmark" aria-hidden="true">N</span>NovaTools</a></b><div class="navcontrols"><label for="language" class="eyebrow">Language</label><select id="language">{opts}</select></div></header><main><section class="release-hero"><h1>{e(headline)}</h1><p>{e(desc)}</p><label for="search">{e(search)}</label><input id="search" type="search" placeholder="{e(search)}" autocomplete="off">{quick}<p class="privacy-note">{e(lim)}</p></section><section id="directory"><nav class="filters" aria-label="{e(all_)}">{filters}</nav><div class="directory-heading"><h2>{e(all_)}</h2><p aria-live="polite">{e(found)}: <strong id="match-count" dir="ltr">{len(cards)}</strong></p></div>{empty_state}<div class="release-grid">{grid}</div></section></main><footer class="release-footer"><p>{e(preview)}</p><a href="privacy.html">{e(privacy)}</a> · <a href="about.html">{e(about)}</a></footer><script src="landing.js" defer></script><script src="v12-theme.js" defer></script></body></html>'
  (out/name).write_text(s)
 for name,title,body in [('privacy.html','Privacy / Gizlilik','<p>Files and text are processed locally on this static preview. No conversion server, ads or analytics. Theme, language and favorite tool IDs may be stored on your device. File names, contents and input text are not saved by the favorites feature. The hosting provider may collect connection logs. Generated external links open third-party services only when you choose to visit them.</p><p>Bu statik önizlemede dosya ve metinler tarayıcıda işlenir; reklam, analiz ve dönüştürme sunucusu yoktur. Tema, dil ve favori araç kimlikleri cihazda saklanabilir. Favori özelliği dosya adlarını, dosya içeriğini veya girdi metnini saklamaz. Barındırma hizmeti bağlantı kayıtları tutabilir.</p>'),('about.html','About / Hakkında',f'<p>NovaTools is an independent preview of {len(cards)} browser-based utilities. No account or upload required. Some tools are format or calculation variants. Calculators are informational; check results before professional use.</p><p>NovaTools, {len(cards)} tarayıcı aracından oluşan bağımsız bir önizlemedir. Profesyonel kullanım öncesi sonuçları doğrulayın.</p>')]:
  (out/name).write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>{title} | NovaTools</title>{meta(name)}<link rel="stylesheet" href="style.css"></head><body><header><b><a href="index.html">NovaTools</a></b></header><main class="tool-shell"><section class="tool-panel"><h1>{title}</h1>{body}</section></main><script src="v12-theme.js" defer></script></body></html>')
 (out/'robots.txt').write_text('User-agent: *\nDisallow: /\n')
 (out/'_headers').write_text("/*\n  Content-Security-Policy: default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n  X-Frame-Options: DENY\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n  X-Robots-Tag: noindex, nofollow\n")
 if domain:
  ns='http://www.sitemaps.org/schemas/sitemap/0.9';ET.register_namespace('',ns);tree=ET.Element('{'+ns+'}urlset')
  for name in sorted([x['id']+'.html' for x in cards]+['index.html','about.html','privacy.html']):ET.SubElement(ET.SubElement(tree,'{'+ns+'}url'),'{'+ns+'}loc').text=domain+'/'+name
  # Preview-only: generated offline as a review file, not advertised in robots.txt.
  ET.ElementTree(tree).write(out/'sitemap-preview.xml',encoding='utf-8',xml_declaration=True)
 heldback=[c for c in p.cards if c['id'] not in {x['id'] for x in cards}];heldback.sort(key=lambda c:(['pdf-word','convert-office','pdf-excel','batch-convert'].index(c['id']) if c['id'] in ('pdf-word','convert-office','pdf-excel','batch-convert') else 99))
 enhance(out,cards,domain,publish,operator,contact,heldback=heldback)
 try:
  from .localize import localize
 except ImportError:
  from localize import localize
 if full_local:
  try:
   from .full_local import add_local
  except ImportError:
   from full_local import add_local
  cards=add_local(out,cards,p.cards)
 localize(out,cards,domain,publish,full_local)
 try:
  from .launch_pages import add_pages
 except ImportError:
  from launch_pages import add_pages
 add_pages(out,domain,publish,operator,contact,full_local)
 for f in sorted(out.glob('*.html')):
  s=f.read_text()
  if 'rel="icon"' not in s and '</head>' in s:f.write_text(s.replace('</head>','<link rel="icon" type="image/svg+xml" href="favicon.svg"><meta name="theme-color" content="#315bd8"></head>',1))
 print(f'{len(cards)} tools; {len(langs)} localized landing pages; {len(p.cards)-len(cards)} tools held back; local server mode={full_local}; ads disabled; publish={publish}')
 return cards
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--domain');ap.add_argument('--publish',action='store_true');ap.add_argument('--operator');ap.add_argument('--contact');a=ap.parse_args();build(a.out,a.domain,publish=a.publish,operator=a.operator,contact=a.contact)
