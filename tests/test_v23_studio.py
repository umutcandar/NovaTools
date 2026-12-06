import base64,io,json,threading,unittest,urllib.request,urllib.error,zipfile
from http.server import HTTPServer
from server import Handler
from document_studio import order_spec
from PIL import Image
import fitz
from docx import Document
from openpyxl import Workbook,load_workbook
from pptx import Presentation

def fixture():
    with fitz.open() as d:
        for i in range(1,4):d.new_page(width=300,height=400).insert_text((25,65),f'NovaTools Page {i}',fontsize=24)
        return d.tobytes()
def texts(raw):
    with fitz.open(stream=raw,filetype='pdf') as d:return [p.get_text().strip() for p in d]
class DocumentStudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=HTTPServer(('127.0.0.1',0),Handler);cls.th=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.th.start();cls.url=f'http://127.0.0.1:{cls.s.server_port}/document-studio/';cls.raw=fixture()
    @classmethod
    def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.th.join()
    def post(self,k,opts=None,data=None,headers=None):
        req=urllib.request.Request(self.url+k,data=self.raw if data is None else data,headers={'X-Nova-Options':base64.b64encode(json.dumps(opts or {}).encode()).decode(),**(headers or {})})
        with urllib.request.urlopen(req,timeout=125) as r:return r.read()
    def reject(self,k,opts=None,data=None,headers=None,code=422):
        with self.assertRaises(urllib.error.HTTPError) as e:self.post(k,opts,data,headers)
        self.assertEqual(e.exception.code,code)
    def test_order(self):self.assertEqual(texts(self.post('order',{'pages':'3,1-2,3'})),['NovaTools Page 3','NovaTools Page 1','NovaTools Page 2','NovaTools Page 3'])
    def test_descending(self):self.assertEqual(order_spec('3-1',3),[2,1,0])
    def test_rotate(self):
        with fitz.open(stream=self.post('rotate-pages',{'pages':'2','angle':90}),filetype='pdf') as d:self.assertEqual([p.rotation for p in d],[0,90,0])
    def test_lossless(self):
        raw=self.post('lossless');self.assertLessEqual(len(raw),len(self.raw));self.assertEqual(texts(raw),texts(self.raw))
        with fitz.open(stream=self.raw,filetype='pdf') as a,fitz.open(stream=raw,filetype='pdf') as b:
            for p,q in zip(a,b):self.assertEqual(p.get_pixmap().samples,q.get_pixmap().samples)
    def test_render(self):
        for fmt in ('jpg','png'):
            with zipfile.ZipFile(io.BytesIO(self.post('render-pages',{'pages':'3,1','dpi':144,'format':fmt}))) as z:
                self.assertEqual(z.namelist(),[f'page-003.{fmt}',f'page-001.{fmt}']);self.assertIsNone(z.testzip());im=Image.open(io.BytesIO(z.read(z.namelist()[0])));self.assertEqual(im.size,(600,800));self.assertEqual(im.format,'JPEG' if fmt=='jpg' else 'PNG')
    def test_inspect(self):self.assertEqual(json.loads(self.post('inspect'))['pages'],3)
    def test_ocr(self):
        with fitz.open(stream=self.raw,filetype='pdf') as a,fitz.open() as b:
            p=b.new_page(width=300,height=400);p.insert_image(p.rect,stream=a[0].get_pixmap(dpi=200).tobytes('png'));raw=b.tobytes();self.assertFalse(p.get_text().strip())
        self.assertIn('NovaTools Page 1',texts(self.post('ocr-pdf',{'lang':'eng'},raw))[0]);doc=Document(io.BytesIO(self.post('ocr-word',{'lang':'eng'},raw)));self.assertIn('NovaTools Page 1',' '.join(p.text for p in doc.paragraphs))
    def test_reject(self):
        for k,o in [('order',{'pages':'4'}),('rotate-pages',{'pages':'1,1','angle':90}),('render-pages',{'dpi':1000}),('ocr-pdf',{'lang':'unknown'})]:self.reject(k,o)
        self.reject('inspect',data=b'not pdf');self.reject('inspect',headers={'Origin':'https://invalid.example'},code=403)
    def test_office_export(self):
        d=Document();d.add_paragraph('FIRST NovaTools');d.add_page_break();d.add_paragraph('SECOND NovaTools');b=io.BytesIO();d.save(b)
        for preset in ('balanced','print','small'):
            t=texts(self.post('office-export',{'source':'.docx','pages':'2','preset':preset},b.getvalue()));self.assertEqual(len(t),1);self.assertIn('SECOND NovaTools',t[0]);self.assertNotIn('FIRST',t[0])
        self.reject('office-export',{'source':'.docx','pages':'3'},b.getvalue())
    def test_office_pairs(self):
        d=Document();d.add_paragraph('NovaTools Türkçe');d.add_table(rows=1,cols=2).cell(0,0).text='Table text';b=io.BytesIO();d.save(b)
        w=Workbook();w.active['A1']='NovaTools';w.active['A2']=42;w.active['A3']='=A2*2';c=io.BytesIO();w.save(c)
        s=Presentation();slide=s.slides.add_slide(s.slide_layouts[0]);slide.shapes.title.text='NovaTools slide';e=io.BytesIO();s.save(e)
        for src,mid,raw in [('.docx','.odt',b.getvalue()),('.xlsx','.ods',c.getvalue()),('.pptx','.odp',e.getvalue())]:
            with self.subTest(src=src):
                first=self.post('office-format',{'source':src,'target':mid},raw);second=self.post('office-format',{'source':mid,'target':src},first)
                if src=='.docx':
                    doc=Document(io.BytesIO(second));self.assertIn('NovaTools Türkçe',' '.join(p.text for p in doc.paragraphs));self.assertEqual(doc.tables[0].cell(0,0).text,'Table text')
                elif src=='.xlsx':
                    ws=load_workbook(io.BytesIO(second)).active;self.assertEqual(ws['A1'].value,'NovaTools');self.assertEqual(ws['A2'].value,42);self.assertEqual(ws['A3'].value,'=A2*2')
                else:self.assertEqual(Presentation(io.BytesIO(second)).slides[0].shapes.title.text,'NovaTools slide')
        self.reject('office-format',{'source':'.docx','target':'.xlsx'},b.getvalue())
if __name__=='__main__':unittest.main(verbosity=2)
