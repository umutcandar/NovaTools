"""Verify actual HTTPS deployments. Use only with a site you own; offline fixtures are not live checks."""
import argparse,json,sys,re,urllib.request,urllib.error
from urllib.parse import urlsplit
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
class Page(HTMLParser):
    def __init__(self):super().__init__();self.robots='';self.links=[];self.sources=[];self.canon=[]
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=='meta' and a.get('name')=='robots':self.robots=a.get('content','')
        if t=='a' and 'data-category' in a:self.links.append(a.get('href'))
        if t=='script':self.sources.append(a.get('src'))
        if t=='link' and a.get('rel')=='canonical':self.canon.append(a.get('href'))
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def check(origin,publish=False,*,transport=None):
    u=urlsplit(origin)
    if u.scheme!='https' or not u.hostname or not re.fullmatch(r'[A-Za-z0-9.-]+',u.netloc) or '.' not in u.hostname or u.path not in ('','/') or u.query or u.fragment:raise ValueError('Enter the HTTPS origin of your own site only.')
    origin=origin.rstrip('/');results=[];opener=urllib.request.build_opener(NoRedirect())
    def get(path):
        if transport:return transport(path)
        with opener.open(urllib.request.Request(origin+'/'+path,headers={'User-Agent':'NovaTools-release-check/19'}),timeout=15) as r:
            if urlsplit(r.url).netloc!=u.netloc or urlsplit(r.url).scheme!='https':raise ValueError('Unexpected redirect')
            raw=r.read(5*1024*1024+1)
            if len(raw)>5*1024*1024:raise ValueError('Unexpected response size')
            return raw,r.headers
    def verify(name,condition):
        results.append({'check':name,'ok':bool(condition)});print(('PASS' if condition else 'FAIL'),name,flush=True)
    def page(path):
        raw,h=get(path);p=Page();p.feed(raw.decode('utf-8'));return p,h
    p,h=page('index.html');verify('124 tool links',len(p.links)==124 and len(set(p.links))==124 and all(re.fullmatch(r'[a-z0-9-]+\.html',x or '') for x in p.links))
    verify('CSP scripts same-origin and outbound requests disabled',"script-src 'self'" in h.get('Content-Security-Policy','') and "connect-src 'none'" in h.get('Content-Security-Policy',''))
    for k,v in [('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer')]:verify(k,h.get(k,'').lower()==v.lower())
    verify('No inline homepage scripts',bool(p.sources) and all(p.sources))
    robots=get('robots.txt')[0].decode()
    if publish:
        verify('Public homepage indexable','noindex' not in h.get('X-Robots-Tag','').lower() and p.robots=='index,follow')
        verify('Public canonical',p.canon==[origin+'/index.html'])
        verify('Robots permits crawling and advertises sitemap','Disallow: /' not in robots and 'Sitemap: '+origin+'/sitemap.xml' in robots)
        root=ET.fromstring(get('sitemap.xml')[0]);ns='{http://www.sitemaps.org/schemas/sitemap/0.9}';urls=[n.text for n in root.iter(ns+'loc')]
        expected={origin+'/'+n for n in p.links+['index.html','index-tr.html','privacy.html','about.html']}
        verify('Sitemap exactly matches reviewed pages',len(urls)==len(expected) and set(urls)==expected)
    else:
        verify('Preview noindex headers and metadata','noindex' in h.get('X-Robots-Tag','').lower() and 'noindex' in p.robots)
        verify('Robots denies crawling','Disallow: /' in robots)
    for path in ('jpeg.html','zip-many.html','qr.html','index-tr.html','privacy.html'):
        pg,headers=page(path)
        verify(path+' index state',pg.robots==('index,follow' if publish else 'noindex,nofollow') and ('noindex' not in headers.get('X-Robots-Tag','').lower())==publish)
    for path in ('index-ar.html','jpeg.fr.html'):
        pg,_=page(path);verify(path+' translation remains noindex','noindex' in pg.robots)
    for path in ('batch-image.js','policy-ui.js','locale-data.js'):
        raw,_=get(path);verify(path,bool(raw))
    for path in ('server.py','requirements.txt','.git/config','release/build.py'):
        try:get(path)
        except urllib.error.HTTPError as ex:verify('Private source not served: '+path,ex.code in (403,404))
        else:verify('Private source not served: '+path,False)
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('origin');p.add_argument('--publish',action='store_true');p.add_argument('--report');a=p.parse_args();r=check(a.origin,a.publish)
    if a.report:
        from pathlib import Path
        Path(a.report).write_text(json.dumps({'mode':'public' if a.publish else 'preview','live_https':True,'results':r},indent=2)+'\n')
    sys.exit(not all(x['ok'] for x in r))
