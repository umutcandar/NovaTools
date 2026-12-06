import io,os,tempfile
from pathlib import Path
from PIL import Image
from pypdf import PdfReader
from playwright.sync_api import sync_playwright
from release_check import build,mount

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'static';build(root)
  with sync_playwright() as p:
   b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   def page(key):
    pg=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});mount(pg,root,key+'.html');return pg
   def download(pg,selector):
    pg.locator(selector).wait_for(state='visible',timeout=10000)
    with pg.expect_download() as dl:pg.locator(selector).click()
    return Path(dl.value.path()).read_bytes()
   pg=page('qr');pg.locator('#v16-ssid').fill('NovaNet');pg.locator('#v16-pass').fill('pass:123;');pg.locator('#v16-run').click();raw=download(pg,'#v16-download');im=Image.open(io.BytesIO(raw));assert im.format=='PNG' and im.width==im.height
   try:
    import cv2,numpy as np
    value,_,_=cv2.QRCodeDetector().detectAndDecode(np.array(im.convert('RGB')));assert value=='WIFI:T:WPA;S:NovaNet;P:pass\\:123\\;;;' ,repr(value)
    print('PASS QR independent decoder',flush=True)
   except ImportError: print('SKIP independent decoder: OpenCV missing',flush=True)
   pg.close()
   pg=page('txtpdf');pg.locator('#v16-text').fill('Türkçe ölçüm 123\n'*50);pg.locator('#v16-run').click();pdf=PdfReader(io.BytesIO(download(pg,'#v16-download')));assert len(pdf.pages)==2 and all(len(p.images)==1 for p in pdf.pages);print('PASS two-page raster text PDF, valid page images',flush=True);pg.close()
   pg=page('jpgpdf');files=[]
   for n,c in enumerate([(255,0,0),(0,255,0),(0,0,255)]):
    buf=io.BytesIO();Image.new('RGB',(60,30),c).save(buf,'JPEG');files.append({'name':f'{n}.jpg','mimeType':'image/jpeg','buffer':buf.getvalue()})
   pg.locator('#offline-input').set_input_files(files);pg.locator('#offline-run').click();pdf=PdfReader(io.BytesIO(download(pg,'#offline-download')));assert len(pdf.pages)==3
   for i,p in enumerate(pdf.pages): assert p.images[0].image.convert('RGB').getpixel((0,0))[i]>245
   print('PASS 3-page JPEG PDF, page order and pixel checks',flush=True);pg.close();b.close()
if __name__=='__main__':main()
