import io,zipfile,unittest
import fitz
from document_studio import convert
from docx import Document
from pptx import Presentation
class FinishTests(unittest.TestCase):
 def setUp(self):
  with fitz.open() as d:
   for i,(w,h) in enumerate([(300,400),(400,300),(300,400)]):
    p=d.new_page(width=w,height=h);p.insert_text((30,50),f'Page {i+1}',fontsize=18,fontname='hebo');p.draw_rect(fitz.Rect(30,100,120,150),fill=(.2,.4,.7))
   self.pdf=d.tobytes()
 def run_op(self,k,opts=None,data=None):return convert(k,self.pdf if data is None else data,opts or {})[0]
 def test_visual_word(self):
  d=Document(io.BytesIO(self.run_op('word-facsimile',{'pages':'2,1'})));self.assertEqual(len(d.inline_shapes),2);self.assertEqual(len(d.sections),2);self.assertAlmostEqual(d.sections[0].page_width.pt,400,places=0);self.assertAlmostEqual(d.sections[1].page_height.pt,400,places=0)
 def test_editable_pptx(self):
  p=Presentation(io.BytesIO(self.run_op('powerpoint-text',{'pages':'3,1'})));self.assertEqual(len(p.slides),2)
  for i,n in enumerate((3,1)):
   sh=p.slides[i].shapes[0];self.assertEqual(sh.text,f'Page {n}');self.assertTrue(sh.text_frame.paragraphs[0].runs[0].font.bold);self.assertLessEqual(sh.left+sh.width,p.slide_width)
 def test_crop(self):
  with fitz.open(stream=self.run_op('crop-pages',{'pages':'2','left':10,'right':20,'top':10,'bottom':10}),filetype='pdf') as d:
   self.assertEqual(d[0].rect.width,300);self.assertAlmostEqual(d[1].rect.width,280,places=1);self.assertAlmostEqual(d[1].rect.height,240,places=1);p=d[1];p.set_cropbox(p.mediabox);self.assertIn('Page 2',p.get_text())
 def test_split(self):
  with zipfile.ZipFile(io.BytesIO(self.run_op('split-groups',{'groups':'3,1;2-3'}))) as z:
   self.assertEqual(z.namelist(),['part-01.pdf','part-02.pdf'])
   for name,expected in zip(z.namelist(),[[3,1],[2,3]]):
    with fitz.open(stream=z.read(name),filetype='pdf') as d:self.assertEqual([p.get_text().strip() for p in d],[f'Page {i}' for i in expected])
 def test_combine(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for n in range(2):
    d=Document();d.add_paragraph(f'Office sample {n}');x=io.BytesIO();d.save(x);z.writestr(f'{n}.docx',x.getvalue())
  with fitz.open(stream=self.run_op('office-combine',data=b.getvalue()),filetype='pdf') as d:self.assertEqual([p.get_text().strip() for p in d],['Office sample 0','Office sample 1'])
 def test_invalid(self):
  for k,opts in [('crop-pages',{'left':50}),('crop-pages',{'left':float('nan')}),('split-groups',{'groups':'1;;2'}),('split-groups',{'groups':'99'}),('word-facsimile',{'dpi':300}),('powerpoint-text',{'pages':'9'})]:
   with self.subTest(k=k,opts=opts),self.assertRaises(ValueError):self.run_op(k,opts)
