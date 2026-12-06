"""Real Chromium WAV, MP3 and FLAC decode/download, isolated HTML (not HTTPS)."""
import os,io,tempfile,subprocess,wave,math,struct
from pathlib import Path
from playwright.sync_api import sync_playwright
from release_check import mount,build

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'site';build(root);src=Path(d)/'tone.wav'
  with wave.open(str(src),'wb') as w:
   w.setparams((2,2,22050,0,'NONE','not compressed'));w.writeframes(b''.join(struct.pack('<hh',int(16000*math.sin(2*math.pi*440*i/22050)),int(8000*math.sin(2*math.pi*660*i/22050))) for i in range(11025)))
  mp3=src.with_suffix('.mp3');flac=src.with_suffix('.flac')
  for f in (mp3,flac):subprocess.run(['ffmpeg','-v','error','-i',str(src),'-y',str(f)],check=True,timeout=20)
  with sync_playwright() as p:
   b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   for file,lang in [(src,'tr'),(mp3,'de'),(flac,'ar')]:
    page=b.new_page(accept_downloads=True,viewport={'width':390,'height':844});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));mount(page,root,f'convert-wav.{lang}.html');page.locator('#wav-file').set_input_files(str(file));page.locator('#wav-run').click();page.locator('#wav-download').wait_for(state='visible',timeout=12000)
    with page.expect_download() as dl:page.locator('#wav-download').click()
    with wave.open(str(dl.value.path()),'rb') as w:
     assert w.getnchannels()==2 and w.getsampwidth()==2 and w.getframerate()==44100;assert abs(w.getnframes()/44100-.5)<.1
     vals=struct.unpack('<'+'h'*(w.getnframes()*2),w.readframes(w.getnframes()));assert max(abs(x) for x in vals[::2])>10000 and max(abs(x) for x in vals[1::2])>4000
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errors,errors;page.close();print('PASS',file.suffix,lang,'44.1kHz stereo PCM WAV',flush=True)
   page=b.new_page();mount(page,root,'convert-wav.tr.html');page.locator('#wav-file').set_input_files({'name':'broken.mp3','mimeType':'audio/mpeg','buffer':b'not audio'});page.locator('#wav-run').click();page.wait_for_function("document.querySelector('#wav-status').textContent.includes('bozuk')");assert page.locator('#wav-download').is_hidden();page.close();b.close();print('PASS corrupt audio rejected',flush=True)
if __name__=='__main__':main()
