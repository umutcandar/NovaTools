import base64,io,json,re,threading,tempfile,unittest,urllib.request,urllib.error
from pathlib import Path
from http.server import HTTPServer
from release.build import build
from release.preflight import audit
from server import Handler
from pypdf import PdfReader
import fitz
class FullLocalTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)/'site';cls.cards=build(cls.root,full_local=True)
  class LocalHandler(Handler):asset_root=cls.root.resolve()
  cls.s=HTTPServer(('127.0.0.1',0),LocalHandler);cls.th=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.th.start();cls.url=f'http://127.0.0.1:{cls.s.server_port}/'
 @classmethod
 def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.th.join();cls.tmp.cleanup()
 def test_catalog(self):
  self.assertEqual(len(self.cards),125);self.assertEqual(len(list(self.root.glob('*.html'))),1264);self.assertTrue(audit(self.root)['ok'])
  for lang in ('en','tr','de','fr','es','pt','it','ar','ru','hi'):
   name='index.html' if lang=='en' else 'index-'+lang+'.html'
   with urllib.request.urlopen(self.url+name) as r:self.assertEqual(r.read().count(b'data-category='),125);self.assertIn('noindex',r.headers['X-Robots-Tag'])
 def test_local_tools_note_removed(self):
  self.assertNotIn('local-tools-note',(self.root/'index.html').read_text());self.assertNotIn('local-tools-note',(self.root/'index-tr.html').read_text());self.assertIn('rel="icon"',(self.root/'pdf-word.html').read_text())
  s=(self.root/'index-tr.html').read_text();hrefs=re.findall(r'href="([a-z0-9-]+)(?:\.[a-z]{2})?\.html" data-category',s);self.assertEqual(hrefs[:4],['pdf-word','convert-office','pdf-excel','batch-convert']);self.assertIn('data-filter="office"',s);self.assertEqual(s.count('data-category="office"'),4)
 def test_localized_pdf(self):
  with urllib.request.urlopen(self.url+'split.fr.html') as r:self.assertIn('Extraire des pages PDF'.encode(),r.read())
  with fitz.open() as doc:
   for i in range(3):doc.new_page().insert_text((50,50),f'Page {i+1}')
   data=doc.tobytes()
  req=urllib.request.Request(self.url+'pdf-local/split',data=data,headers={'X-Nova-Options':base64.b64encode(json.dumps({'page':2}).encode()).decode()})
  with urllib.request.urlopen(req) as r:pages=PdfReader(io.BytesIO(r.read())).pages;self.assertEqual(len(pages),1);self.assertEqual(pages[0].extract_text().strip(),'Page 2')
 def test_no_public_full(self):
  for kwargs in ({'publish':True},{'domain':'https://example.org'}):
   with self.assertRaises(ValueError):build(Path(self.tmp.name)/'reject',full_local=True,**kwargs)
 def test_security(self):
  for path,code,headers in [('server.py',404,{}),('split.fr.html',403,{'Origin':'https://evil.example'})]:
   with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(urllib.request.Request(self.url+path,headers=headers))
   self.assertEqual(e.exception.code,code)
if __name__=='__main__':unittest.main()
