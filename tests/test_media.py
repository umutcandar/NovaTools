import pathlib,tempfile,subprocess,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from media_engine import convert
class Media(unittest.TestCase):
 def test_formats(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d); src=p/'sample.mp4'
   subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=160x120:r=10','-f','lavfi','-i','sine=frequency=440','-t','1','-c:v','libx264','-c:a','aac',str(src)],check=True)
   for ext in ['mp4','webm','mp3','wav','flac','ogg']:
    with self.subTest(ext=ext):
     out=p/('out.'+ext); convert(src,out); subprocess.run(['ffmpeg','-v','error','-i',str(out),'-f','null','-'],check=True)
if __name__=='__main__':unittest.main(verbosity=2)
