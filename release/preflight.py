"""Offline verification of the generated static package. Does not imply live HTTPS or legal approval."""
import argparse,json,hashlib
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
class Page(HTMLParser):
 def __init__(self):super().__init__();self.robots='';self.links=[];self.canon=[];self.titles=[];self.title=False;self.desc=[];self.scripts=[];self.inline_handlers=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t=='title':self.title=True
  if t=='meta' and a.get('name')=='robots':self.robots=a.get('content','')
  if t=='meta' and a.get('name')=='description':self.desc.append(a.get('content',''))
  if t=='link' and a.get('rel')=='canonical':self.canon.append(a.get('href',''))
  if t=='script':self.scripts.append(a.get('src'))
  self.inline_handlers.extend(k for k in a if k.lower().startswith('on'))
  for k in ('href','src'):
   if k in a:self.links.append(a[k])
 def handle_endtag(self,t):
  if t=='title':self.title=False
 def handle_data(self,s):
  if self.title:self.titles.append(s)
def audit(root,publish=False,*,connected=False):
 root=Path(root).resolve();errors=[];indexable=set();titles=set();pages=list(root.glob('*.html'));manifest={}
 def check(ok,msg):
  if not ok:errors.append(msg)
 check(bool(pages),'No HTML pages')
 for f in sorted(root.rglob('*')):
  if not f.is_file():continue
  rel=f.relative_to(root).as_posix();check(not f.is_symlink(),f'Symlink {rel}');check(f.suffix in ('.html','.css','.js','.txt','.xml','.svg') or rel=='_headers',f'Unexpected artifact {rel}');manifest[rel]={'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
 for f in pages:
  p=Page();p.feed(f.read_text());title=''.join(p.titles).strip();check(bool(title) and title not in titles,f'Duplicate or missing title: {f.name}');titles.add(title)
  check(bool(p.robots),f'Missing robots meta: {f.name}');check(all(p.scripts),f'Inline script: {f.name}');check(not p.inline_handlers,f'Inline event handler: {f.name}');check(all(src and not urlsplit(src).scheme and not urlsplit(src).netloc and not src.startswith('/') for src in p.scripts),f'External script: {f.name}')
  if 'noindex' not in p.robots:
   indexable.add(f.name);check(publish,f'Unexpected indexable page {f.name}');check(len(p.canon)==1 and p.canon[0].endswith('/'+f.name),f'Invalid canonical {f.name}')
  for url in p.links:
   u=urlsplit(url)
   if u.scheme or u.netloc:
    check(url in p.canon or u.scheme in ('https','mailto'),f'Unsupported link {f.name}: {url}');continue
   if not u.path:continue
   target=(root/u.path).resolve();check(target.is_relative_to(root) and target.is_file(),f'Broken link {f.name}: {url}')
 robots=(root/'robots.txt').read_text();headers=(root/'_headers').read_text()
 csp=next((line.split(': ',1)[1] for line in headers.splitlines() if line.strip().startswith('Content-Security-Policy: ')),'')
 directives={x.strip().split()[0]:x.strip().split()[1:] for x in csp.split(';') if x.strip()}
 check(not (connected and publish),'The connected preview must stay noindex')
 check(all(directives.get(k)==v for k,v in {'default-src':["'self'"],'script-src':["'self'","'wasm-unsafe-eval'"],'connect-src':["'self'" if connected else "'none'"],'object-src':["'none'"],'base-uri':["'none'"],'frame-ancestors':["'none'"],'form-action':["'none'"]}.items()),'Release CSP missing or loosened')
 if publish:
  check('Disallow: /' not in robots and 'Sitemap: https://' in robots,'Invalid public robots')
  sm=root/'sitemap.xml';check(sm.is_file(),'Missing sitemap')
  if sm.is_file():
   urls=[x.text for x in ET.parse(sm).getroot().iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')];check(len(urls)==len(indexable) and {urlsplit(x).path.lstrip('/') for x in urls}==indexable,'Sitemap/indexable mismatch');check(all(x.startswith('https://') for x in urls),'Non-HTTPS sitemap URL')
 else:
  check('Disallow: /' in robots and 'X-Robots-Tag: noindex' in headers and not (root/'sitemap.xml').exists(),'Preview indexing not blocked')
 return {'ok':not errors,'mode':'public build' if publish else 'preview','html_pages':len(pages),'indexable_pages':len(indexable),'files':len(manifest),'total_bytes':sum(x['bytes'] for x in manifest.values()),'errors':errors,'files_sha256':manifest,'limitations':['Offline artifact audit only','No live HTTP(S), accessibility, security penetration or advertising approval verified']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('directory');p.add_argument('--publish',action='store_true');p.add_argument('--report',type=Path);a=p.parse_args();r=audit(a.directory,a.publish)
 if a.report:a.report.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({k:v for k,v in r.items() if k!='files_sha256'},indent=2));raise SystemExit(not r['ok'])
