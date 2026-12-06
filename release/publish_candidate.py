"""Explicitly reviewed STATIC build. Supports ownership verification, not ad serving."""
import argparse,re,os,json
from pathlib import Path
try:
 from .build import build
 from .preflight import audit
except ImportError:
 from build import build
 from preflight import audit

def create(out,domain,operator,contact,*,reviewed=False,search_console=None,adsense=None):
 if not reviewed:raise ValueError('Explicit operator, legal and release review required')
 if search_console and not re.fullmatch(r'[A-Za-z0-9_-]{16,256}',search_console):raise ValueError('Invalid Search Console verification token')
 if adsense and not re.fullmatch(r'ca-pub-[0-9]{16}',adsense):raise ValueError('Invalid AdSense publisher ID')
 out=Path(out);build(out,domain,publish=True,operator=operator,contact=contact)
 # Verification only. Do not load Google scripts or change the offline CSP.
 for name in ('index.html','index-tr.html'):
  f=out/name;s=f.read_text();meta=''
  if search_console:meta+=f'<meta name="google-site-verification" content="{search_console}">'
  if adsense:meta+=f'<meta name="google-adsense-account" content="{adsense}">'
  f.write_text(s.replace('</head>',meta+'</head>',1))
 if adsense:(out/'ads.txt').write_text(f'google.com, {adsense.removeprefix("ca-")}, DIRECT, f08c47fec0942fa0\n')
 report=audit(out,True)
 if not report['ok']:raise RuntimeError(report['errors'])
 return report
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--domain',required=True);p.add_argument('--operator',required=True);p.add_argument('--contact',required=True);p.add_argument('--reviewed',action='store_true');p.add_argument('--search-console');p.add_argument('--adsense');a=p.parse_args();r=create(a.out,a.domain,a.operator,a.contact,reviewed=a.reviewed,search_console=a.search_console,adsense=a.adsense);print(json.dumps({k:v for k,v in r.items() if k!='files_sha256'},ensure_ascii=False,indent=2))
