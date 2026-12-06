import io,json,unittest,zipfile
from openpyxl import Workbook,load_workbook
from document_studio import convert
from document_formula import compute
from test_v27_next import saved
from test_v29_visual import VisualTests

class FormulaTests(unittest.TestCase):
 def fixture(self):
  w=Workbook();s=w.active;s['A1']=2;s['A2']=3;s['B1']='=SUM(A1:A2)';s['B2']='=B1*2';s['D1']='Label';s['A1'].number_format='0.00';return w
 def options(self,*edits):return {'source':'.xlsx','sheet':'Sheet','edits':[dict(cell=c,value=v,valueType=t) for c,v,t in edits]}
 def test_grid(self):
  m=json.loads(convert('xlsx-formula-grid',saved(self.fixture()),{'source':'.xlsx'})[0]);self.assertEqual(m['sheets'][0]['cells']['B1']['value'],'=SUM(A1:A2)');self.assertFalse(m['sheets'][0]['cells']['D1']['editable'])
 def test_recalculate(self):
  raw=saved(self.fixture());out=convert('xlsx-formula-save',raw,self.options(('A1','7','number'),('C1','=AVERAGE(A1:A2)+MAX(B1,B2)','formula'),('L20','=MIN(A1,A2)','formula')))[0];w=load_workbook(io.BytesIO(out));v=load_workbook(io.BytesIO(out),data_only=True);self.assertEqual(w.active['C1'].value,'=AVERAGE(A1:A2)+MAX(B1,B2)');self.assertEqual([v.active[x].value for x in ('A1','B1','B2','C1','L20')],[7,10,20,25,3]);self.assertEqual(w.active['D1'].value,'Label');self.assertEqual(w.active['A1'].number_format,'0.00');self.assertTrue(w.calculation.fullCalcOnLoad)
  with zipfile.ZipFile(io.BytesIO(raw)) as a,zipfile.ZipFile(io.BytesIO(out)) as b:self.assertEqual(set(n for n in a.namelist() if a.read(n)!=b.read(n)),{'xl/workbook.xml','xl/worksheets/sheet1.xml'})
 def test_reject(self):
  raw=saved(self.fixture())
  for f in ('=A1/0','=C1+1','=WEBSERVICE(A1)','=M1','=D1','=SUM(A1,A2,RANGE)','=0X10','=2**3','=1//2','=SUM(A1:L21)','=A1+1E101'):
   with self.subTest(f=f),self.assertRaises(ValueError):convert('xlsx-formula-save',raw,self.options(('C1',f,'formula')))
  with self.assertRaises(ValueError):convert('xlsx-formula-save',raw,self.options(('D1','2','number')))
 def test_structured(self):
  for mode in ('multi','merged','range','unsupported'):
   w=self.fixture()
   if mode=='multi':w.create_sheet('Other')
   elif mode=='merged':w.active.merge_cells('C3:D3')
   elif mode=='range':w.active['M1']=3
   else:w.active['C1']='=IF(A1>0,1,0)'
   with self.subTest(mode=mode),self.assertRaises(ValueError):convert('xlsx-formula-grid',saved(w),{'source':'.xlsx'})
 def test_blank_and_arithmetic(self):
  raw=saved(self.fixture());out=convert('xlsx-formula-save',raw,self.options(('A1','','blank'),('C1','=(A2+1)*-2/4','formula')))[0];v=load_workbook(io.BytesIO(out),data_only=True);self.assertEqual([v.active[x].value for x in ('A1','B1','B2','C1')],[None,3,6,-2])
 def test_slide_preview(self):
  raw=VisualTests().presentation();base={'source':'.pptx','pages':'1'};a=convert('office-preview',raw,base)[0];b,name,mime=convert('pptx-grid-preview',raw,{'source':'.pptx','slide':'1','edits':[{'id':0,'value':'Edited'}]});self.assertEqual(mime,'image/png');self.assertTrue(b.startswith(b'\x89PNG'));self.assertNotEqual(a,b)
