"""Controlled Chromium UI with real local server and downloads."""
import io,os,sys,tempfile,threading,urllib.request,urllib.error
from pathlib import Path
from http.server import HTTPServer
from playwright.sync_api import sync_playwright
from release_check import build,mount
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
from openpyxl import load_workbook
from pptx import Presentation
from test_v29_visual import VisualTests,saved

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  def post(path,headers,body):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=bytes(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':list(h.read())}
   except urllib.error.HTTPError as e:return {'status':e.code,'body':[]}
  fixtures=VisualTests()
  import fitz
  with fitz.open() as d:
   page=d.new_page();page.insert_text((40,90),'Original word',fontsize=18);page.insert_text((40,150),'Keep line',fontsize=18);pdf=d.tobytes()
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
    for action,filename,source in [('xlsx-grid-expand','file.xlsx',saved(fixtures.workbook())),('pptx-grid-save','file.pptx',fixtures.presentation()),('replace-unicode','file.pdf',pdf)]:
     p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)));p.expose_function('novaLocalPost',post);p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""");mount(p,root,'pdf-watermark.tr.html' if action=='replace-unicode' else 'convert-office.tr.html');panel=p.locator('[data-document-studio]');panel.locator('select').first.select_option(action);panel.locator('input[type=file]').first.set_input_files({'name':filename,'mimeType':'application/octet-stream','buffer':source})
     if action=='xlsx-grid-expand':
      panel.get_by_role('button',name='Çalışma kitabını yükle').click();panel.get_by_role('textbox',name='A1',exact=True).fill('Yeni hücre');panel.get_by_role('textbox',name='L20',exact=True).fill('=1+1');panel.get_by_role('textbox',name='B2',exact=True).fill('24.5')
     elif action=='pptx-grid-save':
      panel.get_by_role('button',name='Seçili slaytı yükle').click();panel.get_by_role('img',name='Orijinal slayt önizlemesi').wait_for(state='visible',timeout=60000);assert panel.get_by_role('img',name='Orijinal slayt önizlemesi').evaluate('(img)=>img.complete&&img.naturalWidth>0');panel.get_by_role('textbox',name='Metin parçası 1',exact=True).fill('Türkçe');panel.get_by_role('textbox',name='Metin parçası 2',exact=True).fill('Yeni')
     else:
      panel.locator('input[type=text]').nth(0).fill('1');panel.get_by_role('button',name='Seçilebilir PDF metnini yükle').click();panel.get_by_role('button',name='Original word',exact=True).click();assert panel.locator('input[type=text]').nth(1).input_value()=='Original word';panel.locator('input[type=text]').nth(2).fill('New text')
     assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
     panel.get_by_role('button',name='Gelişmiş işlemi başlat').click();panel.locator('a.download').wait_for(state='visible',timeout=60000)
     with p.expect_download() as dl:panel.locator('a.download').click()
     result=Path(dl.value.path()).read_bytes()
     if action=='xlsx-grid-expand':
      out=load_workbook(io.BytesIO(result));assert out.active['A1'].value=='Yeni hücre' and out.active['L20'].value=='=1+1' and out.active['L20'].data_type=='s' and out.active['B2'].value==24.5
     elif action=='pptx-grid-save':
      out=Presentation(io.BytesIO(result));assert out.slides[0].shapes[0].text=='TürkçeYeni' and out.slides[1].shapes[0].text=='Other';panel.get_by_role('textbox',name='Metin parçası 1',exact=True).fill('changed');assert panel.locator('a.download').is_hidden()
     else:
      with fitz.open(stream=result,filetype='pdf') as d:assert 'New text' in d[0].get_text() and 'Keep line' in d[0].get_text()
     assert not errs,errs;print('PASS',action,flush=True);p.close()
    b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
