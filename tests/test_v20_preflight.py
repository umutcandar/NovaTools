import tempfile,unittest
from pathlib import Path
from release.build import build
from release.preflight import audit
class PreflightSafety(unittest.TestCase):
 def test_script_injection(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'site';build(p);f=p/'index.html';s=f.read_text();f.write_text(s.replace('</body>','<script src="https://example.org/x.js"></script></body>'));self.assertTrue(any('External script' in x for x in audit(p)['errors']))
   f.write_text(s.replace('</body>','<button onclick="alert(1)">Bad</button></body>'));self.assertTrue(any('Inline event handler' in x for x in audit(p)['errors']))
 def test_csp_loosened(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'site';build(p);f=p/'_headers';f.write_text(f.read_text().replace("script-src 'self'", "script-src 'self' https://example.org"));self.assertTrue(any('CSP' in x for x in audit(p)['errors']))
