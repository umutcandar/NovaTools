"""Offline fixture tests for the live checker; no external network traffic."""
import tempfile,unittest,urllib.error,contextlib,io
from pathlib import Path
from release.build import build
from release.live_check import check
class LiveCheckTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();base=Path(cls.tmp.name);cls.preview=base/'preview';cls.public=base/'public';build(cls.preview);build(cls.public,'https://example.org',publish=True,operator='TEST OPERATOR',contact='test@example.org')
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def transport(self,root,override=None):
  h=dict(line.strip().split(': ',1) for line in (root/'_headers').read_text().splitlines() if ': ' in line)
  def get(path):
   if override and path in override:return override[path]
   f=root/path
   if not f.is_file():raise urllib.error.HTTPError('https://example.org/'+path,404,'Missing',None,None)
   return f.read_bytes(),h
  return get
 def run_check(self,root,publish=False,override=None):
  with contextlib.redirect_stdout(io.StringIO()):return check('https://example.org',publish,transport=self.transport(root,override))
 def test_preview(self):self.assertTrue(all(x['ok'] for x in self.run_check(self.preview)))
 def test_public(self):self.assertTrue(all(x['ok'] for x in self.run_check(self.public,True)))
 def test_preview_not_public(self):
  # public mode expects a sitemap; preview transport deliberately has none
  with self.assertRaises(urllib.error.HTTPError):self.run_check(self.preview,True)
 def test_leaked_source_detected(self):self.assertFalse(all(x['ok'] for x in self.run_check(self.preview,override={'server.py':(b'private',{})})))
 def test_bad_sitemap(self):self.assertFalse(all(x['ok'] for x in self.run_check(self.public,True,{'sitemap.xml':(b'<urlset/>',{})})))
 def test_invalid_origin(self):
  for url in ['http://example.org','https://user@example.org','https://example.org/path','https://example.org:443','https://example.org/?x=1']:
   with self.assertRaises(ValueError):check(url)
