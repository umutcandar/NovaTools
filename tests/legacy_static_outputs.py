"""Output checks for 37 legacy static tool pages; secure-context SHA256 is tested in Node."""
import io,sys,tempfile,os,json,gzip,hashlib
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from release_check import mount,build

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'site';cards=build(root);legacy=[c for c in cards if c['section']==0];assert len(legacy)==37
  im=Image.new('RGB',(30,20),(22,77,125));buf=io.BytesIO();im.save(buf,format='PNG');raw=buf.getvalue();count=0;skipped=[]
  scalar={'wa':(['+905551234567','Merhaba'], 'https://wa.me/905551234567?text=Merhaba'),'watt':(['24','12'],'2 A (DC)'),'ppm':(['10','2'],'5 mg/L'),'dil':(['100','10','100'],'10 mL stock'),'mol':(['10','20','2'],'0.25 mol/L'),'percent':(['20','150'],'30'),'ohm':(['12','6'],'2 A'),'date':(['2026-01-01','2026-01-04'],'3 days'),'words':(['hello world'],'2 words'),'base64':(['abc'],'YWJj')}
  conversion={'csvjson':('name,value\nA,2','json'),'jsoncsv':('[{"name":"A","value":2}]','csv'),'jsonpretty':('{"x":1}','json'),'b64decode':('YWJj','abc'),'urlencode':('a b','a%20b'),'urldecode':('a%20b','a b'),'textupper':('abc','ABC'),'textlower':('ABC','abc'),'hexencode':('abc','616263'),'hexdecode':('616263','abc'),'jsonmin':('{"x": 1}','{"x":1}'),'sha256':('abc',hashlib.sha256(b'abc').hexdigest()),'gzip':('abc','gzip'),'htmltext':('<b>','&lt;b&gt;')}
  with sync_playwright() as p:
   browser=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}));
   for c in legacy:
    key=c['id'];pg=browser.new_page(accept_downloads=True,viewport={'width':390,'height':844});errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));mount(pg,root,key+'.html')
    if key=='sha256' and not pg.evaluate('!!crypto.subtle'):skipped.append(key);pg.close();continue
    if key in scalar:
     vals,expected=scalar[key]
     for field,val in zip('abc',vals):pg.locator('#'+field).fill(val)
     pg.locator('#run').click();assert expected in pg.locator('#result').inner_text(),(key,pg.locator('#result').inner_text())
    elif key=='resistor':
     pg.locator('#run').click();assert '10 Ω' in pg.locator('#result').inner_text()
    elif key in conversion:
     val,expected=conversion[key];pg.locator('#a').fill(val);pg.locator('#run').click();pg.locator('#download').wait_for(state='visible',timeout=4000)
     with pg.expect_download() as dl:pg.locator('#download').click()
     data=Path(dl.value.path()).read_bytes()
     if expected=='json':assert json.loads(data)==({'x':1} if key=='jsonpretty' else [{'name':'A','value':'2'}])
     elif expected=='csv':assert 'A' in data.decode() and 'value' in data.decode()
     elif expected=='gzip':assert gzip.decompress(data)==b'abc'
     else:assert data.decode()==expected,(key,data,expected)
    else:
     assert pg.locator('#file').count(),key
     data=raw;ext='png'
     if key=='jpg':b=io.BytesIO();im.save(b,format='WEBP');data=b.getvalue();ext='webp'
     pg.locator('#file').set_input_files({'name':'fixture.'+ext,'mimeType':'image/'+ext,'buffer':data})
     if key in ('resize','signature'):pg.locator('#a').fill('40');pg.locator('#b').fill('25')
     pg.locator('#run').click();pg.locator('#download').wait_for(state='visible',timeout=4000)
     with pg.expect_download() as dl:pg.locator('#download').click()
     with Image.open(dl.value.path()) as out:
      assert out.format==('BMP' if key=='bmp' else 'WEBP' if key in ('webp','anywebp') else 'PNG' if key in ('png','600','resize','signature') else 'JPEG'),(key,out.format)
      assert out.size==((600,600) if key=='600' else (40,25) if key in ('resize','signature') else (30,20)),(key,out.size)
     if key.endswith('kb'):assert Path(dl.value.path()).stat().st_size<=int(key[:-2])*1000
    assert not errs,errs;pg.close();count+=1;print('PASS',key,flush=True)
   browser.close()
  print(f'{count}/{len(legacy)} legacy browser output tests passed; skipped {skipped} (secure context required)',flush=True)
if __name__=='__main__':main()
