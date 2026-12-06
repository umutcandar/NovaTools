import io,unittest,zipfile,tempfile,pathlib
import fitz
from PIL import Image
from document_studio import convert
from worker_guard import validated_result
from openpyxl import Workbook,load_workbook
from pptx import Presentation
from docx import Document

def saved(obj):
 b=io.BytesIO();obj.save(b);return b.getvalue()
class NextTests(unittest.TestCase):
 def test_redact_searchable(self):
  with fitz.open() as d:
   p=d.new_page(width=400,height=400);p.insert_text((30,60),'SECRET123',fontsize=24);p.insert_text((30,150),'Public text remains',fontsize=24);d.set_metadata({'title':'SECRET123'});d.embfile_add('secret.txt',b'SECRET123');raw=d.tobytes()
  data=convert('redact-searchable',raw,{'pages':'1','x':5,'y':5,'width':70,'height':15,'confirm':True,'lang':'eng'})[0]
  with fitz.open(stream=data,filetype='pdf') as d:
   self.assertIn('Public text remains',d[0].get_text());self.assertNotIn('SECRET',d[0].get_text());self.assertNotIn('SECRET123',str(d.metadata));self.assertEqual(d.embfile_count(),0);pix=d[0].get_pixmap();im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples);self.assertEqual(im.getpixel((50,50)),(0,0,0));self.assertEqual(im.getpixel((50,100)),(255,255,255))
  with self.assertRaises(ValueError):convert('redact-searchable',raw,{'pages':'1','x':5,'y':5,'width':70,'height':15,'lang':'eng'})
 def test_xlsx_literal_and_number(self):
  w=Workbook();w.active.title='Veriler';w.active['A1']='old';w.active['A1'].number_format='0.00';w.active['B1']=12;w.create_sheet('Other')['A1']='keep';raw=saved(w)
  base={'source':'.xlsx','sheet':'Veriler','cell':'A1'}
  data=convert('xlsx-cell',raw,dict(base,valueType='text',value='=1+1 Türkçe'))[0];o=load_workbook(io.BytesIO(data));self.assertEqual(o['Veriler']['A1'].value,'=1+1 Türkçe');self.assertEqual(o['Veriler']['A1'].data_type,'s');self.assertEqual(o['Veriler']['A1'].number_format,'0.00');self.assertEqual(o['Other']['A1'].value,'keep')
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(data)) as b:self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],['xl/worksheets/sheet1.xml'])
  data=convert('xlsx-cell',raw,dict(base,valueType='number',value='-123.45'))[0];self.assertEqual(load_workbook(io.BytesIO(data))['Veriler']['A1'].value,-123.45)
  for val in ['NaN','1234567890123456','1e999']:
   with self.assertRaises(ValueError):convert('xlsx-cell',raw,dict(base,valueType='number',value=val))
 def test_xlsx_reject(self):
  w=Workbook();w.active['A1']='old';w.active['B1']='=1+1'
  with self.assertRaises(ValueError):convert('xlsx-cell',saved(w),{'source':'.xlsx','sheet':'Sheet','cell':'A1','value':'x'})
  w.active['B1']=2;w.active.protection.sheet=True
  with self.assertRaises(ValueError):convert('xlsx-cell',saved(w),{'source':'.xlsx','sheet':'Sheet','cell':'A1','value':'x'})
 def test_pptx_run(self):
  r=Presentation();s=r.slides.add_slide(r.slide_layouts[5]);s.shapes.title.text='Original title';s.shapes.title.text_frame.paragraphs[0].runs[0].font.bold=True;r.slides.add_slide(r.slide_layouts[5]).shapes.title.text='Keep';raw=saved(r)
  opts={'source':'.pptx','slide':'1','find':'Original title','replacement':'Yeni başlık'}
  b=convert('pptx-replace',raw,opts)[0];out=Presentation(io.BytesIO(b));self.assertEqual(out.slides[0].shapes.title.text,'Yeni başlık');self.assertTrue(out.slides[0].shapes.title.text_frame.paragraphs[0].runs[0].font.bold);self.assertEqual(out.slides[1].shapes.title.text,'Keep')
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(b)) as z:self.assertEqual([n for n in a.namelist() if a.read(n)!=z.read(n)],['ppt/slides/slide1.xml'])
  for val in ['missing','Original']:
   with self.assertRaises(ValueError):convert('pptx-replace',raw,dict(opts,find=val))
 def test_recover_corrupt_member(self):
  import struct
  d=Document();d.add_paragraph('Türkçe kurtarma');d.add_table(1,1).cell(0,0).text='Tablo';raw=bytearray(saved(d))
  with zipfile.ZipFile(io.BytesIO(raw)) as z:i=z.getinfo('docProps/core.xml');off=i.header_offset;nl,ex=struct.unpack_from('<HH',raw,off+26);start=off+30+nl+ex;raw[start+i.compress_size//2]^=255
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   try: bad=z.testzip()
   except (zipfile.BadZipFile, __import__("zlib").error):bad="broken"
   self.assertIsNotNone(bad)
  data,name,mime=convert('docx-recover',bytes(raw),{'source':'.docx'});self.assertEqual(data.decode(),'Türkçe kurtarma\nTablo\n');self.assertEqual(mime,'text/plain')
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td);(p/'out').write_bytes(data);(p/'meta').write_text('{"name":"recovered-body.txt","mime":"text/plain"}');self.assertEqual(validated_result(p/'out',p/'meta',10000)[0],data)
 def test_recover_reject_unsafe(self):
  d=Document();d.add_paragraph('hello');raw=saved(d);b=io.BytesIO(raw)
  with zipfile.ZipFile(b,'a') as z:z.writestr('../evil','x')
  with self.assertRaises(ValueError):convert('docx-recover',b.getvalue(),{'source':'.docx'})
 def test_shared_string_workbook(self):
  import xlsxwriter
  b=io.BytesIO();w=xlsxwriter.Workbook(b,{'in_memory':True});s=w.add_worksheet('Data');s.write('A1','old');s.write('B1','old');w.close()
  data=convert('xlsx-cell',b.getvalue(),{'source':'.xlsx','sheet':'Data','cell':'A1','value':'new','valueType':'text'})[0]
  o=load_workbook(io.BytesIO(data));self.assertEqual(o.active['A1'].value,'new');self.assertEqual(o.active['B1'].value,'old')
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   from lxml import etree
   self.assertNotIn('count',etree.fromstring(z.read('xl/sharedStrings.xml')).attrib)
 def test_chart_workbook_rejected(self):
  from openpyxl.chart import BarChart,Reference
  w=Workbook();w.active['A1']=1;w.active['A2']=2;c=BarChart();c.add_data(Reference(w.active,min_col=1,min_row=1,max_row=2));w.active.add_chart(c,'C1')
  with self.assertRaises(ValueError):convert('xlsx-cell',saved(w),{'source':'.xlsx','sheet':'Sheet','cell':'A1','value':'3','valueType':'number'})
