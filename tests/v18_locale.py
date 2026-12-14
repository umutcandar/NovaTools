"""Offline language coverage, links and actual Chromium output regressions."""
import os,sys,tempfile,re
from pathlib import Path
from html.parser import HTMLParser
from playwright.sync_api import sync_playwright
from release_check import mount,build
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'release'))
from localize import LANGS,EXTRA,read_table
from preflight import audit

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'site';cards=build(root);r=audit(root);assert r['ok'],r['errors'];assert r['html_pages']==1254
  titles=read_table('titles.tsv',EXTRA);ui=read_table('ui.tsv',LANGS[1:]);n=0
  for c in cards:
   for lang in LANGS:
    name=c['id']+'.html' if lang=='en' else f'{c["id"]}.{lang}.html';s=(root/name).read_text();assert '<option value="'+name+'" selected' in s
    if lang!='en':
     title=c['tr'] if lang=='tr' else titles[c['id']][lang]
     from html import escape
     assert f'<html lang="{lang}"' in s and escape(title) in s and 'noindex,nofollow' in s,(name,title)
     assert f'href="index-{lang}.html"' in s
    n+=1
  print('PASS',n,'tool locale pages and same-tool selectors; 1254 HTML audit',flush=True)
  with sync_playwright() as p:
   b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   for lang in LANGS:
    for key in ('average','line-count','resize'):
     pg=b.new_page(viewport={'width':390,'height':844});errors=[];pg.on('pageerror',lambda e:errors.append(str(e)));name=key+'.html' if lang=='en' else f'{key}.{lang}.html';mount(pg,root,name)
     assert pg.locator('#tool-language').input_value()==name
     assert pg.evaluate('document.documentElement.lang')==lang,(key,lang)
     assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth'),(key,lang)
     if lang=='en':assert not pg.locator('.tool-guide p[lang="tr"]').first.is_visible()
     if lang=='tr':assert not pg.locator('.tool-guide p[lang="en"]').first.is_visible()
     assert pg.evaluate('document.documentElement.dir')==('rtl' if lang=='ar' else 'ltr') if lang!='en' else True
     if key=='average':
      for i,v in enumerate(('2','4','9')):pg.locator('#n'+str(i)).fill(v)
      pg.locator('#calc-form button').click();assert pg.locator('#calc-output').inner_text()=='5'
      if lang!='en':assert pg.locator('#calc-form button').inner_text()==ui['Calculate'][lang]
     elif key=='line-count':
      pg.locator('#text-input').fill('Türkçe\nहिन्दी\nالعربية');pg.locator('#local-form button').click();assert pg.locator('#text-output').input_value()=='3'
     else:
      assert pg.locator('#work').is_visible()
      if lang!='en':assert pg.locator('#run').inner_text()==ui['Run'][lang]
      if lang!='en':assert ui['Width (px)'][lang] in pg.locator('#fields').inner_text()
     assert not errors,(lang,key,errors);pg.close()
    print('PASS',lang,'calculation, text output, legacy image UI and mobile layout',flush=True)
   pg=b.new_page();pg.evaluate("()=>{let s={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>s[k]??null,setItem:(k,v)=>s[k]=String(v)}})}");pg.evaluate("localStorage.setItem('nova-favorites-v1',JSON.stringify(['20kb']))");mount(pg,root,'index-fr.html');pg.locator('[data-filter=favorites]').click();assert pg.locator('.release-grid a:visible').count()==1;assert pg.locator('.release-grid a:visible').get_attribute('href')=='20kb.fr.html';pg.close();b.close()
   print('PASS favorites use same ID across languages',flush=True)
if __name__=='__main__':main()
