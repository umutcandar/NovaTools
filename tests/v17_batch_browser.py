import io,os,tempfile,zipfile
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from release_check import mount,build

def fixture(name,fmt,color):
    b=io.BytesIO();Image.new('RGB',(100,50),color).save(b,fmt);return {'name':name,'mimeType':'image/'+('jpeg' if fmt=='JPEG' else fmt.lower()),'buffer':b.getvalue()}
def main():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/'static';build(root)
        with sync_playwright() as p:
            b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}));files=[fixture('Türkçe.png','PNG',(220,20,30)),fixture('other.jpg','JPEG',(20,220,30))]
            for page,fmt in [('jpeg','jpg'),('png','png'),('webp','webp')]:
                pg=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));mount(pg,root,page+'.html');pg.locator('#batch-image-input').set_input_files(files);pg.locator('#batch-image-width').fill('64');pg.locator('#batch-image-run').click();pg.locator('#batch-image-download').wait_for(state='visible',timeout=10000)
                with pg.expect_download() as dl:pg.locator('#batch-image-download').click()
                with zipfile.ZipFile(dl.value.path()) as z:
                    assert z.testzip() is None and z.namelist()==[f'1-Türkçe.{fmt}',f'2-other.{fmt}'];
                    for i,n in enumerate(z.namelist()):
                        with Image.open(io.BytesIO(z.read(n))) as im:assert im.size==(64,32) and im.format=={'jpg':'JPEG','png':'PNG','webp':'WEBP'}[fmt] and im.convert('RGB').getpixel((0,0))[i]>190
                assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth') and not errs,errs;pg.close();print('PASS batch',fmt,'two output files, pixels, order, UTF-8, ZIP CRC',flush=True)
            pg=b.new_page();mount(pg,root,'jpeg.html');pg.locator('#batch-image-input').set_input_files([files[0],{'name':'broken.png','mimeType':'image/png','buffer':b'bad'}]);pg.locator('#batch-image-run').click();pg.wait_for_function("document.querySelector('#batch-image-status').textContent.includes('Only JPG')");assert pg.locator('#batch-image-download').is_hidden();print('PASS invalid second image: no partial download',flush=True);pg.close();b.close()
if __name__=='__main__':main()
