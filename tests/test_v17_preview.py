import tempfile,threading,functools,sys,unittest,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'release'))
from preview_server import PreviewHandler,build
class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();root=Path(cls.tmp.name)/'static';build(root);cls.s=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(PreviewHandler,directory=root));cls.thread=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.thread.start();cls.url=f'http://127.0.0.1:{cls.s.server_port}/'
    @classmethod
    def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.thread.join();cls.tmp.cleanup()
    def test_headers(self):
        with urllib.request.urlopen(self.url) as r:
            self.assertIn(b'NovaTools',r.read());self.assertIn("connect-src 'none'",r.headers['Content-Security-Policy']);self.assertIn('noindex',r.headers['X-Robots-Tag']);self.assertEqual(r.headers['X-Frame-Options'],'DENY')
    def test_no_server_source(self):
        for path in ('server.py','requirements.txt','.git/config','%2e%2e/secret','convert-office.html'):
            with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(self.url+path)
            self.assertEqual(e.exception.code,404)
    def test_cross_host(self):
        with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(urllib.request.Request(self.url,headers={'Host':'evil.example'}))
        self.assertEqual(e.exception.code,403)
    def test_post_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(urllib.request.Request(self.url+'jpeg.html',data=b'file'))
        self.assertEqual(e.exception.code,405)
