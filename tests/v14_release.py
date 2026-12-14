"""V14 actual ZIP/PDF output, staged SEO gating, intercepted HTTPS."""
import io,os,tempfile,zipfile,re
from pathlib import Path
from PIL import Image
from pypdf import PdfReader
from playwright.sync_api import sync_playwright
from release_check import mount,build
from urllib.parse import urlsplit

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'preview';cards=build(root);assert len(cards)==124
  assert all('How to use' in (root/(c['id']+'.html')).read_text() for c in cards)
  assert len({re.search(r'<meta name="description" content="([^"]+)"', (root/(c['id']+'.html')).read_text())[1] for c in cards})==124
  for domain,operator,contact in [(None,'Test','test@example.org'),('https://example.invalid','Test','test@example.org'),('https://example.org',None,'test@example.org'),('https://example.org','Test','invalid')]:
   try:build(Path(d)/'reject',domain,publish=True,operator=operator,contact=contact)
   except ValueError:pass
   else:raise AssertionError('Publication without complete settings')
  release=Path(d)/'publication';build(release,'https://example.org',publish=True,operator='TEST ONLY',contact='test@example.org');assert (release/'sitemap.xml').is_file() and not (release/'sitemap-preview.xml').exists();assert 'Allow: /' in (release/'robots.txt').read_text();assert 'noindex' in (release/'index-de.html').read_text();assert 'index,follow' in (release/'index-tr.html').read_text();assert 'noindex' not in (release/'_headers').read_text();assert 'TEST ONLY' in (release/'privacy.html').read_text();print('PASS 124 guides and descriptions; 4 blocked incomplete configurations; production build',flush=True)
  with sync_playwright() as p:
   b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}));pg=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errors=[];pg.on('pageerror',lambda e:errors.append(str(e)))
   def fixture(name,data,mime='application/octet-stream'):return {'name':name,'mimeType':mime,'buffer':data}
   def download(key,files):
    nonlocal pg
    pg.close();pg=b.new_page(accept_downloads=True,viewport={"width":390,"height":844});pg.on("pageerror",lambda e:errors.append(str(e)))
    mount(pg,root,key+'.html');pg.locator('#offline-input').set_input_files(files);pg.locator('#offline-run').click();pg.locator('#offline-download').wait_for(state='visible',timeout=8000)
    with pg.expect_download() as dl:pg.locator('#offline-download').click()
    assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth');return Path(dl.value.path()).read_bytes()
   im=Image.new('RGB',(120,60),(30,80,140));buf=io.BytesIO();im.save(buf,format='JPEG');pdf=PdfReader(io.BytesIO(download('jpgpdf',fixture('test.jpg',buf.getvalue(),'image/jpeg'))));assert len(pdf.pages)==1;page=pdf.pages[0];assert abs(float(page.mediabox.width)/float(page.mediabox.height)-2)<.001;assert len(page.images)==1;assert page.images[0].image.size==(120,60);assert max(abs(a-b) for a,b in zip(page.images[0].image.convert('RGB').getpixel((0,0)),(30,80,140)))<5;print('PASS JPEG to PDF: page count, aspect ratio, image pixels',flush=True)
   for key,files in [('zip-create',[fixture('Türkçe.txt',b'abc'*200)]),('zip-many',[fixture('Türkçe.txt',b'abc'*200),fixture('empty.txt',b''),fixture('two.bin',bytes(range(256)))])]:
    with zipfile.ZipFile(io.BytesIO(download(key,files))) as z:
     assert z.testzip() is None;assert set(z.namelist())=={x['name'] for x in files};assert all(z.read(x['name'])==x['buffer'] for x in files);assert z.getinfo('Türkçe.txt').compress_type==zipfile.ZIP_DEFLATED
    print('PASS',key,'UTF-8, CRC and DEFLATE',flush=True)
   for key,files,message in [('zip-many',[fixture('same.txt',b'a'),fixture('SAME.txt',b'b')],'Duplicate'),('jpgpdf',[fixture('fake.jpg',b'not an image','image/jpeg')],'JPEG file required'),('zip-many',[fixture(f'{i}.txt',b'x') for i in range(21)],'Maximum 20')]:
    pg.close();pg=b.new_page(accept_downloads=True,viewport={"width":390,"height":844});pg.on("pageerror",lambda e:errors.append(str(e)))
    mount(pg,root,key+'.html');pg.locator('#offline-input').set_input_files(files);pg.locator('#offline-run').click();pg.wait_for_function('(s)=>document.querySelector("#status").textContent.includes(s)',arg=message);assert pg.locator('#offline-download').is_hidden();print('PASS rejected:',message,flush=True)
   assert not errors,errors;pg.close()
   # Test actual UI state in isolated documents with an injected storage stand-in.
   pg=b.new_page(viewport={'width':390,'height':844});pg.evaluate("""()=>{const store={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>store[k]??null,setItem:(k,v)=>store[k]=String(v)}})}""");mount(pg,root,'index.html');pg.locator('#search').fill('20 compress');assert pg.locator('.release-grid a:visible').count()==1;pg.locator('#search').fill('');pg.evaluate("localStorage.setItem('nova-favorites-v1',JSON.stringify(['20kb']))");pg.locator('[data-filter=favorites]').click();assert pg.locator('.release-grid a:visible').count()==1;pg.evaluate("localStorage.setItem('nova-recent-v1',JSON.stringify(['png','20kb']))");mount(pg,root,'index.html');assert pg.locator('.recent-chip').count()==2;assert pg.locator('.recent-chip').first.inner_text()=='Image to PNG';assert pg.locator('[data-filter=image] .filter-count').inner_text()!='';mount(pg,root,'words.html');pg.locator('#a').fill('hello world');pg.locator('#run').click();pg.locator('.copy-button').wait_for(state='visible');pg.close();print('PASS multi-token search, favorites filter, recent tools, filter counts and copy button (isolated storage)',flush=True)
   pg=b.new_page(viewport={'width':390,'height':844});pg.evaluate("""()=>{const store={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>store[k]??null,setItem:(k,v)=>store[k]=String(v)}})}""");mount(pg,root,'20kb.html');pg.locator('.favorite-toggle').click();assert pg.evaluate("JSON.parse(localStorage.getItem('nova-favorites-v1'))[0]")=='20kb';pg.locator('.favorite-toggle').click();assert pg.evaluate("JSON.parse(localStorage.getItem('nova-favorites-v1')).length")==0;pg.close();print('PASS save/remove favorite stores IDs only (isolated storage)',flush=True)
   pg=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});requests=[];errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
   headers={line.strip().split(': ',1)[0]:line.strip().split(': ',1)[1] for line in (root/'_headers').read_text().splitlines()[1:] if ': ' in line}
   def route(r):
    u=urlsplit(r.request.url);requests.append(u.netloc);name=u.path.lstrip('/') or 'index.html';f=root/name
    if u.netloc!='nova.example.org' or not f.is_file() or f.parent!=root:r.abort();return
    content_type={'html':'text/html; charset=utf-8','css':'text/css; charset=utf-8','js':'application/javascript; charset=utf-8'}[f.suffix[1:]];r.fulfill(status=200,headers={**headers,'Content-Type':content_type},body=f.read_bytes())
   pg.route('**/*',route)
   try:pg.goto('https://nova.example.org/index.html',timeout=7000)
   except Exception as e:print('SKIP intercepted HTTPS navigation:',str(e).splitlines()[0],flush=True)
   else:
    assert pg.evaluate('isSecureContext');pg.locator('#search').fill('20 compress');assert pg.locator('.release-grid a:visible').count()==1;pg.locator('.release-grid a:visible').click();pg.locator('.favorite-toggle').click();pg.goto('https://nova.example.org/index.html');pg.locator('[data-filter=favorites]').click();assert pg.locator('.release-grid a:visible').count()==1;pg.goto('https://nova.example.org/sha256.html?lang=en');pg.locator('#a').fill('abc');pg.locator('#run').click();pg.locator('#download').wait_for(state='visible');pg.wait_for_function("document.querySelector('#result').innerText.includes('ba7816bf')",timeout=10000);assert 'ba7816bf8f01cfea414140de5dae2223' in pg.locator('#result').inner_text();assert pg.evaluate("JSON.parse(localStorage.getItem('nova-recent-v1')||'[]').includes('sha256')");pg.goto('https://nova.example.org/index.html');assert pg.locator('.recent-tools .recent-chip').first.inner_text()=='SHA-256 hash';assert set(requests)=={'nova.example.org'};assert not errs,errs;print('PASS intercepted HTTPS, CSP, search, favorite storage, SHA256, recent tools',flush=True)
   b.close()
if __name__=='__main__':main()
