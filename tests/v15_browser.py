"""Browser downloads from independent ZIP fixtures, without network."""
import io,os,tempfile,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from release_check import build,mount

def make(items,method=zipfile.ZIP_DEFLATED):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w',compression=method) as z:
  for name,data in items:z.writestr(name,data)
 return b.getvalue()

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'static';build(root)
  with sync_playwright() as p:
   browser=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   def run(key,data):
    pg=browser.new_page(accept_downloads=True,viewport={'width':390,'height':844});errors=[];pg.on('pageerror',lambda e:errors.append(str(e)));mount(pg,root,key+'.html');pg.locator('#archive-input').set_input_files({'name':'sample.zip','mimeType':'application/zip','buffer':data});pg.locator('#archive-run').click();pg.wait_for_function('!document.querySelector("#archive-run").disabled');assert not errors,errors;assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth');return pg
   items=[('ölçüm.txt','Türkçe ölçüm 123'.encode()*100),('binary.dat',bytes(range(256))),('empty.txt',b'')]
   pg=run('zip-list',make(items));assert pg.locator('#archive-results li').count()==3;assert 'CRC not verified' in pg.locator('#archive-status').inner_text();assert pg.locator('#archive-results a').count()==0;pg.close();print('PASS list, no false CRC claim',flush=True)
   for method in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
    pg=run('unzip-many',make(items,method));assert 'CRC verified' in pg.locator('#archive-status').inner_text(),pg.locator('#archive-status').inner_text();assert pg.locator('#archive-results a').count()==3
    for i,(name,expected) in enumerate(items):
     with pg.expect_download() as dl:pg.locator('#archive-results a').nth(i).click()
     assert dl.value.suggested_filename==name;assert Path(dl.value.path()).read_bytes()==expected
    pg.close();print('PASS real ZIP extraction',method,flush=True)
   pg=run('zip-extract',make(items[:1]));assert pg.locator('#archive-results a').count()==1;pg.close();print('PASS single-file extraction',flush=True)
   for data,msg in [(make(items),'Exactly one'),(make([('../evil.txt',b'bad')]),'Unsafe'),(b'broken zip','ZIP size')]:
    pg=run('zip-extract',data);assert msg in pg.locator('#archive-status').inner_text(),pg.locator('#archive-status').inner_text();assert pg.locator('#archive-results a').count()==0;pg.close();print('PASS reject',msg,flush=True)
   browser.close()
if __name__=='__main__':main()
