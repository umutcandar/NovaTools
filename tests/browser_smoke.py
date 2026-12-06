"""Run in CI or locally after installing Chromium: python tests/browser_smoke.py."""
import os, io, json, sys, threading, tempfile, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from server import Handler,HTTPServer
from reportlab.pdfgen import canvas
from pypdf import PdfReader
server=HTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start(); url=f'http://127.0.0.1:{server.server_port}'
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(**({"executable_path":os.environ["NOVA_CHROMIUM"]} if os.environ.get("NOVA_CHROMIUM") else {})); page=browser.new_page(accept_downloads=True,viewport={'width':390,'height':844})
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(url);page.locator('#search').fill('filigran');assert page.locator('.new-directory a:visible').count()==1
  page.locator('.new-directory a:visible').click();page.locator('#text').fill('Test watermark')
  with tempfile.TemporaryDirectory() as d:
   pdf=Path(d)/'input.pdf';c=canvas.Canvas(str(pdf));c.drawString(72,720,'Test source');c.save();page.locator('#upload').set_input_files(pdf);page.locator('#go').click();page.locator('#output a').wait_for(timeout=30000)
   with page.expect_download() as dl:page.locator('#output a').click()
   assert 'Test watermark' in PdfReader(dl.value.path()).pages[0].extract_text()
  page.goto(url+'/text-to-binary.html');page.locator('#text-input').fill('A');page.locator('button[type=submit]').click();assert page.locator('#text-output').input_value()=='01000001'
  page.goto(url+'/zip-many.html');page.locator('#upload').set_input_files([{'name':'a.txt','mimeType':'text/plain','buffer':b'a'},{'name':'b.txt','mimeType':'text/plain','buffer':b'b'}]);page.locator('#go').click();page.locator('#output a').wait_for(timeout=30000)
  with page.expect_download() as dl:page.locator('#output a').click()
  with zipfile.ZipFile(dl.value.path()) as z:assert z.read('a.txt')==b'a' and z.read('b.txt')==b'b'
  assert not errors,errors;browser.close();print('Browser smoke passed')
finally:server.shutdown();server.server_close()
