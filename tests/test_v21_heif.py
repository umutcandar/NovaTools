import io,struct,subprocess,tempfile,threading,unittest,urllib.request,urllib.error,shutil
from pathlib import Path
from http.server import HTTPServer
from PIL import Image
from server import Handler
from heif_engine import convert

# Construct a standards-shaped single-image HEIC test fixture using an original
# synthetic image and ffmpeg's HEVC sample/configuration. No third-party assets.
def make_heic(png,out):
 mp4=out.with_suffix('.mp4')
 subprocess.run(['ffmpeg','-v','error','-i',str(png),'-frames:v','1','-c:v','libx265','-x265-params','pools=1:frame-threads=1:log-level=error:keyint=1','-pix_fmt','yuv420p','-tag:v','hvc1','-y',str(mp4)],check=True,capture_output=True,timeout=30)
 b=mp4.read_bytes();u16=lambda n:struct.pack('>H',n);u32=lambda n:struct.pack('>I',n)
 def get(t):
  i=b.index(t);return b[i+4:i-4+int.from_bytes(b[i-4:i],'big')]
 box=lambda t,d:u32(len(d)+8)+t+d
 full=lambda t,v,f,d:box(t,bytes([v])+f.to_bytes(3,'big')+d)
 cfg,sample=get(b'hvcC'),get(b'mdat')
 ftyp=box(b'ftyp',b'heic'+u32(0)+b'mif1heic')
 hdlr=full(b'hdlr',0,0,u32(0)+b'pict'+bytes(12)+b'PictureHandler\0')
 pitm=full(b'pitm',0,0,u16(1));iinf=full(b'iinf',0,0,u16(1)+full(b'infe',2,0,u16(1)+u16(0)+b'hvc1Image\0'))
 ipco=box(b'ipco',box(b'hvcC',cfg)+full(b'ispe',0,0,u32(64)+u32(48))+full(b'pixi',0,0,b'\x03\x08\x08\x08'))
 iprp=box(b'iprp',ipco+full(b'ipma',0,0,u32(1)+u16(1)+b'\x03\x81\x82\x03'))
 def meta(offset):return full(b'meta',0,0,hdlr+pitm+full(b'iloc',0,0,b'\x44\x00'+u16(1)+u16(1)+u16(0)+u16(1)+u32(offset)+u32(len(sample)))+iinf+iprp)
 out.write_bytes(ftyp+meta(len(ftyp)+len(meta(0))+8)+box(b'mdat',sample))

class HeifTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.p=Path(cls.tmp.name);png=cls.p/'image.png';Image.new('RGB',(64,48),(200,80,30)).save(png)
  cls.heic=cls.p/'image.heic';make_heic(png,cls.heic)
  cls.avif=cls.p/'image.avif';subprocess.run(['ffmpeg','-v','error','-i',str(png),'-vf','scale=out_color_matrix=bt709:out_range=full','-pix_fmt','yuv444p','-colorspace','bt709','-color_range','pc','-color_primaries','bt709','-color_trc','iec61966-2-1','-c:v','libaom-av1','-still-picture','1','-crf','10','-y',str(cls.avif)],check=True,capture_output=True,timeout=30)
  cls.server=HTTPServer(('127.0.0.1',0),Handler);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.url=f'http://127.0.0.1:{cls.server.server_port}/convert'
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.tmp.cleanup()
 def verify(self,data):
  with Image.open(io.BytesIO(data)) as im:
   self.assertEqual(im.format,'JPEG');self.assertEqual(im.size,(64,48));self.assertLess(max(abs(a-b) for a,b in zip(im.getpixel((32,24)),(200,80,30))),25);self.assertFalse(im.getexif())
 def test_heic(self):
  out=self.p/'heic.jpg';convert(self.heic,out);self.verify(out.read_bytes())
 def test_avif(self):
  out=self.p/'avif.jpg';convert(self.avif,out);self.verify(out.read_bytes())
 def test_http_heic(self):
  req=urllib.request.Request(self.url+'?src=.heic&dst=.jpg',data=self.heic.read_bytes());
  with urllib.request.urlopen(req) as r:self.assertEqual(r.status,200);self.verify(r.read())
 def test_invalid(self):
  bad=self.p/'bad.heic';bad.write_bytes(b'fake'*40);out=self.p/'bad.jpg'
  with self.assertRaises(ValueError):convert(bad,out)
  self.assertFalse(out.exists())
  with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(urllib.request.Request(self.url+'?src=.heic&dst=.jpg',data=bad.read_bytes()))
  self.assertEqual(e.exception.code,422)
 def test_existing_output(self):
  out=self.p/'existing.jpg';out.write_bytes(b'keep')
  with self.assertRaises(ValueError):convert(self.heic,out)
  self.assertEqual(out.read_bytes(),b'keep')
