"""125 tools on localhost only. Install existing local engine dependencies first."""
import sys,tempfile,threading,webbrowser,argparse
from pathlib import Path
from http.server import HTTPServer
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from server import Handler
from release.build import build
def main():
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--no-browser',action='store_true');a=p.parse_args()
 with tempfile.TemporaryDirectory(prefix='nova-full-local-') as tmp:
  out=Path(tmp)/'site';build(out,full_local=True)
  class FullHandler(Handler):asset_root=out.resolve()
  with HTTPServer(('127.0.0.1',a.port),FullHandler) as http:
   url=f'http://127.0.0.1:{http.server_port}/index-tr.html';print('LOCAL ONLY:',url,flush=True)
   if not a.no_browser:threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
   try:http.serve_forever()
   except KeyboardInterrupt:pass
if __name__=='__main__':main()
