"""Exercise all fourteen V11 text tool interfaces in isolated Chromium."""
import tempfile,os
from pathlib import Path
from playwright.sync_api import sync_playwright
from release_check import mount,build
CASES={'line-count':('a\nb','2'),'remove-duplicates':('a\na\nb','a\nb'),'sort-lines':('b\na','a\nb'),'remove-empty-lines':('a\n\n b','a\n b'),'trim-lines':(' a \n b ','a\nb'),'reverse-text':('a😀','😀a'),'character-count':('a😀','2'),'slug-generator':('Türkçe Ölçüm','turkce-olcum'),'text-to-binary':('A','01000001'),'binary-to-text':('01000001','A'),'json-validate':('{"a":1}','Valid JSON / Geçerli JSON'),'unicode-normalize':('e\u0301','é'),'text-to-codepoints':('A😀','U+0041 U+1F600'),'codepoints-to-text':('U+0041 U+1F600','A😀')}
with tempfile.TemporaryDirectory() as d:
 root=Path(d)/'site';build(root)
 with sync_playwright() as p:
  b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
  for key,(src,expected) in CASES.items():
   pg=b.new_page(viewport={'width':390,'height':844});mount(pg,root,key+'.html');pg.locator('#text-input').fill(src);pg.locator('button[type=submit]').click();assert pg.locator('#text-output').input_value()==expected,key;pg.close();print('PASS',key,flush=True)
  b.close()
print('14/14 V11 text UI output checks passed.')
