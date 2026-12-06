"""Chromium test with actual localhost worker via controlled bridge."""
import base64,io,json,os,sys,tempfile,threading,urllib.request,urllib.error,zipfile
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
from release_check import build,mount
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
from docx import Document
from pptx import Presentation
import fitz

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  with fitz.open() as d:
   for i in range(3):d.new_page(width=300,height=400).insert_text((30,50),f'Page {i+1}')
   data=d.tobytes()
  def post(path,headers,body):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=bytes(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':list(h.read())}
   except urllib.error.HTTPError as e:return {'status':e.code,'body':[]}
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    cases=[('pdf-word.tr.html','word-facsimile'),('pdf-word.html','powerpoint-text'),('split.tr.html','split-groups'),('rotate.html','crop-pages'),('convert-office.tr.html','office-combine')]
    for name,action in cases:
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,name);panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option(action)
     if action=='office-combine':
      files=[]
      for i in range(2):
       doc=Document();doc.add_paragraph(f'Batch {i}');buf=io.BytesIO();doc.save(buf);files.append({'name':f'Türkçe{i}.docx','mimeType':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','buffer':buf.getvalue()})
      panel.locator('input[type=file]').set_input_files(files)
     else:panel.locator('input[type=file]').set_input_files({'name':'sample.pdf','mimeType':'application/pdf','buffer':data})
     if action=='split-groups':panel.locator('input[type=text]').fill('3,1;2')
     panel.locator('.studio-run').click();panel.locator('a').wait_for(state='visible',timeout=60000)
     with p.expect_download() as dl:panel.locator('a').click()
     path=dl.value.path()
     if action=='word-facsimile':assert len(Document(path).inline_shapes)==3
     elif action=='powerpoint-text':assert Presentation(path).slides[0].shapes[0].text=='Page 1'
     elif action=='split-groups':
      with zipfile.ZipFile(path) as z:
       with fitz.open(stream=z.read('part-01.pdf'),filetype='pdf') as d:assert [x.get_text().strip() for x in d]==['Page 3','Page 1']
     elif action=='crop-pages':
      with fitz.open(path) as d:assert abs(d[0].rect.width-270)<.01
     else:
      with fitz.open(path) as d:assert [x.get_text().strip() for x in d]==['Batch 0','Batch 1']
     assert not errs,errs;assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');print('PASS',action,flush=True);p.close()
    b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
