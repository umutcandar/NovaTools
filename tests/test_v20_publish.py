import tempfile,unittest
from pathlib import Path
from release.publish_candidate import create
from release.build import build
from release.preflight import audit
class PublishTests(unittest.TestCase):
 def test_public_verification_only(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'public';r=create(p,'https://example.org','Test operator','support@example.org',reviewed=True,search_console='test_verification_abcdefghijkl',adsense='ca-pub-1234567890123456');self.assertTrue(r['ok']);self.assertEqual(r['html_pages'],1254);self.assertEqual(r['indexable_pages'],128);self.assertIn('pub-1234567890123456', (p/'ads.txt').read_text());self.assertIn('google-site-verification',(p/'index.html').read_text());self.assertNotIn('googlesyndication',(p/'index.html').read_text());self.assertIn("connect-src 'none'",(p/'_headers').read_text());self.assertIn('support@example.org',(p/'contact.html').read_text());self.assertIn('noindex',(p/'terms.html').read_text())
 def test_review_and_tokens_required(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'reject'
   for kw in ({},{'reviewed':True,'adsense':'fake'},{'reviewed':True,'search_console':'"><script>'}):
    with self.assertRaises(ValueError):create(p,'https://example.org','Test','test@example.org',**kw)
   self.assertFalse(p.exists())
 def test_preview(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'preview';build(p);self.assertTrue(audit(p)['ok']);self.assertFalse((p/'ads.txt').exists());self.assertIn('noindex',(p/'contact.html').read_text());self.assertIn('not configured',(p/'contact.html').read_text());self.assertIn('reset-preferences',(p/'privacy.html').read_text());self.assertTrue((p/'favicon.svg').is_file());self.assertIn('rel="icon"',(p/'index.html').read_text());self.assertIn('rel="icon"',(p/'index-tr.html').read_text());self.assertIn('rel="icon"',(p/'jpeg.html').read_text());self.assertIn('local-tools-note',(p/'index.html').read_text());self.assertIn('PDF to Word',(p/'index.html').read_text());self.assertIn('local-tools-note',(p/'index-tr.html').read_text());landing=(p/'landing.js').read_text();self.assertIn("localStorage.setItem('nova-lang',",landing);self.assertIn('navigator.languages',landing);locale=(p/'locale-ui.js').read_text();self.assertIn('translated-guide',locale);self.assertIn("localStorage.setItem('nova-lang',code)",locale);idx=(p/'index.html').read_text();self.assertIn('href="pdf-word.html" data-category=',idx);self.assertNotIn('<li>PDF to Word',idx);self.assertIn('quick-chip',idx);self.assertIn('quick-actions',(p/'index-tr.html').read_text());self.assertIn('nova-recent-v1',(p/'landing.js').read_text());self.assertIn('nova-recent-v1',(p/'tool-experience.js').read_text());self.assertIn('copy-button',(p/'tool-experience.js').read_text())
