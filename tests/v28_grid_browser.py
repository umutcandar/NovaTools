"""Controlled Chromium UI to real localhost worker, without live navigation."""
import io,os,sys,tempfile,threading,urllib.request,urllib.error
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
from release_check import build,mount
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
from openpyxl import Workbook,load_workbook
from PIL import ImageFont
from docx import Document
import fitz
from test_v27_next import saved

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  def post(path,headers,body):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=bytes(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':list(h.read())}
   except urllib.error.HTTPError as e:return {'status':e.code,'body':[]}
  w=Workbook();w.active.title='Veriler';w.active['A1']='old';w.active['B2']=42;w.create_sheet('Other')['A1']='keep';xlsx=saved(w)
  word=Document();word.add_paragraph().add_run('Original word').bold=True;docx=saved(word)
  with fitz.open() as d:
   p=d.new_page();p.insert_font(fontname='Original',fontfile=ImageFont.truetype('DejaVuSans.ttf',12).path);p.insert_text((40,90),'İstanbul Türkiye',fontname='Original',fontsize=18);pdf=d.tobytes()
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    for action,name,filename,source in [('xlsx-grid-save','convert-office.tr.html','file.xlsx',xlsx),('replace-unicode','pdf-watermark.tr.html','file.pdf',pdf),('docx-replace','convert-office.tr.html','file.docx',docx)]:
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,name);panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option(action);panel.locator('input[type=file]').first.set_input_files({'name':filename,'mimeType':'application/octet-stream','buffer':source})
     if action=='xlsx-grid-save':
      panel.get_by_role('button',name='Çalışma kitabını yükle').click();panel.get_by_role('textbox',name='A1',exact=True).wait_for();panel.get_by_role('textbox',name='A1',exact=True).fill('Türkçe = test');panel.get_by_role('textbox',name='B2',exact=True).fill('24.5');assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),p.evaluate('document.documentElement.scrollWidth');
     else:
      for i,v in enumerate(['1','İstanbul Türkiye','Şişli Çığ'] if action=='replace-unicode' else ['Original word','Türkçe yazı']):panel.locator('input[type=text]').nth(i).fill(v)
     panel.get_by_role('button',name='Gelişmiş işlemi başlat').click();panel.locator('a.download').wait_for(state='visible',timeout=30000)
     with p.expect_download() as dl:panel.locator('a.download').click()
     result=Path(dl.value.path()).read_bytes()
     if action=='xlsx-grid-save':
      out=load_workbook(io.BytesIO(result));assert out.active['A1'].value=='Türkçe = test' and out.active['B2'].value==24.5 and out['Other']['A1'].value=='keep';panel.get_by_role('textbox',name='A1',exact=True).fill('changed');assert panel.locator('a.download').is_hidden()
     elif action=='docx-replace':
      out=Document(io.BytesIO(result));assert out.paragraphs[0].text=='Türkçe yazı' and out.paragraphs[0].runs[0].bold
     else:
      with fitz.open(stream=result,filetype='pdf') as d:assert 'Şişli Çığ' in d[0].get_text() and 'İstanbul Türkiye' not in d[0].get_text()
     assert not errs,errs;print('PASS',action,flush=True);p.close()
    b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
