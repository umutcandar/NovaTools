import base64,io,json,threading,unittest,urllib.request,urllib.error
from http.server import HTTPServer
from server import Handler
from pypdf import PdfReader,PdfWriter
from PIL import Image
import fitz

def fixture():
    with fitz.open() as d:
        for i in range(1,4):d.new_page(width=200,height=300).insert_text((20,40),f'Page {i}')
        return d.tobytes()
class PDFLocalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=HTTPServer(('127.0.0.1',0),Handler);cls.thread=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.thread.start();cls.url=f'http://127.0.0.1:{cls.s.server_port}/pdf-local/';cls.raw=fixture()
    @classmethod
    def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.thread.join()
    def post(self,k,opts=None,data=None,headers=None):
        with urllib.request.urlopen(urllib.request.Request(self.url+k,data=self.raw if data is None else data,headers={'X-Nova-Options':base64.b64encode(json.dumps(opts or {}).encode()).decode(),**(headers or {})}),timeout=20) as r:return r.read()
    def texts(self,data):return [p.extract_text().strip() for p in PdfReader(io.BytesIO(data)).pages]
    def reject(self,k,opts=None,data=None,headers=None,code=422):
        with self.assertRaises(urllib.error.HTTPError) as e:self.post(k,opts,data,headers)
        self.assertEqual(e.exception.code,code)
    def test_merge(self):
        b=base64.b64encode(self.raw).decode();self.assertEqual(self.texts(self.post('merge',data=json.dumps([b,b]).encode())),['Page 1','Page 2','Page 3']*2)
    def test_split(self):self.assertEqual(self.texts(self.post('split',{'page':2})),['Page 2'])
    def test_reverse(self):self.assertEqual(self.texts(self.post('reverse')),['Page 3','Page 2','Page 1'])
    def test_delete(self):self.assertEqual(self.texts(self.post('delete',{'pages':'1,3'})),['Page 2'])
    def test_rotate(self):
        p=PdfReader(io.BytesIO(self.post('rotate',{'angle':90}))).pages;self.assertEqual([x.rotation for x in p],[90]*3);self.assertEqual(p[1].extract_text().strip(),'Page 2')
    def test_text(self):self.assertIn(b'Page 3',self.post('pdftext'))
    def test_jpeg(self):
        im=Image.open(io.BytesIO(self.post('pdfjpg',{'page':1})));self.assertEqual((im.format,im.size),('JPEG',(300,450)));self.assertLess(min(im.convert('L').getdata()),100)
    def test_png(self):
        im=Image.open(io.BytesIO(self.post('pdfpng',{'page':2})));self.assertEqual((im.format,im.size),('PNG',(300,450)))
    def test_compress_raster(self):
        p=PdfReader(io.BytesIO(self.post('pdfcompress',{'quality':.5}))).pages;self.assertEqual(len(p),3);self.assertTrue(all(len(x.images)==1 and not x.extract_text().strip() for x in p))
    def test_bad_inputs(self):
        for k,o in [('split',{'page':0}),('split',{'page':1.5}),('delete',{'pages':'1-3'}),('delete',{'pages':'3-1'}),('rotate',{'angle':45}),('pdfcompress',{'quality':1})]:self.reject(k,o)
        self.reject('reverse',data=b'not PDF')
    def test_encrypted(self):
        w=PdfWriter();w.append(PdfReader(io.BytesIO(self.raw)));w.encrypt('secret');b=io.BytesIO();w.write(b);self.reject('reverse',data=b.getvalue())
    def test_cross_origin(self):self.reject('reverse',headers={'Origin':'https://evil.example'},code=403)
if __name__=='__main__':unittest.main()
