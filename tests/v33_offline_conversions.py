"""Validate the generated downloads and verify conversion traffic stays local."""
from functools import partial
from http.server import ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Thread
from urllib.parse import urlsplit
from zipfile import ZipFile

import fitz
from PIL import Image, ImageDraw, ImageFont
from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from release_check import build
from preview_server import PreviewHandler


def sample_media(directory):
    video = directory / 'sample.webm'
    sound = directory / 'sample.wav'
    heic = directory / 'sample.heic'
    for args in (
        ['-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.5', str(sound)],
        [
            '-f', 'lavfi', '-i', 'testsrc2=size=96x64:rate=12:duration=0.5',
            '-i', str(sound), '-c:v', 'libvpx', '-c:a', 'libopus', '-shortest', str(video),
        ],
    ):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', *args], check=True, capture_output=True)
    png = directory / 'heic-source.png'
    Image.new('RGB', (96, 64), 'red').save(png)
    subprocess.run(['heif-enc', '-o', str(heic), str(png)], check=True, capture_output=True)
    return video, sound, heic


def run(browser, site, fixtures):
    source = BytesIO()
    pdf = Canvas(source, pagesize=(240, 320))
    photo = fixtures / 'photo.png'
    Image.new('RGB', (64, 48), '#de2010').save(photo)
    pdf.drawImage(str(photo), 30, 200)
    pdf.drawString(30, 160, 'NovaTools sample text')
    pdf.showPage()
    pdf.drawString(30, 160, 'Page 2')
    pdf.save()
    original = {'name': 'sample.pdf', 'mimeType': 'application/pdf', 'buffer': source.getvalue()}
    video, sound, heic = sample_media(fixtures)

    ocr = fixtures / 'ocr.png'
    image = Image.new('RGB', (740, 210), 'white')
    face = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 58)
    ImageDraw.Draw(image).text((40, 60), 'Türkçe NovaTools 123', font=face, fill='black')
    image.save(ocr)

    with ThreadingHTTPServer(('127.0.0.1', 0), partial(PreviewHandler, directory=site)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        origin = f'http://127.0.0.1:{server.server_port}'
        context = browser.new_context()
        requests = []
        context.on('request', lambda request: requests.append((request.method, urlsplit(request.url))))
        page = context.new_page()
        page.on('pageerror', lambda error: print('Page error', error, flush=True))
        page.on('console', lambda msg: print('Browser error', msg.text[:350], flush=True) if msg.type == 'error' else None)
        try:
            def download(action, file, setting=None):
                print('Checking', action, flush=True)
                response = page.goto(f'{origin}/{action}.tr.html')
                assert "connect-src 'none'" in response.headers['content-security-policy']
                page.locator('#pdf-file').set_input_files(file)
                if setting and action in {'ocr', 'batch-convert'}:
                    page.locator('#pdf-setting').select_option(setting)
                elif setting:
                    page.locator('#pdf-setting').fill(setting)
                page.locator('#pdf-run').click()
                link = page.locator('#pdf-download')
                expect(page.locator('#pdf-run')).to_be_enabled(timeout=22_000)
                assert link.is_visible(), page.locator('#pdf-status').inner_text()
                with page.expect_download() as event:
                    link.click()
                return event.value.path()

            watermarked = PdfReader(download('pdf-watermark', original, 'ÖRNEK İŞLEM'))
            assert len(watermarked.pages) == 2 and len(watermarked.pages[1].images) == 1
            assert 'NovaTools sample text' in watermarked.pages[0].extract_text()

            with ZipFile(download('pdf-images', original)) as archive:
                assert len(archive.namelist()) == 1
                with Image.open(BytesIO(archive.read(archive.namelist()[0]))) as output:
                    assert output.size == (64, 48) and output.convert('RGB').getpixel((5, 5)) == (222, 32, 16)

            encrypted_path = download('pdf-encrypt', original, 'Türkçe=:1234')
            with fitz.open(encrypted_path) as encrypted:
                assert encrypted.is_encrypted and encrypted.needs_pass
                assert b'/AESV3' in encrypted_path.read_bytes()
                assert encrypted.authenticate('wrong') == 0 and encrypted.authenticate('Türkçe=:1234')
            locked = {**original, 'buffer': encrypted_path.read_bytes()}
            result = PdfReader(download('pdf-unlock', locked, 'Türkçe=:1234'))
            assert not result.is_encrypted and result.pages[1].extract_text().strip() == 'Page 2'
            page.goto(f'{origin}/pdf-unlock.tr.html')
            page.locator('#pdf-file').set_input_files(locked)
            page.locator('#pdf-setting').fill('wrong-password')
            page.locator('#pdf-run').click()
            expect(page.locator('#pdf-status')).to_have_text('PDF parolası yanlış veya gerekli.')
            expect(page.locator('#pdf-download')).to_be_hidden()

            table_pdf = BytesIO()
            table = Canvas(table_pdf, pagesize=(500, 400))
            for row, (label, value) in enumerate([('Item', 'Qty'), ('Pump', '3'), ('Valve', '=1+2')]):
                table.drawString(40, 330 - 25 * row, label)
                table.drawString(290, 330 - 25 * row, value)
            table.save()
            workbook = load_workbook(BytesIO(download('pdf-excel', {**original, 'buffer': table_pdf.getvalue()}).read_bytes()))
            sheet = workbook.active
            assert list(sheet.values) == [('Item', 'Qty'), ('Pump', '3'), ('Valve', '=1+2')]
            assert sheet['B3'].data_type == 's'

            with Image.open(download('heic', heic)) as output:
                assert output.format == 'JPEG' and output.size == (96, 64)
                assert output.getpixel((20, 20))[0] > 230
            assert 'Türkçe NovaTools 123' in download('ocr', ocr, 'tur+eng').read_text()

            for kind, source_file, formats, codecs in (
                ('mp3', sound, 'mp3', {'mp3'}),
                ('flac', sound, 'flac', {'flac'}),
                ('ogg', sound, 'ogg', {'opus'}),
                ('webm', video, 'matroska,webm', {'vp9', 'opus'}),
                ('mp4', video, 'mov,mp4,m4a,3gp,3g2,mj2', {'h264', 'aac'}),
            ):
                path = download('convert-' + kind, source_file)
                result = json.loads(subprocess.check_output([
                    'ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path),
                ]))
                assert result['format']['format_name'] == formats
                assert {stream['codec_name'] for stream in result['streams']} == codecs
                assert float(result['format']['duration']) > 0.4
            with ZipFile(download('batch-convert', [sound, video], 'wav')) as archive:
                assert archive.namelist() == ['1-sample.wav', '2-sample.wav']
                assert all(archive.read(name).startswith(b'RIFF') for name in archive.namelist())
            assert all(method == 'GET' and (url.scheme, url.netloc) == ('http', f'127.0.0.1:{server.server_port}')
                       for method, url in requests), requests
        finally:
            context.close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        root = Path(temp)
        site = root / 'site'
        build(site)
        browser = playwright.chromium.launch(executable_path=os.environ.get('NOVA_CHROMIUM'))
        try:
            run(browser, site, root)
        finally:
            browser.close()
    print('PASS offline conversion downloads and outbound network check', flush=True)
