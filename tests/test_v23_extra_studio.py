import io,unittest,fitz
from document_studio import convert
from openpyxl import Workbook
from pptx import Presentation
class ExtraStudioTests(unittest.TestCase):
 def test_mixed_ocr(self):
  with fitz.open() as a,fitz.open() as b:
   a.new_page(width=300,height=400).insert_text((30,60),'NovaTools Page',fontsize=25)
   b.insert_pdf(a);p=b.new_page(width=300,height=400);p.insert_image(p.rect,stream=a[0].get_pixmap(dpi=200).tobytes('png'));raw=b.tobytes()
  data,_,_=convert('ocr-pdf',raw,{'mode':'scan-only','lang':'eng'})
  with fitz.open(stream=data,filetype='pdf') as d:
   self.assertEqual(len(d),2);self.assertFalse(d[0].get_images());self.assertTrue(d[1].get_images());self.assertTrue(all('NovaTools Page' in p.get_text() for p in d))
 def test_office_excel_powerpoint_pdf(self):
  w=Workbook();w.active['A1']='NovaTools Excel';b=io.BytesIO();w.save(b)
  p=Presentation();p.slides.add_slide(p.slide_layouts[0]).shapes.title.text='NovaTools Slides';c=io.BytesIO();p.save(c)
  for ext,raw,expected in [('.xlsx',b.getvalue(),'NovaTools Excel'),('.pptx',c.getvalue(),'NovaTools Slides')]:
   data,_,_=convert('office-export',raw,{'source':ext,'preset':'print','pages':'1'})
   with fitz.open(stream=data,filetype='pdf') as d:self.assertEqual(len(d),1);self.assertIn(expected,d[0].get_text())
