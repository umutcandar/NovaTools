import base64, io, json, unittest, zipfile, sys, threading, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fitz
from PIL import Image
from openpyxl import load_workbook
from docx import Document
from server import Handler, HTTPServer
from advanced_engine import pdf_op, extract_many

def pdf_fixture():
    d=fitz.open(); p=d.new_page(width=400,height=500)
    for x in (30,150,270): p.draw_line((x,50),(x,140))
    for y in (50,80,110,140): p.draw_line((30,y),(270,y))
    for y,a,b in ((70,'Item','Value'),(100,'Copper','12'),(130,'=2+2','34')):
        p.insert_text((40,y),a); p.insert_text((160,y),b)
    pic=io.BytesIO(); Image.new('RGB',(30,30),'blue').save(pic,'PNG');p.insert_image(fitz.Rect(30,200,90,260),stream=pic.getvalue())
    d.new_page().insert_text((40,70),'Second page')
    d.set_metadata({'title':'Sensitive title','author':'Private author'}); data=d.tobytes();d.close();return data

def uploads(items):return json.dumps([{'name':n,'data':base64.b64encode(d).decode()} for n,d in items]).encode()
class V11(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.http=HTTPServer(('127.0.0.1',0),Handler); cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start();cls.url=f'http://127.0.0.1:{cls.http.server_port}'; cls.pdf=pdf_fixture()
 @classmethod
 def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join()
 def post(self,a,d,opts=None,headers=None):
  h={'X-Nova-Options':base64.b64encode(json.dumps(opts or {}).encode()).decode(),**(headers or {})}
  with urllib.request.urlopen(urllib.request.Request(self.url+'/v11/'+a,data=d,headers=h),timeout=150) as r:return r.read(),r.headers
 def reject(self,a,d,opts=None,code=422,headers=None):
  with self.assertRaises(urllib.error.HTTPError) as e:self.post(a,d,opts,headers)
  self.assertEqual(e.exception.code,code)
 def test_excel_real_table(self):
  data,_=self.post('pdf-excel',self.pdf); w=load_workbook(io.BytesIO(data));s=w.active
  self.assertEqual(s['A2'].value,'Copper');self.assertEqual(s['B2'].value,'12');self.assertEqual(s['A3'].value,'=2+2');self.assertEqual(s['A3'].data_type,'s')
 def test_encrypt_unlock(self):
  password='Strong-1234'; data,_=self.post('pdf-encrypt',self.pdf,{'password':password})
  with fitz.open(stream=data,filetype='pdf') as d:self.assertTrue(d.needs_pass);self.assertTrue(d.authenticate(password));self.assertEqual(len(d),2);self.assertIn('AES',d.metadata['encryption'])
  self.reject('pdf-unlock',data,{'password':'incorrect'})
  plain,_=self.post('pdf-unlock',data,{'password':password})
  with fitz.open(stream=plain,filetype='pdf') as d:self.assertFalse(d.needs_pass);self.assertIn('Copper',d[0].get_text())
 def test_short_password(self):self.reject('pdf-encrypt',self.pdf,{'password':'123'})
 def test_watermark(self):
  data,_=self.post('pdf-watermark',self.pdf,{'text':'Türkçe ölçüm'})
  with fitz.open(stream=data,filetype='pdf') as d:
   for p in d:self.assertIn('Türkçe ölçüm',p.get_text());self.assertGreater(len(p.get_pixmap().samples),0)
 def test_number(self):
  data,_=self.post('pdf-number',self.pdf)
  with fitz.open(stream=data,filetype='pdf') as d:
   for i,p in enumerate(d,1):self.assertIn(str(i),p.get_text().splitlines())
 def test_metadata(self):
  data,_=self.post('pdf-metadata',self.pdf)
  with fitz.open(stream=data,filetype='pdf') as d:self.assertFalse(d.metadata['title']);self.assertFalse(d.metadata['author']);self.assertIn('Copper',d[0].get_text())
 def test_images(self):
  data,_=self.post('pdf-images',self.pdf)
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   self.assertEqual(len(z.namelist()),1)
   with Image.open(io.BytesIO(z.read(z.namelist()[0]))) as im:self.assertEqual(im.size,(30,30));self.assertEqual(im.convert('RGB').getpixel((0,0)),(0,0,255))
 def test_zip_multiple(self):
  items=[('Türkçe.txt','ölçüm'.encode()),('data.bin',b'\x00\xff')]; data,_=self.post('zip-many',uploads(items))
  with zipfile.ZipFile(io.BytesIO(data)) as z:self.assertEqual({n:z.read(n) for n in z.namelist()},dict(items))
  extracted,_=self.post('unzip-many',data);self.assertEqual({x['name']:base64.b64decode(x['data']) for x in json.loads(extracted)},dict(items))
 def test_zip_reject(self):
  for name in ('../escape','/absolute','sub/file','a\\b','CON.txt','trailing.','..'):
   with self.subTest(name=name):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr(name,'bad')
    self.reject('unzip-many',b.getvalue())
  self.reject('zip-many',uploads([('a.txt',b'a'),('A.TXT',b'b')]))
 def test_zip_symlink(self):
  b=io.BytesIO(); i=zipfile.ZipInfo('link');i.create_system=3;i.external_attr=0o120777<<16
  with zipfile.ZipFile(b,'w') as z:z.writestr(i,'/etc/passwd')
  self.reject('unzip-many',b.getvalue())
 def test_zip_expansion_limit(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('big.txt',b'x'*(25*1024*1024+1))
  self.reject('unzip-many',b.getvalue())
 def test_batch_real_docs(self):
  items=[]
  for i in (1,2):
   b=io.BytesIO();d=Document();d.add_paragraph(f'Batch document {i}');d.save(b);items.append((f'file{i}.docx',b.getvalue()))
  data,_=self.post('batch-convert',uploads(items),{'target':'.pdf'})
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   self.assertEqual(set(z.namelist()),{'file1.pdf','file2.pdf'})
   for i in (1,2):
    with fitz.open(stream=z.read(f'file{i}.pdf'),filetype='pdf') as d:self.assertIn(f'Batch document {i}',d[0].get_text())
 def test_batch_wrong_type(self):self.reject('batch-convert',uploads([('file.txt',b'text')]),{'target':'.pdf'})
 def test_invalid_pdf(self):self.reject('pdf-excel',b'not PDF')
 def test_cross_origin(self):self.reject('pdf-number',self.pdf,code=403,headers={'Origin':'https://evil.example'})
 def test_foreign_host(self):self.reject('pdf-number',self.pdf,code=403,headers={'Host':'evil.example'})
 def test_all_pages_and_assets(self):
  from html.parser import HTMLParser
  class Links(HTMLParser):
   def __init__(self):super().__init__();self.links=[]
   def handle_starttag(self,tag,attrs):
    for k,v in attrs:
     if k in ('href','src') and v and not v.startswith(('https:','http:','#','data:','mailto:')):self.links.append(v.split('?')[0])
  root=Path(__file__).resolve().parents[1]; pages=list(root.glob('*.html'));self.assertEqual(len(pages),128)
  for path in pages:
   with self.subTest(page=path.name):
    parser=Links();parser.feed(path.read_text());
    for link in parser.links:self.assertTrue((root/link).is_file(),f'{path.name}: {link}')
    with urllib.request.urlopen(self.url+'/'+path.name) as r:self.assertEqual(r.status,200);self.assertEqual(r.headers['X-Content-Type-Options'],'nosniff')
 def test_root_local_files_copy(self):
  root=Path(__file__).resolve().parents[1]
  self.assertEqual((root/'local-files.js').read_bytes(),(root/'release'/'local-files.js').read_bytes())
 def test_output_no_cache(self):
  _,h=self.post('pdf-number',self.pdf);self.assertEqual(h['Cache-Control'],'no-store')
 def test_rotated_pdf(self):
  with fitz.open(stream=self.pdf,filetype='pdf') as d:d[0].set_rotation(90);raw=d.tobytes()
  data,_=self.post('pdf-watermark',raw,{'text':'Test'})
  with fitz.open(stream=data,filetype='pdf') as d:self.assertIn('Test',d[0].get_text());self.assertEqual((d[0].rect.width,d[0].rect.height),(500,400))
if __name__=='__main__':unittest.main()
