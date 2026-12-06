import io,json,unittest,zipfile
import fitz
from PIL import Image,ImageDraw,ImageFont
from docx import Document
from document_studio import convert
from test_v31_word import rich_word,positioned_fixture
from test_v24_pro import sample

def mixed():
    im=Image.new('RGB',(1200,600),'white');draw=ImageDraw.Draw(im);draw.text((60,80),'Scanned page text 12345',font=ImageFont.truetype('DejaVuSans.ttf',64),fill='black');b=io.BytesIO();im.save(b,format='PNG')
    with fitz.open(stream=sample(),filetype='pdf') as d:
        p=d.new_page(width=600,height=300);p.insert_image(p.rect,stream=b.getvalue());d.new_page(width=400,height=500);return d.tobytes()
def archive(items):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in items:z.writestr(k,v)
    return b.getvalue()
class Word32(unittest.TestCase):
    def test_auto_mixed(self):
        data=convert('word-auto',mixed(),{'lang':'eng'})[0];d=Document(io.BytesIO(data));self.assertEqual(len(d.sections),4);self.assertEqual(d.tables[0].cell(1,0).text,'Alpha');self.assertEqual(len(d.inline_shapes),1);self.assertIn('Scanned page text 12345',' '.join(p.text for p in d.paragraphs));self.assertIn('Second page',' '.join(p.text for p in d.paragraphs))
    def test_report(self):
        data=convert('word-auto-report',mixed(),{'lang':'eng'})[0]
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info=json.loads(z.read('conversion-report.json'));self.assertEqual([p['mode'] for p in info['source_pages']],['native-layout','native-layout','ocr-text','blank']);self.assertEqual(info['output_native_token_overlap'],1.0);self.assertEqual(info['selected_page_count'],4);self.assertIn('rendered.pdf',z.namelist());self.assertEqual(Image.open(io.BytesIO(z.read('comparison-01.png'))).size,(960,680));self.assertEqual(z.testzip(),None)
    def test_selected(self):
        d=Document(io.BytesIO(convert('word-auto',mixed(),{'pages':'3,1','lang':'eng'})[0]));self.assertEqual(len(d.sections),2);self.assertIn('Scanned page',d.paragraphs[0].text);self.assertEqual(d.tables[0].cell(1,0).text,'Alpha')
    def test_pdf_batch(self):
        data=convert('word-batch',archive([('first.pdf',sample()),('second.pdf',positioned_fixture())]),{})[0]
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.namelist(),['01-first.docx','02-second.docx']);self.assertEqual(Document(io.BytesIO(z.read('01-first.docx'))).tables[0].cell(1,0).text,'Alpha');self.assertEqual(len(Document(io.BytesIO(z.read('02-second.docx'))).sections),2)
    def test_word_batch(self):
        data=convert('word-pdf-batch',archive([('first.docx',rich_word()),('second.docx',rich_word())]),{})[0]
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.namelist(),['01-first.pdf','02-second.pdf'])
            for name in z.namelist():
                with fitz.open(stream=z.read(name),filetype='pdf') as d:self.assertEqual(len(d),2);self.assertIn('Türkçe ölçüm: 123',d[0].get_text())
    def test_reject_batches(self):
        for items in ([('../bad.pdf',sample())],[('a.pdf',sample()),('A.pdf',sample())],[('a.docx',rich_word())],[('good.pdf',sample()),('bad.pdf',b'not pdf')]):
            with self.assertRaises(ValueError):convert('word-batch',archive(items),{})
    def test_pdfa_candidate(self):
        raw=convert('word-pdfa',rich_word(),{'source':'.docx'})[0]
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            report=json.loads(z.read('archive-report.json'));self.assertEqual(report['independent_validation'],'not performed');self.assertEqual(report['page_count'],2)
            with fitz.open(stream=z.read('pdfa-candidate.pdf'),filetype='pdf') as d:self.assertIn('<pdfaid:part>2</pdfaid:part>',d.get_xml_metadata());self.assertIn('Türkçe ölçüm: 123',d[0].get_text())
        with self.assertRaises(ValueError):convert('word-pdfa',rich_word(),{'source':'.docx','pages':'1'})
    def test_auto_limits(self):
        with fitz.open() as d:
            for _ in range(11):d.new_page().insert_text((30,30),'hello')
            with self.assertRaises(ValueError):convert('word-auto',d.tobytes(),{})
        with self.assertRaises(ValueError):convert('word-auto',mixed(),{'pages':'3','lang':'unsupported'})
    def test_merged_table(self):
        with fitz.open() as d:
            p=d.new_page(width=400,height=500)
            for x in (40,320):p.draw_line((x,80),(x,200))
            p.draw_line((150,120),(150,200))
            for y in (80,120,160,200):p.draw_line((40,y),(320,y))
            for x,y,t in [(50,105,'Merged heading'),(50,145,'A'),(190,145,'B'),(50,185,'C'),(190,185,'D')]:p.insert_text((x,y),t)
            raw=d.tobytes()
        word=Document(io.BytesIO(convert('word-auto',raw,{})[0]));table=word.tables[0];self.assertEqual(table.cell(0,0).text,'Merged heading');self.assertEqual(table.cell(0,1).text,'Merged heading');self.assertEqual(table.cell(0,0)._tc,table.cell(0,1)._tc);self.assertEqual(table.cell(1,1).text,'B');self.assertAlmostEqual(table.columns[0].width.pt,110,delta=1);self.assertAlmostEqual(table.columns[1].width.pt,170,delta=1)
