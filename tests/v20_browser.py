"""Browser checks use isolated documents. No live HTTPS or external network."""
import os,tempfile,sys
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
from docx import Document
import fitz
from PIL import Image
from playwright.sync_api import expect, sync_playwright
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject
from reportlab.pdfgen.canvas import Canvas
from release_check import mount,build
from localize import LANGS,EXTRA,read_table
from preflight import audit
from preview_server import PreviewHandler


def verify_browser_pdfs(browser, root):
    def fixture(name, widths, *, rotate_first=False, encrypted=False):
        writer = PdfWriter()
        for width in widths:
            writer.add_blank_page(width=width, height=400)
        if rotate_first:
            writer.pages[0].rotate(90)
        if encrypted:
            writer.encrypt('sample-password')
        file = BytesIO()
        writer.write(file)
        return {'name': name, 'mimeType': 'application/pdf', 'buffer': file.getvalue()}

    first = fixture('first.pdf', (200, 210), rotate_first=True)
    second = fixture('second.pdf', (300,))
    metadata_source = BytesIO()
    metadata_writer = PdfWriter(BytesIO(first['buffer']))
    metadata_writer.add_metadata({'/Title': 'Private test title', '/Author': 'Private test author'})
    xmp = DecodedStreamObject()
    xmp.set_data(b'<metadata>private test xmp</metadata>')
    metadata_writer.root_object[NameObject('/Metadata')] = metadata_writer._add_object(xmp)
    metadata_writer.write(metadata_source)
    metadata_file = {**first, 'buffer': metadata_source.getvalue()}
    text_source = BytesIO()
    sample = Canvas(text_source, pagesize=(200, 400))
    sample.setFillColorRGB(1, 0, 0)
    sample.rect(15, 300, 85, 40, fill=1, stroke=0)
    sample.setFillColorRGB(0, 0, 0)
    sample.drawString(15, 275, 'Ölçüm & <test>')
    sample.drawString(15, 250, 'First page')
    sample.showPage()
    sample.drawString(15, 275, 'Second page')
    sample.save()
    text_file = {'name': 'text.pdf', 'mimeType': 'application/pdf', 'buffer': text_source.getvalue()}
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(PreviewHandler, directory=root)) as server:
        server_thread = Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        context = browser.new_context(viewport={'width': 390, 'height': 844})
        requests = []
        context.on('request', lambda request: requests.append((request.method, urlsplit(request.url))))
        origin = f'http://127.0.0.1:{server.server_port}'
        try:
            page = context.new_page()
            for action, files, setting, expected in (
                ('merge', [first, second], None, [(200, 90), (210, 0), (300, 0)]),
                ('split', first, '2', [(210, 0)]),
                ('rotate', first, '90', [(200, 180), (210, 90)]),
                ('delete', first, '1', [(210, 0)]),
                ('reverse', first, None, [(210, 0), (200, 90)]),
            ):
                response = page.goto(f'{origin}/{action}.tr.html')
                assert "connect-src 'none'" in response.headers['content-security-policy']
                page.locator('#pdf-file').set_input_files(files)
                if action == 'split':
                    page.get_by_label('Sayfa numarası').fill(setting)
                if action == 'rotate':
                    page.get_by_label('Döndürme açısı').select_option(setting)
                if action == 'delete':
                    page.get_by_label('Silinecek sayfalar').fill(setting)
                page.get_by_role('button', name='İşle', exact=True).click()
                link = page.get_by_role('link', name='PDF indir')
                expect(link).to_be_visible()
                with page.expect_download() as download:
                    link.click()
                pages = PdfReader(download.value.path()).pages
                assert [(int(p.mediabox.width), p.rotation) for p in pages] == expected
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

            for action in ('pdf-word', 'pdftext', 'pdf-text-server', 'pdfjpg', 'pdfpng', 'pdfcompress'):
                page.goto(f'{origin}/{action}.tr.html')
                page.locator('#pdf-file').set_input_files(text_file)
                page.locator('#pdf-run').click()
                link = page.locator('#pdf-download')
                expect(link).to_be_visible(timeout=15_000)
                with page.expect_download() as download:
                    link.click()
                path = download.value.path()
                if action == 'pdf-word':
                    result = Document(path)
                    assert download.value.suggested_filename.endswith('.docx')
                    assert [p.text.strip() for p in result.paragraphs if p.text.strip()] == [
                        'Ölçüm & <test>', 'First page', 'Second page',
                    ]
                    assert 'w:type="page"' in result.element.xml
                elif action in ('pdftext', 'pdf-text-server'):
                    result = path.read_text()
                    assert 'Ölçüm & <test>' in result and 'Second page' in result
                    assert ('\f' in result) == (action == 'pdf-text-server')
                elif action in ('pdfjpg', 'pdfpng'):
                    with Image.open(path) as result:
                        assert result.size == (300, 600)
                        red, green, blue = result.convert('RGB').getpixel((60, 120))
                        assert red >= 240 and max(green, blue) < 20
                else:
                    pages = PdfReader(path).pages
                    assert [int(p.mediabox.width) for p in pages] == [200, 200]
                    assert len(pages[0].images) == 1
            page.goto(f'{origin}/pdf-word.tr.html')
            page.locator('#pdf-file').set_input_files(first)
            page.locator('#pdf-run').click()
            expect(page.locator('#pdf-status')).to_have_text('Bu PDF’de seçilebilir metin bulunamadı.')
            expect(page.locator('#pdf-download')).to_be_hidden()

            for action, source in (('pdf-number', first), ('pdf-metadata', metadata_file)):
                page.goto(f'{origin}/{action}.tr.html')
                page.locator('#pdf-file').set_input_files(source)
                page.locator('#pdf-run').click()
                link = page.locator('#pdf-download')
                expect(link).to_be_visible()
                with page.expect_download() as download:
                    link.click()
                path = download.value.path()
                if action == 'pdf-number':
                    with fitz.open(path) as result:
                        for index, document_page in enumerate(result, 1):
                            box, = document_page.search_for(str(index))
                            displayed = box * document_page.rotation_matrix
                            assert abs((displayed.x0 + displayed.x1) / 2 - document_page.rect.width / 2) < 2
                            assert displayed.y1 > document_page.rect.height - 20
                else:
                    result = PdfReader(path)
                    assert not result.metadata and '/Metadata' not in result.root_object
                    assert b'private test xmp' not in path.read_bytes()
                    assert len(result.pages) == 2 and result.pages[0].rotation == 90

            page.goto(f'{origin}/split.tr.html')
            page.locator('#pdf-file').set_input_files(first)
            page.locator('#pdf-setting').fill('3')
            page.locator('#pdf-run').click()
            expect(page.locator('#pdf-status')).to_have_text('Bu PDF’de seçilen sayfa yok.')
            expect(page.locator('#pdf-download')).to_be_hidden()
            page.locator('#pdf-setting').fill('1')
            page.locator('#pdf-file').set_input_files(fixture('locked.pdf', (200,), encrypted=True))
            page.locator('#pdf-run').click()
            expect(page.locator('#pdf-status')).to_have_text('PDF işlemi başarısız oldu.')
            expect(page.locator('#pdf-download')).to_be_hidden()
            page.locator('#pdf-file').set_input_files(fixture('too-many-pages.pdf', (200,) * 151))
            page.locator('#pdf-run').click()
            expect(page.locator('#pdf-status')).to_have_text('PDF, 150 sayfa sınırını aşıyor.')
            expect(page.locator('#pdf-download')).to_be_hidden()
            assert all(method == 'GET' and url.netloc == urlsplit(origin).netloc
                       for method, url in requests if url.scheme in ('http', 'https'))
        finally:
            context.close()
            server.shutdown()
            server_thread.join()
    print('PASS browser-only PDF page editing, text, Word, images, compression and limits', flush=True)

def main():
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)/'site';cards=build(root);r=audit(root);assert r['ok'],r['errors'];assert len(cards)==124 and r['html_pages']==1254
  guides=read_table('guide-translations.tsv',EXTRA)
  from html import escape
  for key,rows in guides.items():
   for lang,guide in rows.items():assert f'<p class="translated-guide" lang="{lang}">{escape(guide)}</p>' in (root/f'{key}.{lang}.html').read_text()
  print('PASS',len(guides)*8,'localized guide checks',flush=True)
  with sync_playwright() as p:
   b=p.chromium.launch(**({'executable_path':os.environ['NOVA_CHROMIUM']} if os.environ.get('NOVA_CHROMIUM') else {}))
   for kind in ('terms','contact','privacy'):
    page=b.new_page(viewport={'width':390,'height':844});errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
    page.evaluate("()=>{let s={'nova-theme':'dark','nova-favorites-v1':'[\"20kb\"]','nova-lang':'tr','unrelated':'keep'};Object.defineProperty(window,'localStorage',{value:{getItem:k=>s[k]??null,setItem:(k,v)=>s[k]=String(v),removeItem:k=>delete s[k]}})}")
    mount(page,root,kind+'.html')
    for lang in LANGS:
     page.locator('#policy-language').select_option(lang);assert page.locator('[data-policy-lang]:visible').count()==1;assert page.locator('[data-policy-lang]:visible').get_attribute('data-policy-lang')==lang;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(kind,lang)
     if kind=='privacy':assert page.locator('#reset-preferences').is_visible()
    if kind=='privacy':
     page.locator('#policy-language').select_option('tr');page.locator('#reset-preferences').click();assert page.locator('#reset-status').inner_text()=='Tercihler temizlendi.';assert page.evaluate("localStorage.getItem('nova-favorites-v1')===null && localStorage.getItem('nova-lang')===null && localStorage.getItem('nova-theme')===null && localStorage.getItem('unrelated')==='keep'")
    assert not errs,errs;page.close()
   print('PASS 30 policy locale/mobile checks and scoped preference reset',flush=True)
   for viewport in ({'width':390,'height':844},{'width':768,'height':1124},{'width':1440,'height':900}):
    page=b.new_page(viewport=viewport);errs=[];page.on('pageerror',lambda e:errs.append(str(e)));mount(page,root,'index-tr.html');assert page.locator('.release-grid a:visible').count()==124;page.locator('#search').fill('pdf');assert 0<page.locator('.release-grid a:visible').count()<124;assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errs,errs;page.close()
   print('PASS 3 viewport search/layout checks',flush=True)

   page=b.new_page(locale='tr-TR', viewport={'width':390,'height':844})
   origin='https://nova.example.test'
   def serve_static(route):
    url=urlsplit(route.request.url)
    file=root/(url.path.lstrip('/') or 'index.html')
    if url.netloc=='nova.example.test' and file.parent==root and file.is_file():
     route.fulfill(path=file)
    else:
     route.abort()
   page.route('**/*', serve_static)
   page.goto(origin+'/')
   expect(page).to_have_url(origin+'/index-tr.html')
   expect(page.locator('.quick-chip[href="20kb.tr.html"]')).to_contain_text('Fotoğrafı 20 KB yap')
   page.locator('[data-filter=image]').click()
   page.locator('#search').fill('no-such-tool')
   expect(page.locator('#empty')).to_be_visible()
   reset=page.get_by_role('button', name='Aramayı ve filtreleri sıfırla')
   reset.focus()
   reset.press('Enter')
   expect(page.locator('#search')).to_be_focused()
   expect(page.locator('#search')).to_have_value('')
   expect(page.locator('#empty')).to_be_hidden()
   expect(page.locator('[data-filter=all]')).to_have_attribute('aria-pressed', 'true')
   expect(page.locator('.release-grid a:visible')).to_have_count(124)
   page.locator('[data-filter=image]').click()
   page.locator('#search').fill('20 kb')
   page.locator('.release-grid a[href="20kb.tr.html"]').click()
   expect(page).to_have_url(origin+'/20kb.tr.html#20kb')
   page.go_back()
   expect(page).to_have_url(origin+'/index-tr.html')
   expect(page.locator('#search')).to_have_value('20 kb')
   expect(page.locator('[data-filter=image]')).to_have_attribute('aria-pressed', 'true')
   expect(page.locator('.release-grid a:visible[href="20kb.tr.html"]')).to_be_visible()
   page.locator('#search').fill('no-such-tool')
   reset.click()
   page.reload()
   expect(page.locator('#search')).to_have_value('')
   expect(page.locator('[data-filter=all]')).to_have_attribute('aria-pressed', 'true')
   print('PASS directory search and filter survive Back; reset survives reload',flush=True)
   page.locator('#language').select_option('en')
   expect(page).to_have_url(origin+'/index.html')
   page.goto(origin+'/')
   expect(page.locator('html')).to_have_attribute('lang', 'en')
   expect(page.locator('#language')).to_have_value('en')
   print('PASS translated search reset and persistent English selection in a Turkish browser',flush=True)
   page.close()
   verify_browser_pdfs(b,root)
   b.close()
if __name__=='__main__':main()
