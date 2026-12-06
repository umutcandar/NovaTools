"""Controlled Chromium bridge to actual localhost worker; not live HTTPS."""
import io,json,os,sys,tempfile,threading,urllib.request,urllib.error,zipfile
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
from release_check import build,mount
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
from docx import Document
from PIL import Image
import fitz

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  with fitz.open() as d:
   p=d.new_page(width=300,height=400);p.insert_text((25,50),'PRIVATE123',fontsize=16);p.insert_text((25,100),'Public line');data=d.tobytes()
  with fitz.open(stream=data,filetype='pdf') as d:d[0].insert_text((20,200),'Changed');other=d.tobytes()
  doc=Document();doc.add_paragraph('Word preview');f=io.BytesIO();doc.save(f);word=f.getvalue()
  def post(path,headers,body):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=bytes(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':list(h.read())}
   except urllib.error.HTTPError as e:return {'status':e.code,'body':[]}
  form=None
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    for action in ['redact-raster','replace-text','form-create','form-fill','form-list','compare-pdf','pdf-preview','office-preview','office-audit','office-repack']:
     name='convert-office.tr.html' if action.startswith('office-') else 'pdf-watermark.tr.html'
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,name);panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option(action)
     source=word if action.startswith('office-') else form if action in ('form-fill','form-list') else data
     panel.locator('input[type=file]').first.set_input_files({'name':'sample.docx' if action.startswith('office-') else 'sample.pdf','mimeType':'application/octet-stream','buffer':source})
     texts=panel.locator('input[type=text]')
     if action=='redact-raster':
      texts.first.fill('1');panel.get_by_role('button',name='Görsel bölge seçimi için sayfayı yükle').click();canvas=panel.locator('canvas');canvas.wait_for(state='visible',timeout=20000);canvas.scroll_into_view_if_needed();box=canvas.bounding_box();p.mouse.move(box['x']+box['width']*.05,box['y']+box['height']*.06);p.mouse.down();p.mouse.move(box['x']+box['width']*.55,box['y']+box['height']*.16,steps=5);p.mouse.up();panel.locator('input[type=checkbox]').check()
     elif action=='replace-text':
      for i,v in enumerate(['1','PRIVATE123','NEW']):texts.nth(i).fill(v)
     elif action=='form-create':
      for i,v in enumerate(['1','customer','Alice']):texts.nth(i).fill(v)
      for i,v in enumerate(['10','35','65','12']):panel.locator('input[type=number]').nth(i).fill(v)
     elif action=='form-fill':texts.nth(0).fill('customer');texts.nth(1).fill('Bob')
     elif action=='compare-pdf':panel.locator('input[type=file]').nth(1).set_input_files({'name':'other.pdf','mimeType':'application/pdf','buffer':other})
     panel.get_by_role('button',name='Gelişmiş işlemi başlat').click();panel.locator('a.download').wait_for(state='visible',timeout=30000)
     with p.expect_download() as dl:panel.locator('a.download').click()
     result=Path(dl.value.path()).read_bytes()
     if action in ('redact-raster','replace-text','form-create','form-fill'):
      with fitz.open(stream=result,filetype='pdf') as d:
       if action=='redact-raster':assert not d[0].get_text();pix=d[0].get_pixmap();assert Image.frombytes('RGB',(pix.width,pix.height),pix.samples).getpixel((40,45))==(0,0,0)
       elif action=='replace-text':assert 'NEW' in d[0].get_text() and 'PRIVATE123' not in d[0].get_text()
       else:assert next(d[0].widgets()).field_value==('Alice' if action=='form-create' else 'Bob');form=result
     elif action=='form-list':assert json.loads(result)['fields'][0]['value']=='Bob'
     elif action=='compare-pdf':
      with zipfile.ZipFile(io.BytesIO(result)) as z:assert json.loads(z.read('comparison.json'))['pages'][0]['changed_pixel_percent']>0
     elif action in ('pdf-preview','office-preview'):assert result.startswith(b'\x89PNG');assert panel.locator('img').is_visible();p.wait_for_function("document.querySelector('[data-document-studio] img').naturalWidth > 0")
     elif action=='office-audit':assert json.loads(result)['crc_ok']
     elif action=='office-repack':assert Document(io.BytesIO(result)).paragraphs[0].text=='Word preview'
     assert not errs,errs;assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');print('PASS',action,flush=True);p.close()
    b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
