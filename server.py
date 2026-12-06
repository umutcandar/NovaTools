"""Local preview only. Do not expose to public networks."""
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit,parse_qs,quote
import tempfile, mimetypes, base64, json, socket, subprocess, sys, os, signal
import office_engine, media_engine, extra_engine, advanced_engine, pdf_local, heif_engine
ROOT=Path(__file__).resolve().parent
class Handler(BaseHTTPRequestHandler):
    asset_root=ROOT
    def log_request(self,code="-",size="-"):
        self.log_message("%s %s %s", self.command, urlsplit(self.path).path, code)
    def setup(self):
        super().setup(); self.connection.settimeout(15)
    def local_request(self):
        hosts={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
        host=self.headers.get('Host','')
        return host in hosts and self.headers.get('Origin') in (None,'http://'+host) and self.headers.get('Sec-Fetch-Site') not in ('cross-site','same-site')
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY'); self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()'); self.send_header('X-Robots-Tag','noindex, nofollow'); self.send_header('Cache-Control','no-store'); super().end_headers()
    def do_GET(self):
        if not self.local_request(): return self.send_error(403)
        name=urlsplit(self.path).path.lstrip('/') or 'index.html'
        p=self.asset_root/name
        if '/' in name or '\\' in name or name.startswith('.') or (p.suffix not in {'.html','.css','.js','.svg'} and name not in ('robots.txt','THIRD-PARTY.txt')) or not p.is_file() or p.resolve().parent!=self.asset_root: return self.send_error(404)
        data=p.read_bytes(); self.send_response(200); self.send_header('Content-Type',mimetypes.guess_type(name)[0] or 'application/octet-stream'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        u=urlsplit(self.path)
        if not self.local_request(): return self.send_error(403)
        if self.headers.get('Transfer-Encoding'): return self.send_error(400)
        if u.path.startswith('/document-studio/'): return self.studio(u.path.removeprefix('/document-studio/'))
        if u.path.startswith('/v11/'): return self.advanced(u.path.removeprefix('/v11/'))
        if u.path.startswith('/pdf-local/'): return self.pdf_local(u.path.removeprefix('/pdf-local/'))
        if u.path!='/convert': return self.send_error(404)
        try:
            q=parse_qs(u.query); src=q['src'][0]; dst=q['dst'][0]; n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=25*1024*1024: return self.send_error(413)
            office={'.docx','.xlsx','.pptx','.odt','.ods','.odp'}
            if not ((src in office and dst=='.pdf') or (src in media_engine.INPUTS and dst in media_engine.FORMATS) or extra_engine.supports(src,dst) or (src in heif_engine.INPUTS and dst=='.jpg')): return self.send_error(400)
            with tempfile.TemporaryDirectory() as d:
                a=Path(d)/('input'+src); b=Path(d)/('output'+dst); raw=self.rfile.read(n)
                if len(raw)!=n: return self.send_error(400)
                a.write_bytes(raw)
                name="converted"+dst
                if src in heif_engine.INPUTS and dst=='.jpg':
                    heif_engine.convert(a,b)
                elif extra_engine.supports(src,dst):
                    name=extra_engine.convert(a,b,q.get("name",[None])[0],q.get("ocr_lang",["tur+eng"])[0]) or name
                else:
                    (office_engine if dst==".pdf" else media_engine).convert(a,b)
                if b.stat().st_size>50*1024*1024: return self.send_error(413)
                data=b.read_bytes()
            self.send_response(200); self.send_header('Content-Type','application/octet-stream'); self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(name,safe="")); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
        except Exception: self.send_error(422,'Conversion failed')
    def studio(self, action):
        from document_studio import ACTIONS, LIMIT, OUT
        try:
            if action not in ACTIONS: return self.send_error(404)
            if len(self.headers.get_all('Content-Length',[]))!=1 or len(self.headers.get_all('X-Nova-Options',[]))>1:return self.send_error(400)
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=LIMIT:return self.send_error(413)
            encoded=self.headers.get('X-Nova-Options','e30=')
            if len(encoded)>4096:return self.send_error(400)
            options=json.loads(base64.b64decode(encoded,validate=True))
            if not isinstance(options,dict):return self.send_error(400)
            raw=self.rfile.read(n)
            if len(raw)!=n:return self.send_error(400)
            with tempfile.TemporaryDirectory(prefix='nova-studio-') as tmp:
                d=Path(tmp);a=d/'input';o=d/'options';b=d/'output';m=d/'metadata';a.write_bytes(raw);o.write_text(json.dumps(options))
                # Keep worker state and temporary files scoped to the request. No inherited API tokens.
                home=d/'home';home.mkdir();scratch=d/'scratch';scratch.mkdir()
                env={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','LC_CTYPE','TESSDATA_PREFIX','FONTCONFIG_PATH','FONTCONFIG_FILE','SYSTEMROOT')}
                env.update(HOME=str(home),TMPDIR=str(scratch),XDG_CONFIG_HOME=str(home/'config'),XDG_CACHE_HOME=str(home/'cache'),OMP_THREAD_LIMIT='2',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
                proc=subprocess.Popen([sys.executable,str(ROOT/'studio_worker.py'),action,str(a),str(o),str(b),str(m)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,cwd=d,env=env)
                try:rc=proc.wait(timeout=120)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait();return self.send_error(422,'Document processing timed out')
                if rc:return self.send_error(422,'Document operation failed: check format, options and limits')
                from worker_guard import validated_result
                data,name,mime=validated_result(b,m,OUT)
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(name,safe=''));self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError,socket.timeout):return
        except Exception:self.send_error(422,'Document operation failed')
    def pdf_local(self, action):
        try:
            if action not in pdf_local.ACTIONS: return self.send_error(404)
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=(36*1024*1024 if action=='merge' else pdf_local.LIMIT): return self.send_error(413)
            encoded=self.headers.get('X-Nova-Options','e30=')
            if len(encoded)>4096:return self.send_error(400)
            opts=json.loads(base64.b64decode(encoded,validate=True))
            if not isinstance(opts,dict):return self.send_error(400)
            raw=self.rfile.read(n)
            if len(raw)!=n:return self.send_error(400)
            data,name,mime=pdf_local.convert(action,raw,opts)
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(name,safe=''));self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError,socket.timeout):return
        except Exception:self.send_error(422,'PDF conversion failed: check format, password or limits')
    def advanced(self, action):
        try:
            n=int(self.headers.get('Content-Length','0'))
            max_input=36*1024*1024 if action in ('zip-many','batch-convert') else advanced_engine.LIMIT
            if not 0<n<=max_input: return self.send_error(413)
            encoded=self.headers.get('X-Nova-Options','e30=')
            if len(encoded)>4096: return self.send_error(400)
            options=json.loads(base64.b64decode(encoded,validate=True))
            if not isinstance(options,dict): return self.send_error(400)
            raw=self.rfile.read(n)
            if len(raw)!=n: return self.send_error(400)
            data,name,mime=advanced_engine.convert(action,raw,options)
            self.send_response(200); self.send_header('Content-Type',mime); self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(name,safe='')); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError,socket.timeout): return
        except Exception: self.send_error(422,'Conversion failed: check input, password, format or limits')
if __name__=='__main__': HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
