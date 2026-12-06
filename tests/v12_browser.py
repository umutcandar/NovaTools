"""Offline Chromium DOM and canvas tests; no HTTP navigation."""
import io,json,os,re
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
f=json.loads((ROOT/'tests/v12-fixtures.json').read_text())
def mount(page,name):
    src=(ROOT/(name+'.html')).read_text()
    scripts=re.findall(r'<script src="([^"]+)"(?: defer)?></script>',src)
    src=re.sub(r'<script src="[^"]+"(?: defer)?></script>','',src)
    src=re.sub(r'<link rel="stylesheet" href="style.css">','',src)
    page.set_content(src);page.add_style_tag(content=(ROOT/'style.css').read_text())
    for s in scripts:page.add_script_tag(content=(ROOT/s).read_text())
def main():
    count=0
    with sync_playwright() as p:
        b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
        for c in f['calculators']+f['texts']:
            page=b.new_page(viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));mount(page,c['id'])
            if isinstance(c['input'],list):
                for i,v in enumerate(c['input']):page.locator('#n'+str(i)).fill(str(v))
                page.locator('button[type=submit]').click();assert abs(float(page.locator('#calc-output').inner_text())-c['expected'])<1e-8
            else:
                if c['id']!='uuid-generator':page.locator('#text-input').fill(c['input'])
                page.locator('button[type=submit]').click();v=page.locator('#text-output').input_value()
                if c['expected'] is None:assert re.fullmatch(r'[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}',v),v
                else:assert v==c['expected'],(c['id'],v,c['expected'])
            assert not errors,errors;assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.close();count+=1;print('PASS',c['id'],flush=True)
        original=Image.new('RGBA',(4,2));original.putdata([(100,50,20,255),(255,0,0,255),(0,255,0,255),(0,0,255,255),(10,20,30,255),(40,50,60,255),(70,80,90,255),(100,110,120,255)])
        data=io.BytesIO();original.save(data,format='PNG')
        for id in f['images']:
            page=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));mount(page,id)
            page.locator('#image-input').set_input_files({'name':'test.png','mimeType':'image/png','buffer':data.getvalue()})
            if id in ('image-brightness','image-contrast'):page.locator('#amount').fill('50')
            page.locator('#image-run').click();page.wait_for_function("document.getElementById('status').textContent.includes('Ready')",timeout=8000)
            if id=='image-dimensions':assert '4 × 2 px' in page.locator('#image-info').inner_text()
            else:
                with page.expect_download() as dl:page.locator('#image-download').click()
                with Image.open(dl.value.path()) as im:
                    assert im.format=='PNG';out=im.convert('RGBA')
                    expect={'image-flip-h':original.transpose(Image.Transpose.FLIP_LEFT_RIGHT),'image-flip-v':original.transpose(Image.Transpose.FLIP_TOP_BOTTOM),'image-rotate-90':original.transpose(Image.Transpose.ROTATE_270),'image-rotate-180':original.transpose(Image.Transpose.ROTATE_180),'image-square-crop':original.crop((1,0,3,2)),'image-thumbnail':original}.get(id)
                    if expect is not None:assert out.size==expect.size and list(out.getdata())==list(expect.getdata()),id
                    else:
                        assert out.size==(4,2);p0=out.getpixel((0,0));target={'image-grayscale':(58,58,58,255),'image-invert':(155,205,235,255),'image-sepia':(82,73,57,255),'image-brightness':(50,25,10,255),'image-contrast':(114,89,74,255)}[id];assert all(abs(a-b)<=1 for a,b in zip(p0,target)),(id,p0,target)
            assert not errors,errors;assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.close();count+=1;print('PASS',id,flush=True)
        page=b.new_page(viewport={'width':390,'height':844});mount(page,'density');page.locator('#n0').fill('1');page.locator('#n1').fill('0');page.locator('button[type=submit]').click();assert 'Positive' in page.locator('#status').inner_text();page.locator('.theme-toggle').click();assert page.locator('html').get_attribute('data-theme')=='dark';page.close();print('PASS invalid denominator and theme toggle')
        b.close()
    print(f'{count}/38 new tool DOM/output tests passed; plus invalid-input and theme checks')
if __name__=='__main__':main()
