"""Priority output regressions in Chromium isolated HTML harness."""
import csv,io,json,os,tempfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from release_check import mount,build

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'site';build(root)
  im=Image.new('RGB',(20,16),'red');buf=io.BytesIO();im.save(buf,format='PNG');fixture={'name':'test.png','mimeType':'image/png','buffer':buf.getvalue()}
  with sync_playwright() as pw:
   b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   def page(name):
    p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});mount(p,root,name);return p
   p=page('jsoncsv.html');p.locator('#a').fill(json.dumps([{'=header':'  =1+1','num':-3,'text':'-3','plus':'+1','at':'@x','tab':'\ttext','ordinary':'a,b','quote':'a"b','full':'＝1'}]));p.locator('#run').click()
   with p.expect_download() as dl:p.locator('#download').click()
   rows=list(csv.reader(io.StringIO(Path(dl.value.path()).read_text())))
   assert rows[0][0]=="'=header" and rows[1]==["'  =1+1",'-3',"'-3","'+1","'@x","'\ttext",'a,b','a"b',"'＝1"],rows
   p.locator('#a').fill('[{}]');assert p.locator('#download').is_hidden() and not p.locator('#result').inner_text();p.locator('#run').click();assert 'nonempty headers' in p.locator('#result').inner_text();p.close();print('PASS CSV formula mitigation, numeric fidelity, escaping, empty columns and stale download',flush=True)
   p=page('webp.html');p.locator('#file').set_input_files(fixture);p.evaluate("()=>{HTMLCanvasElement.prototype.toBlob=function(cb){cb(new Blob(['fake'],{type:'image/png'}))}}");p.locator('#run').click();p.wait_for_function("document.querySelector('#result').textContent.includes('unsupported')");assert p.locator('#download').is_hidden();p.close();print('PASS wrong canvas MIME rejected',flush=True)
   p=page('resize.html');p.locator('#file').set_input_files(fixture);p.locator('#run').click();p.locator('#download').wait_for(state='visible');p.locator('#a').fill('123');assert p.locator('#download').is_hidden() and p.locator('#download').get_attribute('href') is None;p.close();print('PASS legacy image stale output cleared',flush=True)
   p=page('image-brightness.html');p.locator('#image-input').set_input_files(fixture);p.locator('#image-run').click();p.locator('#image-download').wait_for(state='visible');p.locator('#amount').fill('50');assert p.locator('#image-download').is_hidden() and p.locator('#preview').is_hidden();p.close();print('PASS image slider invalidates previous result',flush=True)
   p=page('average.html');[p.locator('#n'+str(i)).fill(v) for i,v in enumerate(('2','4','9'))];p.locator('#calc-form button').click();assert p.locator('#calc-output').inner_text()=='5';p.locator('#n0').fill('10');assert p.locator('#calc-output').inner_text()=='';p.close();print('PASS calculator stale result cleared',flush=True)
   for lang,expected in [('en','Istanbul'),('tr','İstanbul')]:
    p=page('title-case'+('.tr' if lang=='tr' else '')+'.html');p.locator('#text-input').fill('istanbul');p.locator('#text-form button[type=submit]').click();assert p.locator('#text-output').input_value()==expected,(lang,p.locator('#text-output').input_value());p.locator('#text-input').fill('new');assert not p.locator('#text-output').input_value();p.close()
   print('PASS English and Turkish text casing and stale result',flush=True)
   p=b.new_page();p.evaluate("Object.defineProperty(window,'localStorage',{value:{getItem:()=> 'tr',setItem:()=>{}}})");mount(p,root,'textupper.html');assert p.evaluate('document.documentElement.lang')=='en';p.locator('#a').fill('i');p.locator('#run').click();assert p.locator('#result').inner_text()=='I';p.close();print('PASS explicit English selection overrides stored Turkish preference',flush=True)
   p=page('jpeg.html');p.locator('#batch-image-input').set_input_files(fixture);p.locator('#batch-image-run').click();p.locator('#batch-image-download').wait_for(state='visible');p.locator('#batch-image-format').select_option('png');assert p.locator('#batch-image-download').is_hidden();p.close();print('PASS batch settings invalidate old ZIP',flush=True)
   b.close()
if __name__=='__main__':main()
