"""Chromium UI + real local handler via an isolated fetch bridge; not live HTTPS."""
import os,tempfile,threading,urllib.request,urllib.error
from pathlib import Path
from http.server import HTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from release_check import build,mount
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler
import fitz

def main():
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/'site';build(root,full_local=True)
  class Local(Handler):asset_root=root.resolve()
  srv=HTTPServer(('127.0.0.1',0),Local);th=threading.Thread(target=srv.serve_forever,daemon=True);th.start();base=f'http://127.0.0.1:{srv.server_port}'
  with fitz.open() as d:
   for i in range(3):d.new_page(width=200,height=300).insert_text((20,40),f'Page {i+1}')
   data=d.tobytes()
  try:
   with sync_playwright() as pw:
    b=pw.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}));p=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];p.on('pageerror',lambda e:errs.append(str(e)))
    def post(path,headers,body):
     try:
      with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,data=bytes(body),method='POST'),timeout=125) as h:return {'status':h.status,'mime':h.headers.get('Content-Type'),'disposition':h.headers.get('Content-Disposition'),'body':list(h.read())}
     except urllib.error.HTTPError as e:return {'status':e.code,'body':[]}
    p.expose_function('novaLocalPost',post)
    p.evaluate("""()=>{window.fetch=async(path,opts)=>{const r=await window.novaLocalPost(path,opts.headers,Array.from(new Uint8Array(await opts.body.arrayBuffer())));return new Response(new Uint8Array(r.body),{status:r.status,headers:{'Content-Type':r.mime||'application/octet-stream','Content-Disposition':r.disposition||''}})}}""")
    mount(p,root,'split.tr.html');panel=p.locator('[data-document-studio]');panel.locator('h2').wait_for();assert 'Gelişmiş belge' in panel.locator('h2').inner_text();panel.locator('input[type=file]').set_input_files({'name':'sample.pdf','mimeType':'application/pdf','buffer':data});panel.locator('input[type=text]').fill('3,1');panel.locator('.studio-run').click();panel.locator('a').wait_for(state='visible',timeout=20000)
    with p.expect_download() as dl:panel.locator('a').click()
    with fitz.open(dl.value.path()) as d:assert [x.get_text().strip() for x in d]==['Page 3','Page 1']
    panel.locator('input[type=text]').fill('4');assert panel.locator('a').is_hidden();panel.locator('.studio-run').click();p.wait_for_function("document.querySelector('[data-document-studio] [role=status]').textContent.includes('başarısız')");assert panel.locator('a').is_hidden();assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errs,errs;print('PASS Turkish mobile UI, real PDF download, invalid page and stale result',flush=True)
    p.close();p=b.new_page(viewport={'width':390,'height':844});p.on('pageerror',lambda e:errs.append(str(e)));mount(p,root,'convert-office.html');panel=p.locator('[data-document-studio]');panel.locator('h2').wait_for();panel.locator('select').first.select_option('office-format');assert panel.locator('select').last.locator('option').count()==6;assert p.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errs,errs;print('PASS Office format selector and mobile layout',flush=True);b.close()
  finally:srv.shutdown();srv.server_close();th.join()
if __name__=='__main__':main()
