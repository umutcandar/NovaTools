import io,json,unittest,zipfile
import fitz
from PIL import ImageFont
from openpyxl import Workbook,load_workbook
from document_studio import convert
from test_v27_next import saved

class GridTests(unittest.TestCase):
 def fixture(self):
  w=Workbook();w.active.title='Veriler';w.active['A1']='Eski';w.active['B2']=42;w.active['B2'].number_format='0.00';w.active['M1']='outside';w.create_sheet('Other')['A1']='keep';return saved(w)
 def test_grid_read(self):
  d=json.loads(convert('xlsx-grid',self.fixture(),{'source':'.xlsx'})[0]);self.assertEqual(d['sheets'][0]['cells']['A1']['value'],'Eski');self.assertEqual(d['sheets'][0]['cells']['B2']['kind'],'number');self.assertNotIn('M1',d['sheets'][0]['cells']);self.assertEqual(d['sheets'][1]['name'],'Other')
 def test_grid_save(self):
  raw=self.fixture();data=convert('xlsx-grid-save',raw,{'source':'.xlsx','sheet':'Veriler','edits':[{'cell':'A1','value':'=1+1 Türkçe','valueType':'text'},{'cell':'B2','value':'19.5','valueType':'number'}]})[0];w=load_workbook(io.BytesIO(data));self.assertEqual(w.active['A1'].data_type,'s');self.assertEqual(w.active['A1'].value,'=1+1 Türkçe');self.assertEqual(w.active['B2'].value,19.5);self.assertEqual(w.active['B2'].number_format,'0.00');self.assertEqual(w['Other']['A1'].value,'keep');self.assertEqual(w.active['M1'].value,'outside')
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(data)) as b:self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],['xl/worksheets/sheet1.xml'])
 def test_grid_atomic_reject(self):
  raw=self.fixture();a={'cell':'A1','value':'new','valueType':'text'};base={'source':'.xlsx','sheet':'Veriler'}
  for edits in ([a,a],[a,dict(a,cell='C3')],[a,dict(a,cell='M1')],[a]*9):
   with self.assertRaises(ValueError):convert('xlsx-grid-save',raw,dict(base,edits=edits))
  self.assertEqual(load_workbook(io.BytesIO(raw)).active['A1'].value,'Eski')
 def test_formula_reject(self):
  w=Workbook();w.active['A1']='old';w.active['B1']='=1+1';raw=saved(w);grid=json.loads(convert('xlsx-grid',raw,{'source':'.xlsx'})[0]);self.assertFalse(grid['sheets'][0]['cells']['B1']['editable'])
  with self.assertRaises(ValueError):convert('xlsx-grid-save',raw,{'source':'.xlsx','sheet':'Sheet','edits':[{'cell':'A1','value':'new','valueType':'text'}]})
 def test_unicode_pdf(self):
  with fitz.open() as d:
   p=d.new_page();path=ImageFont.truetype('DejaVuSans.ttf',12).path;p.insert_font(fontname='Original',fontfile=path);p.insert_text((50,80),'İstanbul Türkiye',fontname='Original',fontsize=18,color=(.2,.3,.4));p.insert_text((50,130),'Keep line');raw=d.tobytes()
  data=convert('replace-unicode',raw,{'pages':'1','find':'İstanbul Türkiye','replacement':'Şişli Çığ'})[0]
  with fitz.open(stream=data,filetype='pdf') as d:
   self.assertIn('Şişli Çığ',d[0].get_text());self.assertIn('Keep line',d[0].get_text());self.assertNotIn('İstanbul Türkiye',d[0].get_text());self.assertTrue(d[0].get_pixmap().width>0)
  for new in ['中文','a'*100]:
   with self.assertRaises(ValueError):convert('replace-unicode',raw,{'pages':'1','find':'İstanbul Türkiye','replacement':new})
 def test_docx_replace(self):
  from docx import Document
  d=Document();r=d.add_paragraph().add_run('Original word');r.bold=True;d.add_paragraph('keep');d.add_table(1,1).cell(0,0).text='cell';raw=saved(d)
  opts={'source':'.docx','find':'Original word','replacement':'Türkçe yazı'}
  data=convert('docx-replace',raw,opts)[0];o=Document(io.BytesIO(data));self.assertEqual(o.paragraphs[0].text,'Türkçe yazı');self.assertTrue(o.paragraphs[0].runs[0].bold);self.assertEqual(o.paragraphs[1].text,'keep');self.assertEqual(o.tables[0].cell(0,0).text,'cell')
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(data)) as b:self.assertEqual([n for n in a.namelist() if a.read(n)!=b.read(n)],['word/document.xml'])
  with self.assertRaises(ValueError):convert('docx-replace',raw,dict(opts,find='Original'))
  d.add_paragraph('Original word')
  with self.assertRaises(ValueError):convert('docx-replace',saved(d),opts)
