"""Browser checks use isolated documents. No live HTTPS or external network."""
import os,tempfile,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from release_check import mount,build
from localize import LANGS,EXTRA,read_table
from preflight import audit

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'site';cards=build(root);r=audit(root);assert r['ok'],r['errors'];assert len(cards)==98 and r['html_pages']==994
  guides=read_table('guide-translations.tsv',EXTRA)
  from html import escape
  for key,rows in guides.items():
   for lang,guide in rows.items():assert f'<p class="translated-guide" lang="{lang}">{escape(guide)}</p>' in (root/f'{key}.{lang}.html').read_text()
  print('PASS',len(guides)*8,'localized guide checks',flush=True)
  with sync_playwright() as p:
   b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   for kind in ('terms','contact','privacy'):
    page=b.new_page(viewport={'width':390,'height':844});errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
    page.evaluate("()=>{let s={'nova-theme':'dark','nova-favorites-v1':'[\"20kb\"]','nova-lang':'tr','unrelated':'keep'};Object.defineProperty(window,'localStorage',{value:{getItem:k=>s[k]??null,setItem:(k,v)=>s[k]=String(v),removeItem:k=>delete s[k]}})}")
    mount(page,root,kind+'.html')
    for lang in LANGS:
     page.locator('#policy-language').select_option(lang);assert page.locator('[data-policy-lang]:visible').count()==1;assert page.locator('[data-policy-lang]:visible').get_attribute('data-policy-lang')==lang;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(kind,lang)
     if kind=='privacy':assert page.locator('#reset-preferences').is_visible()
    if kind=='privacy':
     page.locator('#policy-language').select_option('tr');page.locator('#reset-preferences').click();assert page.locator('#reset-status').inner_text()=='Tercihler temizlendi.';assert page.evaluate("localStorage.getItem('nova-favorites-v1')===null && localStorage.getItem('nova-lang')===null && localStorage.getItem('nova-theme')===null && localStorage.getItem('unrelated')==='keep'")
    assert not errs,errs;page.close()
   print('PASS 30 policy locale/mobile checks and scoped preference reset',flush=True)
   for viewport in ({'width':390,'height':844},{'width':768,'height':1024},{'width':1440,'height':900}):
    page=b.new_page(viewport=viewport);errs=[];page.on('pageerror',lambda e:errs.append(str(e)));mount(page,root,'index-tr.html');assert page.locator('.release-grid a:visible').count()==98;page.locator('#search').fill('pdf');assert 0<page.locator('.release-grid a:visible').count()<98;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errs,errs;page.close()
   print('PASS 3 viewport search/layout checks',flush=True);b.close()
if __name__=='__main__':main()
