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
from openpyxl import Workbook,load_workbook
from pptx import Presentation
from test_v27_next import saved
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
  w=Workbook();w.active['A1']='old';xlsx=saved(w)
  r=Presentation();r.slides.add_slide(r.slide_layouts[5]).shapes.title.text='Original title';pptx=saved(r)
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    for action,name,filename,source,fields in [('redact-searchable','pdf-watermark.tr.html','file.pdf',data,['1']),('xlsx-cell','convert-office.tr.html','file.xlsx',xlsx,['Sheet','A1','=1+1 Türkçe']),('pptx-replace','convert-office.tr.html','file.pptx',pptx,['1','Original title','Yeni başlık']),('docx-recover','convert-office.tr.html','file.docx',word,[])]:
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,name);panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option(action)
     panel.locator('input[type=file]').first.set_input_files({'name':filename,'mimeType':'application/octet-stream','buffer':source});texts=panel.locator('input[type=text]')
     for i,v in enumerate(fields):texts.nth(i).fill(v)
     if action=='redact-searchable':
      for i,v in enumerate(['5','5','70','15']):panel.locator('input[type=number]').nth(i).fill(v)
      panel.locator('input[type=checkbox]').check()
     panel.get_by_role('button',name='Gelişmiş işlemi başlat').click();panel.locator('a.download').wait_for(state='visible',timeout=30000)
     with p.expect_download() as dl:panel.locator('a.download').click()
     result=Path(dl.value.path()).read_bytes()
     if action=='redact-searchable':
      with fitz.open(stream=result,filetype='pdf') as d:assert 'Public line' in d[0].get_text() and 'PRIVATE123' not in d[0].get_text()
     elif action=='xlsx-cell':
      cell=load_workbook(io.BytesIO(result)).active['A1'];assert cell.value=='=1+1 Türkçe' and cell.data_type=='s'
     elif action=='pptx-replace':assert Presentation(io.BytesIO(result)).slides[0].shapes.title.text=='Yeni başlık'
     else:assert result.decode()=='Word preview\n'
     assert not errs,errs;assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');print('PASS',action,flush=True);p.close()
    b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
