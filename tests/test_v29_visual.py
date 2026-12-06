import io,json,unittest,zipfile
from openpyxl import Workbook,load_workbook
from pptx import Presentation
from pptx.util import Inches
from document_studio import convert
from test_v27_next import saved

class VisualTests(unittest.TestCase):
 def workbook(self):
  w=Workbook();w.active['B2']=12;w.active['B2'].number_format='0.00';w.active['F4']='keep';w.create_sheet('Other')['A1']='keep';return w
 def test_insert(self):
  raw=saved(self.workbook());opts={'source':'.xlsx','sheet':'Sheet','edits':[{'cell':'A1','value':'=2+2','valueType':'text'},{'cell':'L20','value':'19.5','valueType':'number'},{'cell':'C2','value':'Türkçe','valueType':'text'}]};out=convert('xlsx-grid-expand',raw,opts)[0];w=load_workbook(io.BytesIO(out));self.assertEqual(w.active['A1'].data_type,'s');self.assertEqual(w.active['A1'].value,'=2+2');self.assertEqual(w.active['L20'].value,19.5);self.assertEqual(w.active['C2'].value,'Türkçe');self.assertEqual(w.active['B2'].number_format,'0.00');self.assertEqual(w.active.calculate_dimension(),'A1:L20');self.assertEqual(w['Other']['A1'].value,'keep')
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(out)) as b:self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],['xl/worksheets/sheet1.xml'])
 def test_reject_insert(self):
  opts={'source':'.xlsx','sheet':'Sheet','edits':[{'cell':'A1','value':'x','valueType':'text'}]}
  w=self.workbook();w.active['D5']='=B2';
  with self.assertRaises(ValueError):convert('xlsx-grid-expand',saved(w),opts)
  w=self.workbook();w.active.merge_cells('C3:D3')
  with self.assertRaises(ValueError):convert('xlsx-grid-expand',saved(w),opts)
  w=self.workbook();w.active.auto_filter.ref='B2:F4'
  with self.assertRaises(ValueError):convert('xlsx-grid-expand',saved(w),opts)
 def presentation(self):
  p=Presentation();s=p.slides.add_slide(p.slide_layouts[6]);shape=s.shapes.add_textbox(Inches(1),Inches(1),Inches(6),Inches(1));para=shape.text_frame.paragraphs[0];r=para.add_run();r.text='Repeat text';r.font.bold=True;r=para.add_run();r.text='Repeat text';s2=p.slides.add_slide(p.slide_layouts[6]);s2.shapes.add_textbox(Inches(1),Inches(1),Inches(6),Inches(1)).text='Other';return saved(p)
 def test_slides(self):
  raw=self.presentation();base={'source':'.pptx','slide':'1'};m=json.loads(convert('pptx-grid',raw,base)[0]);self.assertEqual(m['slideCount'],2);self.assertEqual([r['value'] for r in m['runs']],['Repeat text','Repeat text']);out=convert('pptx-grid-save',raw,dict(base,edits=[{'id':0,'value':'Türkçe'},{'id':1,'value':'New'}]))[0];p=Presentation(io.BytesIO(out));r=p.slides[0].shapes[0].text_frame.paragraphs[0].runs;self.assertEqual([x.text for x in r],['Türkçe','New']);self.assertTrue(r[0].font.bold);self.assertEqual(p.slides[1].shapes[0].text,'Other')
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(out)) as b:self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],['ppt/slides/slide1.xml'])
 def test_slide_invalid(self):
  raw=self.presentation();base={'source':'.pptx','slide':'1'}
  for edits in ([{'id':0,'value':'x'},{'id':0,'value':'y'}],[{'id':4,'value':'x'}],[{'id':0,'value':'x'*30}]):
   with self.assertRaises(ValueError):convert('pptx-grid-save',raw,dict(base,edits=edits))
  with self.assertRaises(ValueError):convert('pptx-grid',raw,dict(base,slide='3'))

 def test_pdf_spans(self):
  import fitz
  with fitz.open() as d:
   p=d.new_page();p.insert_text((40,90),'Original word',fontsize=18);p.insert_text((40,150),'Keep line',fontsize=18);raw=d.tobytes()
  model=json.loads(convert('pdf-span-list',raw,{'pages':'1'})[0]);self.assertEqual([s['text'] for s in model['spans']],['Original word','Keep line']);self.assertTrue(all(0<s['x']<100 and 0<s['h']<100 for s in model['spans']))
  out=convert('replace-unicode',raw,{'pages':'1','find':'Original word','replacement':'New text'})[0]
  with fitz.open(stream=out,filetype='pdf') as d:self.assertIn('New text',d[0].get_text());self.assertIn('Keep line',d[0].get_text())
  with fitz.open(stream=raw,filetype='pdf') as d:
   d[0].add_redact_annot(fitz.Rect(30,130,150,160));pending=d.tobytes()
  for action in ('pdf-span-list','replace-unicode','replace-text'):
   with self.assertRaises(ValueError):convert(action,pending,{'pages':'1','find':'Original word','replacement':'New text'})
