"""Controlled browser rendering with actual local document-studio requests."""
import io,os,sys,tempfile,threading,urllib.request,urllib.error,json,zipfile
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
from release_check import build,mount
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
from test_v31_word import positioned_fixture,rich_word
from docx import Document
import fitz

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  def post(path,headers,body):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=bytes(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':list(h.read())}
   except urllib.error.HTTPError as e:return {'status':e.code,'body':[]}
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    for page,action,filename,source in [('pdf-word.tr.html','word-positioned','original.pdf',positioned_fixture()),('convert-office.tr.html','word-pdf','document.docx',rich_word()),('convert-office.tr.html','word-pdf-report','document.docx',rich_word())]:
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,page);panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option(action)
     assert panel.locator('input[type=file]').count()==1
     if action.startswith('word-pdf'):assert panel.locator('select').last.input_value()=='print'
     panel.locator('input[type=file]').set_input_files({'name':filename,'mimeType':'application/octet-stream','buffer':source});panel.get_by_role('button',name='Gelişmiş işlemi başlat').click();panel.locator('a.download').wait_for(state='visible',timeout=60000)
     with p.expect_download() as dl:panel.locator('a.download').click()
     raw=Path(dl.value.path()).read_bytes()
     if action=='word-positioned':assert len(Document(io.BytesIO(raw)).sections)==2
     elif action=='word-pdf':
      with fitz.open(stream=raw,filetype='pdf') as d:assert len(d)==2 and 'Türkçe ölçüm: 123' in d[0].get_text()
     else:
      with zipfile.ZipFile(io.BytesIO(raw)) as z:assert json.loads(z.read('conversion-report.json'))['page_count']==2
     assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errs,errs;print('PASS',action,flush=True);p.close()
    b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
