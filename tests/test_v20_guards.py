import pathlib,tempfile,unittest,zipfile,subprocess
from media_engine import convert
from office_guard import validate
class Guards(unittest.TestCase):
 def test_duration_reject(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d); src=p/'long.wav';dst=p/'out.mp3'
   subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','anullsrc=r=8000:cl=mono','-t','121',str(src)],check=True)
   with self.assertRaises(ValueError):convert(src,dst)
   self.assertFalse(dst.exists())
 def test_fake_playlist(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);s=p/'fake.mp4';s.write_text('#EXTM3U\nfile:///etc/passwd\n')
   with self.assertRaises(Exception):convert(s,p/'out.mp3')
   self.assertFalse((p/'out.mp3').exists())
 def make_office(self,entries):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);p=pathlib.Path(temp.name)/'x.docx'
  with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
   for n,v in entries.items():z.writestr(n,v)
  return p
 def test_traversal(self):
  with self.assertRaises(ValueError):validate(self.make_office({'../x':'x'}))
 def test_macro(self):
  with self.assertRaises(ValueError):validate(self.make_office({'word/vbaProject.bin':'x'}))
 def test_external_relationship(self):
  with self.assertRaises(ValueError):validate(self.make_office({'word/_rels/document.xml.rels':'<Relationships><Relationship TargetMode="External" Target="https://example.org"/></Relationships>'}))
 def test_xml_entities(self):
  with self.assertRaises(ValueError):validate(self.make_office({'word/document.xml':'<!DOCTYPE x [<!ENTITY e "x">]><x>&e;</x>'}))
 def test_archive_expansion(self):
  with self.assertRaises(ValueError):validate(self.make_office({'word/large.bin':b'0'*2000000}))
 def test_wrong_format(self):
  with self.assertRaises(ValueError):validate(self.make_office({'content.xml':'<x/>'}))
