import io,json,zipfile,unittest
import fitz
from PIL import Image
from document_studio import convert
from docx import Document

class EditTests(unittest.TestCase):
 def setUp(self):
  with fitz.open() as d:
   p=d.new_page(width=300,height=400);p.insert_text((25,50),'PRIVATE123',fontsize=16);p.insert_text((25,100),'Public line');d.set_metadata({'title':'PRIVATE123'});d.embfile_add('secret.txt',b'PRIVATE123');self.pdf=d.tobytes()
 def op(self,action,opts=None,data=None):return convert(action,self.pdf if data is None else data,opts or {})[0]
 def test_redaction(self):
  b=self.op('redact-raster',{'pages':'1','x':5,'y':6,'width':50,'height':10,'confirm':True})
  with fitz.open(stream=b,filetype='pdf') as d:
   self.assertEqual(d[0].get_text(),'');self.assertEqual(d.embfile_count(),0);self.assertNotIn('PRIVATE123',str(d.metadata));self.assertNotIn(b'PRIVATE123',b);self.assertEqual(len(d[0].get_images()),1)
   pix=d[0].get_pixmap();img=Image.frombytes('RGB',(pix.width,pix.height),pix.samples);self.assertEqual(img.getpixel((40,45)),(0,0,0));self.assertEqual(img.getpixel((10,10)),(255,255,255));self.assertEqual(img.getpixel((100,80)),(255,255,255))
   # Compare an unaffected lower region to source raster visually/pixelwise at native mask resolution.
   with fitz.open(stream=self.pdf,filetype='pdf') as orig:
    a=orig[0].get_pixmap(dpi=200);z=d[0].get_pixmap(dpi=200);self.assertEqual(a.samples[a.stride*200:],z.samples[z.stride*200:])
 def test_redaction_rotated(self):
  with fitz.open(stream=self.pdf,filetype='pdf') as d:d[0].set_rotation(90);src=d.tobytes()
  b=self.op('redact-raster',{'pages':'1','x':5,'y':6,'width':25,'height':10,'confirm':True},src)
  with fitz.open(stream=b,filetype='pdf') as d:
   self.assertEqual((d[0].rect.width,d[0].rect.height),(400,300));pix=d[0].get_pixmap();img=Image.frombytes('RGB',(pix.width,pix.height),pix.samples);self.assertEqual(img.getpixel((40,25)),(0,0,0))
 def test_replace(self):
  b=self.op('replace-text',{'pages':'1','find':'PRIVATE123','replacement':'NEW'})
  with fitz.open(stream=b,filetype='pdf') as d:self.assertEqual(set(d[0].get_text().splitlines()),{'NEW','Public line'});self.assertEqual(d.metadata['title'],'PRIVATE123') # not redaction
 def test_form_roundtrip(self):
  b=self.op('form-create',{'pages':'1','field':'customer','value':'Alice','x':10,'y':35,'width':65,'height':12});report=json.loads(self.op('form-list',data=b));self.assertEqual(report['fields'][0]['value'],'Alice')
  c=self.op('form-fill',{'field':'customer','value':'Bob'},b)
  with fitz.open(stream=c,filetype='pdf') as d:
   w=next(d[0].widgets());self.assertEqual(w.field_value,'Bob');self.assertEqual(w.text_maxlen,100)
  with self.assertRaises(ValueError):self.op('form-create',{'pages':'1','field':'customer','value':'x','x':10,'y':35,'width':65,'height':12},b)
 def test_compare(self):
  def compare(b):
   with zipfile.ZipFile(io.BytesIO(self.op('compare-pdf',{'pdf_bytes':len(self.pdf)},self.pdf+b))) as z:
    with Image.open(io.BytesIO(z.read('page-01.png'))) as img:self.assertGreater(img.width,img.height)
    return json.loads(z.read('comparison.json'))['pages'][0]
  self.assertEqual(compare(self.pdf)['changed_pixel_percent'],0)
  b=self.op('replace-text',{'pages':'1','find':'PRIVATE123','replacement':'NEW'});r=compare(b);self.assertGreater(r['changed_pixel_percent'],0);self.assertFalse(r['text_equal'])
 def test_compare_different_sizes(self):
  with fitz.open() as d:d.new_page(width=400,height=300);d.new_page();b=d.tobytes()
  with zipfile.ZipFile(io.BytesIO(self.op('compare-pdf',{'pdf_bytes':len(self.pdf)},self.pdf+b))) as z:
   r=json.loads(z.read('comparison.json'));self.assertIsNone(r['pages'][0]['changed_pixel_percent']);self.assertEqual(r['pages'][1]['status'],'missing-in-first')
 def test_pdf_preview(self):
  with Image.open(io.BytesIO(self.op('pdf-preview',{'pages':'1'}))) as im:self.assertEqual(im.size,(500,667))
 def test_office_audit_repack(self):
  d=Document();d.add_paragraph('Office example');buf=io.BytesIO();d.save(buf);raw=buf.getvalue();opts={'source':'.docx'}
  report=json.loads(self.op('office-audit',opts,raw));self.assertTrue(report['crc_ok']);b=self.op('office-repack',opts,raw)
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(b)) as z:self.assertEqual({n:a.read(n) for n in a.namelist()},{n:z.read(n) for n in z.namelist()})
  self.assertEqual(Document(io.BytesIO(b)).paragraphs[0].text,'Office example')
  with self.assertRaises(Exception):self.op('office-repack',opts,raw[:100])
 def test_office_preview(self):
  d=Document();d.add_paragraph('Office preview');buf=io.BytesIO();d.save(buf)
  with Image.open(io.BytesIO(self.op('office-preview',{'source':'.docx'},buf.getvalue()))) as im:self.assertGreater(im.height,im.width)
 def test_office_preview_spreadsheet_and_slides(self):
  # Synthetic fixtures for testing the application converter, not user documents.
  from openpyxl import Workbook
  from pptx import Presentation
  w=Workbook();w.active['A1']='Sheet preview';buf=io.BytesIO();w.save(buf)
  r=Presentation();slide=r.slides.add_slide(r.slide_layouts[5]);slide.shapes.title.text='Slide preview';buf2=io.BytesIO();r.save(buf2)
  for ext,raw in [('.xlsx',buf.getvalue()),('.pptx',buf2.getvalue())]:
   with self.subTest(ext=ext),Image.open(io.BytesIO(self.op('office-preview',{'source':ext},raw))) as im:self.assertGreater(im.width*im.height,10000)
 def test_two_column(self):
  with fitz.open() as d:
   p=d.new_page(width=400,height=400);p.insert_text((20,50),'LEFT 1',color=(1,0,0));p.insert_text((220,50),'RIGHT 1');p.insert_text((20,100),'LEFT 2');p.insert_text((220,100),'RIGHT 2');raw=d.tobytes()
  d=Document(io.BytesIO(self.op('word-layout',{'reading':'columns'},raw)));self.assertEqual([p.text for p in d.paragraphs],['LEFT 1','LEFT 2','RIGHT 1','RIGHT 2']);self.assertEqual(str(d.paragraphs[0].runs[0].font.color.rgb),'FF0000')
 def test_invalid(self):
  cases=[('redact-raster',{'pages':'1','x':1,'y':1,'width':20,'height':20}),('redact-raster',{'pages':'1','x':90,'y':1,'width':20,'height':20,'confirm':True}),('replace-text',{'pages':'1','find':'PRIVATE','replacement':'new'}),('replace-text',{'pages':'1','find':'PRIVATE123','replacement':'A'*100}),('form-fill',{'field':'missing','value':'a'}),('form-create',{'pages':'1','field':'x','value':'a','x':10,'y':10,'width':1,'height':1}),('compare-pdf',{'pdf_bytes':1}),('pdf-preview',{'pages':'2'})]
  for action,opts in cases:
   with self.subTest(action=action,opts=opts),self.assertRaises(ValueError):self.op(action,opts)
