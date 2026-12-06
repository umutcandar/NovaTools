import sys, tempfile, zipfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from extra_engine import convert
from PIL import Image, ImageDraw, ImageFont
class Tests(unittest.TestCase):
 def test_ocr(self):
  with tempfile.TemporaryDirectory() as d:
   a=Path(d)/'a.png'; b=Path(d)/'b.txt'; im=Image.new('RGB',(1000,180),'white'); ImageDraw.Draw(im).text((30,30),'NovaTools 123',font=ImageFont.truetype('DejaVuSans.ttf',60),fill='black'); im.save(a); convert(a,b); self.assertIn('NovaTools 123',b.read_text())
 def test_zip(self):
  with tempfile.TemporaryDirectory() as d:
   a=Path(d)/'a.zip'; b=Path(d)/'b.txt'
   with zipfile.ZipFile(a,'w') as z: z.writestr('../unsafe.txt','test')
   convert(a,b); self.assertIn('../unsafe.txt',b.read_text()); self.assertFalse((Path(d).parent/'unsafe.txt').exists())
if __name__=='__main__': unittest.main()
