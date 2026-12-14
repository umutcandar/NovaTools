"""Controlled browser rendering with actual local document-studio requests."""
import base64,io,os,sys,tempfile,threading,urllib.request,urllib.error,json,zipfile
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
from release_check import build,mount
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
from test_v31_word import positioned_fixture,rich_word
from test_v32_word import mixed
from docx import Document
import fitz

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  def post(path,headers,body):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=base64.b64decode(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':base64.b64encode(h.read()).decode('ascii')}
   except urllib.error.HTTPError as e:return {'status':e.code,'body':''}
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    for page,action,filename,source in [('pdf-word.tr.html','word-auto','mixed.pdf',mixed()),('pdf-word.tr.html','word-auto-report','mixed.pdf',mixed()),('pdf-word.tr.html','word-batch','original.pdf',positioned_fixture()),('convert-office.tr.html','word-pdf-batch','document.docx',rich_word()),('convert-office.tr.html','word-pdfa','document.docx',rich_word())]:
     if os.environ.get("NOVA_WORD_ACTION") not in (None,action):continue
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const bytes=new Uint8Array(await opts.body.arrayBuffer());let chunks=[];for(let i=0;i<bytes.length;i+=8192)chunks.push(String.fromCharCode(...bytes.subarray(i,i+8192)));const r=await window.novaLocalPost(path,opts.headers,btoa(chunks.join('')));return new Response(Uint8Array.from(atob(r.body),c=>c.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,page);panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option(action)
     assert panel.locator('input[type=file]').count()==1
     if action=='word-pdf-batch':assert panel.locator('select').last.input_value()=='print'
     f={'name':filename,'mimeType':'application/octet-stream','buffer':source};files=[f,{**f,'name':'second.'+filename.split('.')[-1]}] if action.endswith('batch') else f
     panel.locator('input[type=file]').set_input_files(files);panel.get_by_role('button',name='Gelişmiş işlemi başlat').click();panel.locator('a.download').wait_for(state='visible',timeout=60000)
     with p.expect_download() as dl:panel.locator('a.download').click()
     raw=Path(dl.value.path()).read_bytes()
     if action=='word-auto':assert len(Document(io.BytesIO(raw)).sections)==4
     else:
      with zipfile.ZipFile(io.BytesIO(raw)) as z:
       assert z.testzip() is None
       if action=='word-auto-report':assert json.loads(z.read('conversion-report.json'))['source_pages'][2]['mode']=='ocr-text'
       elif action=='word-pdfa':assert json.loads(z.read('archive-report.json'))['independent_validation']=='not performed'
       elif action=='word-batch':assert len(z.namelist())==2 and all(n.endswith('.docx') for n in z.namelist())
       else:assert len(z.namelist())==2 and all(n.endswith('.pdf') for n in z.namelist())
     assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errs,errs;print('PASS',action,flush=True);p.close()
    p=b.new_page(viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));mount(p,root,'pdf-word.tr.html');panel=p.locator('[data-document-studio]');assert panel.locator('.studio-steps').is_visible();assert panel.locator('.dropzone').is_visible();assert 'sürükleyip' in panel.locator('.studio-drop-hint').inner_text()
    result=panel.evaluate("""async el=>{const bytes=new Uint8Array([37,80,68,70]);const file=new File([bytes],'mixed.pdf',{type:'application/pdf'});const dt=new DataTransfer();dt.items.add(file);const input=el.querySelector('input[type=file]');const label=input.closest('label');label.dispatchEvent(new DragEvent('dragover',{bubbles:true,cancelable:true,dataTransfer:dt}));const dragging=label.classList.contains('dragging');label.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt}));return {dragging,count:input.files.length,name:input.files[0]&&input.files[0].name}}""")
    assert result=={'dragging':True,'count':1,'name':'mixed.pdf'},result;assert panel.locator('.studio-file-chip').is_visible();assert 'mixed.pdf' in panel.locator('.studio-file-chip').inner_text();assert panel.locator('.studio-run').is_visible();panel.locator('.studio-file-remove').click();assert panel.evaluate("document.querySelector('[data-document-studio] input[type=file]').files.length")==0;assert not panel.locator('.studio-file-chip').is_visible();assert not errs,errs;print('PASS drag and drop into studio dropzone',flush=True);p.close()
    b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
