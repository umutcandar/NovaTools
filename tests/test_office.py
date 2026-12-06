import tempfile, pathlib, sys, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from office_engine import convert
from docx import Document
from openpyxl import Workbook
from pptx import Presentation
import fitz
class OfficeTests(unittest.TestCase):
    def test_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)
            d=Document(); d.add_paragraph('Türkçe NovaTools 123'); d.save(p/'word.docx')
            w=Workbook(); w.active['A1']='NovaTools 123'; w.save(p/'excel.xlsx')
            r=Presentation(); s=r.slides.add_slide(r.slide_layouts[0]); s.shapes.title.text='NovaTools 123'; r.save(p/'slides.pptx')
            for name in ['word.docx','excel.xlsx','slides.pptx']:
                with self.subTest(name=name):
                    dest=p/(name+'.pdf'); convert(p/name,dest)
                    with fitz.open(dest) as pdf:
                        text=' '.join(page.get_text() for page in pdf)
                        self.assertIn('NovaTools 123',text)
                        if name=='word.docx': self.assertIn('Türkçe',text)
    def test_reject(self):
        with self.assertRaises(ValueError): convert('bad.exe','out.pdf')
if __name__=='__main__': unittest.main(verbosity=2)
