"""Local static HTTP concurrency smoke test, not a production capacity estimate."""
import concurrent.futures,functools,hashlib,tempfile,threading,unittest,urllib.request,time
from pathlib import Path
from http.server import ThreadingHTTPServer
from release.build import build
from release.preview_server import PreviewHandler
class Quiet(PreviewHandler):
 def log_message(self,*args):pass
class LoadTest(unittest.TestCase):
 def test_concurrent_static_files(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'site';build(p);names=['index.html','index-tr.html','index-ar.html','style.css','app.js','locale-data.js','jpgpdf.html','zip-many.html','contact.html','terms.html'];hashes={n:hashlib.sha256((p/n).read_bytes()).digest() for n in names}
   with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=p)) as server:
    t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{server.server_port}/'
    def req(n):
     with urllib.request.urlopen(base+n,timeout=15) as r:return r.status==200 and hashlib.sha256(r.read()).digest()==hashes[n] and r.headers.get('X-Content-Type-Options')=='nosniff'
    try:
     start=time.monotonic()
     with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:results=list(pool.map(req,names*20))
     self.assertTrue(all(results));print(f'PASS {len(results)} local HTTP responses, 12 concurrent clients, {time.monotonic()-start:.2f}s; integrity verified')
    finally:server.shutdown();t.join()
