import io, sys, tempfile, unittest, zipfile, threading, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler, HTTPServer
from extra_engine import convert
from docx import Document
from reportlab.pdfgen import canvas
from PIL import Image,ImageDraw,ImageFont

class Integration(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.http=HTTPServer(('127.0.0.1',0),Handler); cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True); cls.thread.start(); cls.url='http://127.0.0.1:'+str(cls.http.server_port)
 @classmethod
 def tearDownClass(cls):
  cls.http.shutdown(); cls.http.server_close(); cls.thread.join()
 def post(self,query,data):
  with urllib.request.urlopen(urllib.request.Request(self.url+'/convert?'+query,data=data),timeout=60) as r: return r.read(),r.headers
 def test_pdf_word(self):
  b=io.BytesIO(); c=canvas.Canvas(b); c.drawString(72,700,'NovaTools test page one'); c.showPage(); c.drawString(72,700,'Second page'); c.save()
  data,_=self.post('src=.pdf&dst=.docx',b.getvalue()); doc=Document(io.BytesIO(data)); text='\n'.join(p.text for p in doc.paragraphs); self.assertIn('NovaTools test page one',text); self.assertIn('Second page',text)
 def test_pdf_text(self):
  b=io.BytesIO(); c=canvas.Canvas(b); c.drawString(72,700,'Text 123'); c.save(); data,_=self.post('src=.pdf&dst=.txt',b.getvalue()); self.assertIn(b'Text 123',data)
 def test_zip_roundtrip(self):
  original='Türkçe veri 123'.encode(); z,_=self.post('src=.bin&dst=.zip&name=%C3%BC.txt',original)
  with zipfile.ZipFile(io.BytesIO(z)) as archive: self.assertEqual(archive.read('ü.txt'),original)
  actual,headers=self.post('src=.zip&dst=.bin',z); self.assertEqual(actual,original); self.assertIn('%C3%BC.txt',headers['Content-Disposition'])
 def test_unsafe_zip(self):
  for name in ['../escape.txt','folder/file.txt','/abs.txt','a\\b.txt']:
   with self.subTest(name=name):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr(name,'bad')
    with self.assertRaises(urllib.error.HTTPError) as e:self.post('src=.zip&dst=.bin',b.getvalue())
    self.assertEqual(e.exception.code,422)
 def test_multifile_zip_rejected(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:z.writestr('a','1');z.writestr('b','2')
  with self.assertRaises(urllib.error.HTTPError) as e:self.post('src=.zip&dst=.bin',b.getvalue())
  self.assertEqual(e.exception.code,422)
 def test_invalid_pdf(self):
  with self.assertRaises(urllib.error.HTTPError) as e:self.post('src=.pdf&dst=.docx',b'not a pdf')
  self.assertEqual(e.exception.code,422)
 def test_pages(self):
  for p in ('pdf-word.html','zip-create.html','zip-extract.html'):
   with urllib.request.urlopen(self.url+'/'+p) as r:self.assertEqual(r.status,200)
 def test_turkish_ocr(self):
  im=Image.new('RGB',(1400,220),'white'); ImageDraw.Draw(im).text((30,40),'Türkçe ölçüm 123',font=ImageFont.truetype('DejaVuSans.ttf',64),fill='black'); b=io.BytesIO(); im.save(b,format='PNG'); data,_=self.post('src=.png&dst=.txt',b.getvalue()); self.assertIn('Türkçe ölçüm 123',data.decode())
if __name__=='__main__':unittest.main()
