"""Chromium UI with real local handler via controlled fetch bridge (not live HTTPS)."""
import os,tempfile,threading,urllib.request,urllib.error,io,zipfile,sys
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
from release_check import build,mount
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
from docx import Document
import fitz

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  with fitz.open() as d:
   for i in range(3):d.new_page(width=300,height=400).insert_text((20,40),f'Page {i+1}')
   data=d.tobytes()
  def post(path,headers,body):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=bytes(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':list(h.read())}
   except urllib.error.HTTPError as e:return {'status':e.code,'body':[]}
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    def openpage(name):
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,name);return p,errs
    def pdf_file():return {'name':'sample.pdf','mimeType':'application/pdf','buffer':data}
    p,errs=openpage('reverse.tr.html');panel=p.locator('[data-page-organizer]');panel.locator('input').set_input_files(pdf_file());panel.get_by_role('button',name='Sayfaları yükle').click();panel.locator('.organizer-card').nth(2).wait_for(timeout=20000);assert panel.locator('img').count()==3
    panel.locator('.organizer-card').nth(2).drag_to(panel.locator('.organizer-card').nth(0));assert 'Sayfa 3' in panel.locator('.organizer-card strong').first.inner_text();panel.locator('.organizer-card').nth(2).get_by_role('button',name='Kaldır').click();panel.get_by_role('button',name='Seçilen sırayı kaydet').click();panel.locator('a').wait_for(state='visible',timeout=20000)
    with p.expect_download() as dl:panel.locator('a').click()
    with fitz.open(dl.value.path()) as d:assert [x.get_text().strip() for x in d]==['Page 3','Page 1']
    panel.get_by_role('button',name='Aşağı taşı').first.click();assert panel.locator('a').is_hidden();assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errs,errs;print('PASS visual organizer drag, remove, download, arrow and stale result',flush=True);p.close()
    p,errs=openpage('pdf-watermark.tr.html');panel=p.locator('[data-document-studio]');panel.locator('input[type=file]').set_input_files(pdf_file());panel.locator('input[type=text]').fill('2');panel.locator('textarea').fill('Türkçe açıklama');panel.locator('.studio-run').click();panel.locator('a').wait_for(state='visible',timeout=20000)
    with p.expect_download() as dl:panel.locator('a').click()
    with fitz.open(dl.value.path()) as d:assert 'Türkçe açıklama' in d[1].get_text();assert 'açıklama' not in d[0].get_text()
    assert not errs,errs;print('PASS Turkish UTF-8 annotation download',flush=True);p.close()
    p,errs=openpage('convert-office.html');panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option('office-batch');files=[]
    for i in range(2):
     doc=Document();doc.add_paragraph(f'Batch UI {i}');buf=io.BytesIO();doc.save(buf);files.append({'name':f'Türkçe{i}.docx','mimeType':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','buffer':buf.getvalue()})
    panel.locator('input[type=file]').set_input_files(files);panel.locator('.studio-run').click();panel.locator('a').wait_for(state='visible',timeout=60000)
    with p.expect_download() as dl:panel.locator('a').click()
    with zipfile.ZipFile(dl.value.path()) as z:
     assert len(z.namelist())==2
     for i,name in enumerate(z.namelist()):
      with fitz.open(stream=z.read(name),filetype='pdf') as d:assert f'Batch UI {i}' in d[0].get_text()
    assert not errs,errs;print('PASS multi-file Office UI ZIP with Turkish source names',flush=True);p.close();b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
