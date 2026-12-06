"""Extend a generated site with existing development-only engines. Never used by public builds."""
from pathlib import Path
import html,re,shutil,json
ROOT=Path(__file__).resolve().parents[1]
def add_local(out,cards,all_cards):
 out=Path(out);known={c['id'] for c in cards};extra=[dict(c,category='utility',local_only=True) for c in all_cards if c['id'] not in known];assert len(extra)==27
 # Full legacy app includes development-only PDF and HEIC; static build never receives this replacement.
 shutil.copyfile(ROOT/'page-organizer.js',out/'page-organizer.js');shutil.copyfile(ROOT/'document-studio-ui.js',out/'document-studio-ui.js');shutil.copyfile(ROOT/'app.js',out/'app.js');shutil.copyfile(ROOT/'v11-ui.js',out/'v11-ui.js')
 for c in extra:
  key=c['id'];s=(ROOT/(key+'.html')).read_text()
  # Normalize older documents with omitted head/body tags, and move inline scripts to distinct local files.
  if '<head>' not in s:s=re.sub(r'(<html[^>]*>)(.*?)(<header)',r'\1<head>\2</head><body>\3',s,count=1,flags=re.S)
  if '</body>' not in s:s=s.replace('</html>','</body></html>')
  def external(m):
   n=f'local-engine-{key}.js';(out/n).write_text(m[1]);return f'<script src="{n}"></script>'
  s=re.sub(r'<script>(.*?)</script>',external,s,flags=re.S)
  if c['section']==0:
   s=s.replace('<body data-tool=', '<body class="legacy-tool" data-tool=');s=re.sub(r'<nav aria-label="All tools">.*?</nav>','',s,flags=re.S)
  if key=='convert-office':s=s.replace('<script src="document-studio-ui.js"', '<script src="local-files.js" defer></script><script src="document-studio-ui.js"')
  (out/(key+'.html')).write_text(s)
 langs=json.loads((ROOT/'release/i18n.json').read_text());esc=html.escape
 for lang,t in langs.items():
  f=out/('index.html' if lang=='en' else f'index-{lang}.html');s=f.read_text()
  office_ids=['pdf-word','convert-office','pdf-excel','batch-convert'];office=sorted((c for c in extra if c['id'] in office_ids),key=lambda c:office_ids.index(c['id']));rest=[c for c in extra if c['id'] not in office_ids]
  def tile(c,cat):return f'<a href="{c["id"]}.html" data-category="{cat}" data-search="{esc(c["search"],quote=True)}"><span class="category-tag">{esc(t[8] if cat=="utility" else "Office")}</span><strong>{esc(c["en"])}</strong><small>{esc(c["tr"])}</small></a>'
  tiles=''.join(tile(c,'utility') for c in rest);office_tiles=''.join(tile(c,'office') for c in office)
  s=(s.replace('</div></section><section class="local-tools-note">',tiles+'</div></section><section class="local-tools-note">',1) if '<section class="local-tools-note">' in s else s.replace('</div></section></main>',tiles+'</div></section></main>',1)).replace('id="match-count">98','id="match-count">125')
  s=s.replace('<div class="release-grid">','<div class="release-grid">'+office_tiles,1).replace('<button type="button" data-filter="favorites"','<button type="button" data-filter="office" aria-pressed="false">Office</button><button type="button" data-filter="favorites"',1)
  s=s.replace(esc(t[2]),'Local development only. Not a public service.')
  s=re.sub(r'<section class="local-tools-note">.*?</section>','',s,count=1)
  f.write_text(s)
 # Keep original server video-to-WAV capability in full development mode.
 wav=out/'convert-wav.html';source=(ROOT/'convert-wav.html').read_text();script=re.search(r'<script>(.*?)</script>',source,re.S)[1];(out/'local-engine-wav-server.js').write_text(script)
 wav.write_text(wav.read_text().replace('</main>','<section class="tool-guide"><h2>Local server video/audio to WAV</h2><p>Local development only. Not a public service. Maximum 25 MiB and 120 seconds.</p><input id="file" type="file" accept=".mp4,.mov,.avi,.webm,.mkv,.mp3,.wav,.flac,.ogg,.m4a,.aac"><button id="go">Convert</button><p id="status" role="status"></p></section></main>',1).replace('</body>','<script src="local-engine-wav-server.js" defer></script></body>',1))
 # Policy copy must not imply server tools run in browser.
 for name in ('about.html','privacy.html'):
  f=out/name;s=f.read_text();start=s.index('<h1>');end=s.index('</section>',start);s=s[:start]+('<h1>Local development / Yerel geliştirme</h1><p>This localhost-only preview includes 98 browser tools and 27 experimental tools. Some tools send files to the conversion server running on your own computer. HEIC requires the local libheif decoder. Do not publish this service.</p><p>Bu yerel önizleme 98 tarayıcı aracı ve 27 deneysel araç içerir. Bazı araçlar dosyaları kendi bilgisayarınızdaki dönüşüm sunucusuna gönderir. HEIC yerel libheif çözücüsünü gerektirir. Bu hizmeti internete açmayın.</p>')+s[end:];f.write_text(s)
 return cards+extra
