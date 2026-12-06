"""Validate preview catalog without creating an indexable public deployment."""
from html.parser import HTMLParser
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
class Parse(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.meta={};self.title='';self.in_title=False
 def handle_starttag(self,tag,attrs):
  d=dict(attrs)
  if tag=='a' and 'data-search' in d:self.links.append(d['href'])
  if tag=='meta' and 'name' in d:self.meta[d['name']]=d.get('content','')
  if tag=='title':self.in_title=True
 def handle_endtag(self,tag):
  if tag=='title':self.in_title=False
 def handle_data(self,data):
  if self.in_title:self.title+=data
p=Parse();p.feed((ROOT/'index.html').read_text());pages={x.name for x in ROOT.glob('*.html')};assert len(p.links)==125 and len(set(p.links))==125;assert set(p.links)==pages-{'index.html','privacy.html','about.html'}
titles=[];descriptions=[]
for name in sorted(p.links):
 q=Parse();q.feed((ROOT/name).read_text());assert q.title and q.meta.get('description'),name;assert 'noindex' in q.meta.get('robots',''),name;titles.append(q.title);descriptions.append(q.meta['description'])
assert len(set(titles))==125
assert 'Disallow: /' in (ROOT/'robots.txt').read_text()
print(f'{len(p.links)} unique directory entries; 128 HTML files; 125 unique titles; 125 descriptions; noindex retained.')
print(f'{len(set(descriptions))} distinct descriptions. Preview metadata is not a search ranking guarantee.')
