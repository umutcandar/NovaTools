"""Build and test static release without public network access."""
import sys,tempfile,re,os,json
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'release'))
from build import build
class Check(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.meta={}
 def handle_starttag(self,t,a):
  d=dict(a)
  if t=='meta':self.meta[d.get('name')]=d.get('content')
  for key in ('href','src'):
   if key in d:self.links.append(d[key])
def mount(page,root,name):
 s=(root/name).read_text();scripts=re.findall(r'<script src="([^"]+)"(?: defer)?></script>',s);s=re.sub(r'<script src="[^"]+"(?: defer)?></script>','',s);s=re.sub(r'<link rel="stylesheet" href="style.css">','',s);page.set_content(s);page.add_style_tag(content=(root/'style.css').read_text());
 for a in scripts:page.add_script_tag(content=(root/a).read_text())
def main():
 with tempfile.TemporaryDirectory() as d:
  out=Path(d)/'static';cards=build(out);assert len(cards)==124
  assert not list(out.glob('*.py')) and not (out/'server.py').exists() and not (out/'convert-office.html').exists()
  pages=list(out.glob('*.html'))
  for f in pages:
   p=Check();p.feed(f.read_text());assert 'noindex' in p.meta['robots'],f
   for l in p.links:
    if not l.startswith('#'):assert (out/urlsplit(l).path).is_file(),(f,l)
  print(f'PASS {len(pages)} static HTML link and noindex checks',flush=True)
  # Domain-aware SEO generation, never removes noindex.
  seo=Path(d)/'seo';build(seo,'https://example.invalid');assert 'https://example.invalid/average.html' in (seo/'average.html').read_text();assert (seo/'sitemap-preview.xml').exists();assert 'Disallow: /' in (seo/'robots.txt').read_text();print('PASS canonical and sitemap preview',flush=True)
  with sync_playwright() as p:
   browser=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}));
   for lang in json.loads((ROOT/'release/i18n.json').read_text()):
    pg=browser.new_page(viewport={'width':390,'height':844});errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));mount(pg,out,'index.html' if lang=='en' else 'index-'+lang+'.html');assert pg.locator('.release-grid a:visible').count()==124;pg.locator('#search').fill('not-a-real-tool-12345');assert pg.locator('#empty').is_visible();pg.locator('#search').fill('');pg.locator('[data-filter=image]').click();assert 0<pg.locator('.release-grid a:visible').count()<124;assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth'),lang;assert not errs,errs;pg.close();print('PASS landing',lang,flush=True)
   for c in cards:
    pg=browser.new_page(viewport={'width':390,'height':844});errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));mount(pg,out,c['id']+'.html');assert pg.locator('main').is_visible();assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth'),c['id'];assert not errs,(c['id'],errs)
    if c['section']==0:assert pg.locator('#work').is_visible(),c['id']
    pg.close()
   print('PASS 124 tool page initialization and mobile width checks',flush=True);browser.close()
if __name__=='__main__':main()
