"""Local preview for generated static files, with the production-preview response headers."""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit,unquote
import argparse,tempfile,threading,webbrowser,functools
try:
    from .build import build
    from .preflight import audit
except ImportError:
    from build import build
    from preflight import audit
class PreviewHandler(SimpleHTTPRequestHandler):
    def __init__(self,*args,directory,**kwargs):
        self.root=Path(directory).resolve();self.headers_config={}
        for line in (self.root/'_headers').read_text().splitlines():
            if line.startswith('  ') and ': ' in line:
                k,v=line.strip().split(': ',1);self.headers_config[k]=v
        super().__init__(*args,directory=str(self.root),**kwargs)
    def end_headers(self):
        for k,v in self.headers_config.items():self.send_header(k,v)
        self.send_header('Cache-Control','no-store');super().end_headers()
    def send_head(self):
        if self.headers.get('Host') not in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}:
            self.send_error(403);return None
        name=unquote(urlsplit(self.path).path).lstrip('/') or 'index.html'
        p=self.root/name
        if '/' in name or '\\' in name or name.startswith('.') or not p.is_file() or p.resolve().parent!=self.root:
            self.send_error(404);return None
        return super().send_head()
    def list_directory(self,path):self.send_error(404);return None
    def do_POST(self):self.send_error(405)
def serve(port=0,open_browser=True):
    with tempfile.TemporaryDirectory(prefix='novatools-') as d:
        root=Path(d)/'site';build(root);report=audit(root)
        if not report['ok']:raise SystemExit(report['errors'])
        with ThreadingHTTPServer(('127.0.0.1',port),functools.partial(PreviewHandler,directory=root)) as s:
            url=f'http://127.0.0.1:{s.server_port}/index-tr.html';print('\nNovaTools:',url,'\nStop: Ctrl+C',flush=True)
            if open_browser:threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
            try:s.serve_forever()
            except KeyboardInterrupt:pass
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=0);p.add_argument('--no-browser',action='store_true');a=p.parse_args();serve(a.port,not a.no_browser)
