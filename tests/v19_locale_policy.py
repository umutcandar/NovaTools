"""New translation and policy tests; Chromium uses isolated HTML, not live HTTPS."""
import os,tempfile,re,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from release_check import mount,build
from localize import LANGS,EXTRA,read_table
from preflight import audit

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'site';build(root);report=audit(root);assert report['ok'],report['errors']
  guides=read_table('guide-translations.tsv',EXTRA)
  for key,translations in guides.items():
   for lang,guide in translations.items():
    from html import escape
    s=(root/f'{key}.{lang}.html').read_text();assert f'<p class="translated-guide" lang="{lang}">{escape(guide)}</p>' in s,(key,lang)
    assert f'href="privacy.html?lang={lang}"' in s
  print('PASS',len(guides)*len(EXTRA),'translated guides and policy links',flush=True)
  with sync_playwright() as p:
   b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   for kind in ('privacy','about'):
    pg=b.new_page(viewport={'width':390,'height':844});errors=[];pg.on('pageerror',lambda e:errors.append(str(e)));mount(pg,root,kind+'.html')
    for lang in LANGS:
     pg.locator('#policy-language').select_option(lang)
     assert pg.locator('[data-policy-lang]:visible').count()==1
     assert pg.locator('[data-policy-lang]:visible').get_attribute('data-policy-lang')==lang
     assert pg.evaluate('document.documentElement.lang')==lang
     assert pg.evaluate('document.documentElement.dir')==('rtl' if lang=='ar' else 'ltr')
     assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth'),(kind,lang)
     assert pg.locator('#policy-home').get_attribute('href')==('index.html' if lang=='en' else f'index-{lang}.html')
    assert not errors,errors;pg.close()
   print('PASS 20 policy language, home link, RTL and mobile browser checks',flush=True);b.close()
  full=Path(d)/'full';build(full,full_local=True);assert audit(full)['ok'];assert 'Ne publiez pas ce service.' in (full/'privacy.html').read_text();assert 'Cette version statique n’utilise' not in (full/'privacy.html').read_text();print('PASS local policy does not claim browser-only conversions',flush=True)
if __name__=='__main__':main()
