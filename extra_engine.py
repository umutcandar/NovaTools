import subprocess, zipfile, stat, re
from pathlib import Path, PurePosixPath
INPUTS={'.png','.jpg','.jpeg','.tiff','.bmp'}
MAX_OUTPUT=50*1024*1024
OCR_LANGS={"eng","tur","deu","fra","spa","por","ita","ara","rus","hin","tur+eng"}

def supports(src,dst):
    return ((src in INPUTS and dst=='.txt') or (src=='.zip' and dst in {'.txt','.bin'}) or (src=='.pdf' and dst in {'.txt','.docx'}) or (src=='.bin' and dst=='.zip'))

def safe_name(name):
    if not name or len(name)>180 or name in {'.','..'} or re.search(r'[\\/:\x00-\x1f\x7f]',name):
        raise ValueError('Unsafe filename')
    return name

def convert(a,b,original_name=None,ocr_lang="tur+eng"):
    if not supports(a.suffix,b.suffix): raise ValueError('Unsupported')
    if a.suffix in INPUTS:
        if ocr_lang not in OCR_LANGS: raise ValueError('Unsupported OCR language')
        from PIL import Image
        with Image.open(a) as im:
            if im.width*im.height>30_000_000: raise ValueError('Image too large')
        subprocess.run(['tesseract',str(a),str(b.with_suffix('')),'-l',ocr_lang,'--psm','11','--dpi','300'],check=True,timeout=45,capture_output=True)
    elif a.suffix=='.pdf':
        text=b if b.suffix=='.txt' else b.with_suffix('.txt')
        subprocess.run(['pdftotext','-layout','-enc','UTF-8',str(a),str(text)],check=True,timeout=45,capture_output=True)
        if text.stat().st_size>MAX_OUTPUT: raise ValueError('Text too large')
        if b.suffix=='.docx':
            from docx import Document
            data=text.read_text(encoding='utf-8')
            if not data.strip(): raise ValueError('No selectable text; scanned PDF needs OCR')
            doc=Document()
            for i,page in enumerate(data.rstrip('\f').split('\f')):
                if i: doc.add_page_break()
                for line in page.splitlines():
                    doc.add_paragraph(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',line.strip()))
            doc.save(b)
    elif a.suffix=='.bin':
        with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as z: z.write(a,safe_name(original_name or 'file.bin'))
    elif a.suffix=='.zip':
        with zipfile.ZipFile(a) as z:
            entries=z.infolist()
            if len(entries)>10000: raise ValueError('Too many entries')
            if b.suffix=='.txt':
                b.write_text('\n'.join(f'{i.file_size}\t{i.filename!r}' for i in entries),encoding='utf-8')
            else:
                files=[i for i in entries if not i.is_dir()]
                if len(files)!=1: raise ValueError('Expected exactly one file')
                i=files[0]; name=safe_name(i.filename)
                mode=(i.external_attr>>16)&0o170000
                if mode not in (0,stat.S_IFREG) or i.flag_bits&1 or i.file_size>MAX_OUTPUT: raise ValueError('Unsupported archive member')
                with z.open(i) as src,b.open('wb') as dst:
                    total=0
                    while chunk:=src.read(65536):
                        total+=len(chunk)
                        if total>MAX_OUTPUT: raise ValueError('Output too large')
                        dst.write(chunk)
                return name
