"""Local HTTP worker checks with synthetic documents."""
import base64,io,json,threading,unittest,urllib.request,urllib.error,zipfile
from http.server import HTTPServer
from server import Handler
import fitz
from PIL import Image
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

def sample():
    with fitz.open() as d:
        p=d.new_page(width=400,height=500);p.insert_text((40,40),'NovaTools title',fontsize=18,fontname='hebo')
        for x in (40,180,320):p.draw_line((x,80),(x,160))
        for y in (80,120,160):p.draw_line((40,y),(320,y))
        for x,y,text in [(50,105,'Item'),(190,105,'Value'),(50,145,'Alpha'),(190,145,'=1+2')]:p.insert_text((x,y),text)
        b=io.BytesIO();Image.new('RGB',(100,80),(20,90,190)).save(b,format='PNG');p.insert_image(fitz.Rect(50,200,150,280),stream=b.getvalue())
        d.new_page(width=300,height=400).insert_text((30,50),'Second page');return d.tobytes()
class ProTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=HTTPServer(('127.0.0.1',0),Handler);cls.thread=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.thread.start();cls.url=f'http://127.0.0.1:{cls.s.server_port}/document-studio/';cls.pdf=sample()
    @classmethod
    def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.thread.join()
    def post(self,k,opts=None,data=None):
        req=urllib.request.Request(self.url+k,data=self.pdf if data is None else data,headers={'X-Nova-Options':base64.b64encode(json.dumps(opts or {}).encode()).decode()})
        with urllib.request.urlopen(req,timeout=125) as r:return r.read()
    def reject(self,k,opts=None,data=None):
        with self.assertRaises(urllib.error.HTTPError) as e:self.post(k,opts,data)
        self.assertEqual(e.exception.code,422)
    def test_word(self):
        d=Document(io.BytesIO(self.post('word-layout')));self.assertIn('NovaTools title',[p.text for p in d.paragraphs]);self.assertEqual(d.tables[0].cell(1,0).text,'Alpha');self.assertEqual(d.tables[0].cell(1,1).text,'=1+2');self.assertEqual(len(d.inline_shapes),1);self.assertIn('Second page',[p.text for p in d.paragraphs]);self.assertTrue(any(r.bold for p in d.paragraphs if p.text=='NovaTools title' for r in p.runs))
    def test_word_image_followed_by_text(self):
        with fitz.open() as d:
            p=d.new_page(width=600,height=700);buf=io.BytesIO();Image.new('RGB',(500,500),'blue').save(buf,format='PNG');p.insert_image(fitz.Rect(40,40,440,440),stream=buf.getvalue());p.insert_text((40,500),'Caption below image');raw=d.tobytes()
        out=Document(io.BytesIO(self.post('word-layout',{},raw)));self.assertEqual(len(out.inline_shapes),1);self.assertIn('Caption below image',[p.text for p in out.paragraphs])
    def test_excel(self):
        w=load_workbook(io.BytesIO(self.post('excel-tables')));s=w.active;self.assertEqual(s['A2'].value,'Alpha');self.assertEqual(s['B2'].value,'=1+2');self.assertEqual(s['B2'].data_type,'s');self.assertEqual(s.freeze_panes,'A2')
    def test_borderless(self):
        with fitz.open() as d:
            p=d.new_page()
            for i,row in enumerate([['Item','Amount'],['Alpha','100'],['Beta','200'],['Gamma','300']]):
                for x,t in zip((50,250),row):p.insert_text((x,50+i*25),t)
            raw=d.tobytes()
        w=load_workbook(io.BytesIO(self.post('excel-tables',{'strategy':'text'},raw)));vals=[x.value for row in w.active for x in row];self.assertIn('Gamma',vals);self.assertIn('300',vals)
    def test_powerpoint(self):
        s=Presentation(io.BytesIO(self.post('powerpoint',{'pages':'2,1','dpi':144})));self.assertEqual(len(s.slides),2)
        for slide,wh in zip(s.slides,[(600,800),(800,1000)]):
            sh=slide.shapes[0];im=Image.open(io.BytesIO(sh.image.blob));self.assertEqual(im.size,wh);self.assertGreaterEqual(sh.left,0);self.assertLessEqual(sh.left+sh.width,s.slide_width)
    def test_stamp_text(self):
        raw=self.post('annotate',{'pages':'2','text':'Türkçe açıklama','x':10,'y':25,'width':80,'height':20,'size':14})
        with fitz.open(stream=raw,filetype='pdf') as d:self.assertIn('Türkçe açıklama',d[1].get_text());self.assertNotIn('açıklama',d[0].get_text())
    def test_note_and_highlight(self):
        for kind in ('note','highlight'):
            raw=self.post('annotate',{'pages':'1','kind':kind,'text':'Review note'})
            with fitz.open(stream=raw,filetype='pdf') as d:
                p=d[0];self.assertEqual(next(p.annots()).info['content'],'Review note')
    def test_stamp_image(self):
        b=io.BytesIO();Image.new('RGB',(50,40),'red').save(b,format='PNG');raw=self.post('stamp-image',{'pages':'2','pdf_bytes':len(self.pdf)},self.pdf+b.getvalue())
        with fitz.open(stream=raw,filetype='pdf') as d:self.assertEqual(len(d[1].get_images()),1);self.assertEqual(len(d[0].get_images()),1)
    def test_thumbnails(self):
        a=json.loads(self.post('thumbnails'));self.assertEqual([x['page'] for x in a],[1,2])
        for x in a:
            im=Image.open(io.BytesIO(base64.b64decode(x['jpeg'])));self.assertLessEqual(im.width,180);self.assertLessEqual(im.height,240)
    def test_image_optimize(self):
        import random
        im=Image.frombytes('RGB',(1200,1000),random.Random(33).randbytes(3600000));b=io.BytesIO();im.save(b,format='PNG')
        with fitz.open() as d:
            p=d.new_page(width=300,height=400);p.insert_image(fitz.Rect(0,0,300,300),stream=b.getvalue());p.insert_text((20,350),'Keep selectable text');raw=d.tobytes()
        result=self.post('image-optimize',{'preset':'small'},raw);self.assertLess(len(result),len(raw)*.75)
        with fitz.open(stream=result,filetype='pdf') as d:self.assertIn('Keep selectable text',d[0].get_text());self.assertEqual(len(d),1)
    def test_office_batch(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            for i in range(2):
                d=Document();d.add_paragraph(f'Office batch {i}');x=io.BytesIO();d.save(x);z.writestr(f'input{i}.docx',x.getvalue())
        with zipfile.ZipFile(io.BytesIO(self.post('office-batch',{'target':'.pdf'},b.getvalue()))) as z:
            self.assertEqual(len(z.namelist()),2)
            for i,n in enumerate(z.namelist()):
                with fitz.open(stream=z.read(n),filetype='pdf') as d:self.assertIn(f'Office batch {i}',d[0].get_text())
    def test_invalid(self):
        self.reject('annotate',{'text':'x','x':95,'width':50});self.reject('annotate',{'text':'x','size':999});self.reject('excel-tables',{'strategy':'invalid'});self.reject('powerpoint',{'dpi':300});self.reject('stamp-image',{'pdf_bytes':len(self.pdf)},self.pdf+b'fake')
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('../x.docx',b'bad')
        self.reject('office-batch',{},b.getvalue())
