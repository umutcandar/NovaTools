"""PDF conversion for the loopback-only development server. Not public worker isolation."""
import io, re, math, json, base64
from pypdf import PdfReader, PdfWriter
import fitz
LIMIT=25*1024*1024
OUT=50*1024*1024
PAGES=150
ACTIONS={'merge','split','rotate','delete','reverse','pdftext','pdfjpg','pdfpng','pdfcompress'}

def reader(data):
    if not data.startswith(b'%PDF-') or len(data)>LIMIT: raise ValueError('Invalid PDF')
    r=PdfReader(io.BytesIO(data),strict=False)
    if r.is_encrypted or not 1<=len(r.pages)<=PAGES: raise ValueError('Encrypted or excessive pages')
    return r

def integer(v,lo,hi):
    if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or int(v)!=v or not lo<=v<=hi: raise ValueError('Invalid number')
    return int(v)

def pagespec(s,n):
    if not isinstance(s,str) or len(s)>1000 or not s.strip(): raise ValueError('Invalid page range')
    result=set()
    for chunk in s.split(','):
        m=re.fullmatch(r'\s*(\d{1,3})(?:\s*-\s*(\d{1,3}))?\s*',chunk)
        if not m: raise ValueError('Invalid range')
        a=int(m[1]); b=int(m[2] or a)
        if not 1<=a<=b<=n: raise ValueError('Page out of range')
        result.update(range(a-1,b))
    return result

def bounded(data,name,mime):
    if not data or len(data)>OUT: raise ValueError('Output size limit')
    return data,name,mime

def convert(action,raw,opts):
    if action not in ACTIONS: raise ValueError('Unsupported action')
    if action=='merge':
        if len(raw)>36*1024*1024: raise ValueError('Request limit')
        entries=json.loads(raw)
        if not isinstance(entries,list) or not 2<=len(entries)<=20: raise ValueError('Choose 2–20 PDFs')
        writer=PdfWriter(); total=0; inputs=[]
        for entry in entries:
            data=base64.b64decode(entry,validate=True); total+=len(data)
            if total>LIMIT: raise ValueError('Total size limit')
            r=reader(data);inputs.append(r)
            if len(writer.pages)+len(r.pages)>PAGES: raise ValueError('Total page limit')
            for p in r.pages:writer.add_page(p)
        b=io.BytesIO();writer.write(b);return bounded(b.getvalue(),'merged.pdf','application/pdf')
    r=reader(raw);n=len(r.pages)
    if action in {'split','rotate','delete','reverse'}:
        writer=PdfWriter();indices=list(range(n))
        if action=='split': indices=[integer(opts.get('page'),1,n)-1]
        if action=='reverse': indices.reverse()
        if action=='delete':
            remove=pagespec(opts.get('pages'),n);indices=[i for i in indices if i not in remove]
            if not indices:raise ValueError('Keep at least one page')
        if action=='rotate':
            angle=integer(opts.get('angle'),90,270)
            if angle not in (90,180,270):raise ValueError('Invalid angle')
        for i in indices:
            p=writer.add_page(r.pages[i]);
            if action=='rotate':p.rotate(angle)
        b=io.BytesIO();writer.write(b);return bounded(b.getvalue(),action+'.pdf','application/pdf')
    with fitz.open(stream=raw,filetype='pdf') as d:
        if action=='pdftext':
            text=[];size=0
            for p in d:
                t=p.get_text().encode('utf-8');size+=len(t)+2
                if size>OUT:raise ValueError('Text size limit')
                text.append(t)
            data=b'\n\n'.join(text)
            if not data.strip():raise ValueError('No text; scanned PDFs need OCR')
            return bounded(data,'extracted.txt','text/plain; charset=utf-8')
        if action in {'pdfjpg','pdfpng'}:
            p=d[integer(opts.get('page'),1,n)-1];scale=1.5
            if p.rect.width*p.rect.height*scale**2>16000000:raise ValueError('Page pixel limit')
            pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False)
            ext='jpg' if action=='pdfjpg' else 'png'
            return bounded(pix.tobytes('jpeg' if ext=='jpg' else 'png'),f'page.{ext}','image/jpeg' if ext=='jpg' else 'image/png')
        quality=opts.get('quality')
        if isinstance(quality,bool) or not isinstance(quality,(int,float)) or not .1<=quality<=.9:raise ValueError('Invalid quality')
        total=0;compressed=0
        with fitz.open() as out:
            for p in d:
                w,h=p.rect.width,p.rect.height;total+=math.ceil(w)*math.ceil(h)
                if w<1 or h<1 or w*h>16000000 or total>40000000:raise ValueError('Pixel limit')
                pix=p.get_pixmap(colorspace=fitz.csRGB,alpha=False);jpg=pix.tobytes('jpeg',jpg_quality=round(quality*100));compressed+=len(jpg)
                if compressed>OUT:raise ValueError('Output limit')
                new=out.new_page(width=w,height=h);new.insert_image(new.rect,stream=jpg)
            return bounded(out.tobytes(garbage=3,deflate=True),'rasterized.pdf','application/pdf')
