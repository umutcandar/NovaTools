import io,json,unittest,zipfile
import fitz
from docx import Document
from docx.enum.section import WD_SECTION_START,WD_ORIENT
from docx.shared import Pt, Inches
from PIL import Image
from document_studio import convert
from test_v24_pro import sample

def positioned_fixture():
 with fitz.open() as d:
  for i,(w,h) in enumerate([(500,650),(650,500)]):
   p=d.new_page(width=w,height=h);p.insert_text((50,60),f'NovaTools Professional {i+1}',fontsize=18,fontname='hebo',color=(.1,.3,.6));p.insert_text((50,150),'Left column',fontsize=12);p.insert_text((250,150),'Right column',fontsize=12);p.insert_text((60,300),'Footer text',fontsize=10,fontname='tiro')
  return d.tobytes()

def rich_word():
 d=Document();sec=d.sections[0];sec.page_width=Pt(595);sec.page_height=Pt(842);sec.header.paragraphs[0].text='NOVATOOLS HEADER';sec.footer.paragraphs[0].text='Footer 2026';p=d.add_paragraph();r=p.add_run('Türkçe ölçüm: 123');r.bold=True;r.font.name='DejaVu Sans';r.font.size=Pt(18);t=d.add_table(rows=2,cols=2);t.style='Table Grid';t.cell(0,0).text='Item';t.cell(1,0).text='Motor';t.cell(1,1).text='42';img=io.BytesIO();Image.new('RGB',(120,60),'#237ac0').save(img,format='PNG');d.add_picture(img,width=Inches(1.5));s=d.add_section(WD_SECTION_START.NEW_PAGE);s.orientation=WD_ORIENT.LANDSCAPE;s.page_width=Pt(842);s.page_height=Pt(595);d.add_paragraph('Landscape page');b=io.BytesIO();d.save(b);return b.getvalue()

class WordTests(unittest.TestCase):
 def test_positioned(self):
  raw=positioned_fixture();data=convert('word-positioned',raw,{})[0];d=Document(io.BytesIO(data));self.assertEqual(len(d.sections),2);self.assertEqual(len([p for p in d.paragraphs if p.text.strip()]),8);self.assertEqual(len(d.element.xpath('.//w:framePr')),8);self.assertEqual(d.sections[1].page_width.pt,650);self.assertTrue(d.paragraphs[0].runs[0].bold);self.assertEqual(str(d.paragraphs[0].runs[0].font.color.rgb),'1A4D99')
  pdf=convert('word-pdf',data,{'source':'.docx'})[0]
  with fitz.open(stream=pdf,filetype='pdf') as p:
   self.assertEqual(len(p),2)
   for i,pg in enumerate(p):self.assertIn(f'NovaTools Professional {i+1}',pg.get_text());self.assertAlmostEqual(pg.search_for('Right column')[0].x0,250,delta=3)
 def test_positioned_selection(self):
  out=convert('word-positioned',positioned_fixture(),{'pages':'2'})[0];d=Document(io.BytesIO(out));self.assertEqual(len(d.sections),1);self.assertEqual(d.sections[0].page_width.pt,650);self.assertIn('Professional 2',d.paragraphs[0].text)
 def test_unsupported(self):
  with self.assertRaises(ValueError):convert('word-positioned',sample(),{})
  with fitz.open(stream=positioned_fixture(),filetype='pdf') as d:
   d[0].set_rotation(90);raw=d.tobytes()
  with self.assertRaises(ValueError):convert('word-positioned',raw,{})
  with self.assertRaises(ValueError):convert('word-positioned',b'invalid',{})
 def test_reconstructed(self):
  out=convert('word-layout',sample(),{})[0];d=Document(io.BytesIO(out));self.assertEqual([(s.page_width.pt,s.page_height.pt) for s in d.sections],[(400,500),(300,400)]);self.assertEqual(d.tables[0].cell(1,0).text,'Alpha');self.assertEqual(len(d.inline_shapes),1);self.assertEqual(d.paragraphs[0].runs[0].font.name,'Liberation Sans');self.assertAlmostEqual(d.tables[0].columns[0].width.pt,140,delta=1)
 def test_rich_word_pdf(self):
  raw=rich_word();data=convert('word-pdf',raw,{'source':'.docx','preset':'print'})[0]
  with fitz.open(stream=data,filetype='pdf') as p:
   self.assertEqual(len(p),2);self.assertAlmostEqual(p[0].rect.width,595,delta=2);self.assertAlmostEqual(p[1].rect.width,842,delta=2);self.assertIn('Türkçe ölçüm: 123',p[0].get_text());self.assertIn('NOVATOOLS HEADER',p[0].get_text());self.assertIn('Footer 2026',p[1].get_text());self.assertIn('Motor',p[0].get_text());self.assertIn('42',p[0].get_text());self.assertEqual(len(p[0].get_image_info()),1);self.assertIn('Landscape page',p[1].get_text())
 def test_report(self):
  data=convert('word-pdf-report',rich_word(),{'source':'.docx','pages':'2'})[0]
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   self.assertEqual(z.namelist(),['word.pdf','conversion-report.json']);info=json.loads(z.read('conversion-report.json'));self.assertEqual(info['page_count'],1);self.assertEqual(info['bytes'],len(z.read('word.pdf')));self.assertTrue(info['output_fonts']);self.assertTrue(any(f['embedded_detected'] for f in info['output_fonts']));self.assertAlmostEqual(info['pages'][0]['width_pt'],842,delta=2)
 def test_text(self):
  d=Document(io.BytesIO(convert('word-text',positioned_fixture(),{'pages':'2'})[0]));self.assertIn('NovaTools Professional 2',' '.join(p.text for p in d.paragraphs));self.assertNotIn('NovaTools Professional 1',' '.join(p.text for p in d.paragraphs))
  with fitz.open() as a:a.new_page();raw=a.tobytes()
  with self.assertRaises(ValueError):convert('word-text',raw,{})
 def test_word_pdf_invalid(self):
  for opt in ({'source':'.xlsx'},{'source':'.docx','preset':'unknown'}):
   with self.assertRaises(ValueError):convert('word-pdf',rich_word(),opt)
 def test_turkish_positioned(self):
  from pathlib import Path
  import subprocess
  font=subprocess.check_output(['fc-match','-f','%{file}','DejaVu Sans'],text=True).strip()
  self.assertTrue(Path(font).is_file())
  with fitz.open() as a:
   p=a.new_page();p.insert_font(fontname='dv',fontfile=font);p.insert_text((50,80),'Türkçe ölçüm: ÇĞİÖŞÜ 123',fontname='dv',fontsize=15);raw=a.tobytes()
  data=convert('word-positioned',raw,{})[0];self.assertIn('Türkçe ölçüm: ÇĞİÖŞÜ 123',Document(io.BytesIO(data)).paragraphs[0].text)
