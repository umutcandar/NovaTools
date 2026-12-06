"""Document Studio: bounded localhost-only operations, not a public sandbox."""
import io, json, math, re, tempfile, zipfile, pathlib, subprocess
import fitz
from pdf_local import LIMIT, OUT, PAGES, integer, bounded
from extra_engine import OCR_LANGS
from office_guard import validate
from document_pro import ACTIONS as PRO_ACTIONS, convert as pro_convert
from document_finish import ACTIONS as FINISH_ACTIONS, convert as finish_convert
from document_edit import ACTIONS as EDIT_ACTIONS, convert as edit_convert
from document_next import ACTIONS as NEXT_ACTIONS, convert as next_convert
from document_grid import ACTIONS as GRID_ACTIONS, convert as grid_convert
from document_visual import ACTIONS as VISUAL_ACTIONS, convert as visual_convert
from document_formula import ACTIONS as FORMULA_ACTIONS, convert as formula_convert
from document_word import ACTIONS as WORD_ACTIONS, convert as word_convert
ACTIONS=WORD_ACTIONS | FORMULA_ACTIONS | VISUAL_ACTIONS | GRID_ACTIONS | NEXT_ACTIONS | EDIT_ACTIONS | FINISH_ACTIONS | PRO_ACTIONS | {'order','rotate-pages','lossless','render-pages','ocr-pdf','ocr-word','office-export','office-format','inspect'}
FAMILIES={'.docx':'writer','.odt':'writer','.xlsx':'calc','.ods':'calc','.pptx':'impress','.odp':'impress'}
FILTERS={'.docx':'Office Open XML Text','.xlsx':'Calc MS Excel 2007 XML','.pptx':'Impress MS PowerPoint 2007 XML','.odt':'writer8','.ods':'calc8','.odp':'impress8'}
MIME={'.pdf':'application/pdf','.docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','.xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','.pptx':'application/vnd.openxmlformats-officedocument.presentationml.presentation','.odt':'application/vnd.oasis.opendocument.text','.ods':'application/vnd.oasis.opendocument.spreadsheet','.odp':'application/vnd.oasis.opendocument.presentation'}
def order_spec(value,n,duplicates=False):
    if not isinstance(value,str) or not value.strip() or len(value)>1000: raise ValueError('Invalid page selection')
    result=[]
    for token in value.split(','):
        m=re.fullmatch(r'\s*(\d{1,3})(?:\s*-\s*(\d{1,3}))?\s*',token)
        if not m: raise ValueError('Invalid page selection')
        a,b=int(m[1]),int(m[2] or m[1]);step=1 if a<=b else -1
        if min(a,b)<1 or max(a,b)>n: raise ValueError('Page out of range')
        result.extend(range(a-1,b-1+step,step))
        if len(result)>PAGES: raise ValueError('Output page limit')
    if not duplicates and len(set(result))!=len(result):raise ValueError('Duplicate page selection')
    return result

def pdf_bytes(doc): return doc.tobytes(garbage=3,deflate=True,deflate_images=True,deflate_fonts=True)
def raster(page,dpi,used):
    pixels=math.ceil(page.rect.width*dpi/72)*math.ceil(page.rect.height*dpi/72)
    if pixels<1 or pixels>16_000_000 or used+pixels>64_000_000:raise ValueError('Pixel budget exceeded')
    return page.get_pixmap(dpi=dpi,colorspace=fitz.csRGB,alpha=False),used+pixels

def office(raw,options,action):
    src=options.get('source');target='.pdf' if action=='office-export' else options.get('target')
    if src not in FAMILIES or target not in MIME or (target!='.pdf' and (src==target or FAMILIES[src]!=FAMILIES[target])):raise ValueError('Unsupported Office format pair')
    with tempfile.TemporaryDirectory(prefix='nova-office-studio-') as d:
        root=pathlib.Path(d);a=root/('input'+src);a.write_bytes(raw);validate(a);out=root/'output';out.mkdir()
        profile=root/'profile';profile.mkdir();(profile/'user').mkdir()
        # Highest macro security, no trusted paths. Archive checks remain mandatory.
        (profile/'user'/'registrymodifications.xcu').write_text('<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>')
        if target=='.pdf':
            preset=options.get('preset','balanced')
            if preset not in ('balanced','print','small'):raise ValueError('Invalid PDF preset')
            settings={ 'UseLosslessCompression':{'type':'boolean','value':'true' if preset=='print' else 'false'},'Quality':{'type':'long','value':str({'print':100,'balanced':85,'small':60}[preset])},'ReduceImageResolution':{'type':'boolean','value':'true' if preset=='small' else 'false'},'MaxImageResolution':{'type':'long','value':'150'}}
            archive=options.get('archive',False)
            if not isinstance(archive,bool):raise ValueError('Invalid archive setting')
            if archive:
                if src not in ('.docx','.odt') or options.get('pages'):raise ValueError('PDF/A candidate requires full Writer document')
                settings['SelectPdfVersion']={'type':'long','value':'2'}
            pages=options.get('pages','')
            if pages:
                # Office export uses ascending ranges only. Validate against a full export below.
                if not isinstance(pages,str) or not re.fullmatch(r'[0-9,\- ]{1,100}',pages):raise ValueError('Invalid Office page range')
                wanted=order_spec(pages, PAGES)
                if wanted!=sorted(wanted):raise ValueError('Office range must be ascending')
            else:wanted=None
            # Export all first: page range validated against actual document pagination.
            spec='pdf:'+FAMILIES[src]+'_pdf_Export:'+json.dumps(settings,separators=(',',':'))
        else:spec=target[1:]+':'+FILTERS[target]
        subprocess.run(['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--norestore','--nodefault','--convert-to',spec,'--outdir',str(out),str(a)],check=True,timeout=90,capture_output=True)
        result=out/('input'+target)
        if not result.is_file() or not 0<result.stat().st_size<=OUT:raise ValueError('Invalid or oversized output')
        data=result.read_bytes()
        if target=='.pdf':
            with fitz.open(stream=data,filetype='pdf') as doc:
                if not 1<=len(doc)<=PAGES:raise ValueError('PDF output page limit')
                if wanted is not None:
                    if max(wanted)>=len(doc):raise ValueError('Office page out of range')
                    doc.select(wanted);data=pdf_bytes(doc)
        else:validate(result)
        return bounded(data,'converted'+target,MIME[target])

def convert(action,raw,options):
    if action not in ACTIONS or not isinstance(options,dict) or not 0<len(raw)<=LIMIT:raise ValueError('Invalid request')
    if action in WORD_ACTIONS:return word_convert(action,raw,options)
    if action in FORMULA_ACTIONS:return formula_convert(action,raw,options)
    if action in VISUAL_ACTIONS:return visual_convert(action,raw,options)
    if action in GRID_ACTIONS:return grid_convert(action,raw,options)
    if action in NEXT_ACTIONS:return next_convert(action,raw,options)
    if action in EDIT_ACTIONS:return edit_convert(action,raw,options)
    if action in FINISH_ACTIONS:return finish_convert(action,raw,options)
    if action in PRO_ACTIONS:return pro_convert(action,raw,options)
    if action.startswith('office-'):return office(raw,options,action)
    if not raw.startswith(b'%PDF-'):raise ValueError('Invalid PDF')
    with fitz.open(stream=raw,filetype='pdf') as doc:
        n=len(doc)
        if doc.needs_pass or not 1<=n<=PAGES:raise ValueError('Encrypted or invalid PDF')
        if action=='inspect':
            info={'pages':n,'bytes':len(raw),'page_details':[{'page':p.number+1,'width_pt':round(p.rect.width,2),'height_pt':round(p.rect.height,2),'rotation':p.rotation} for p in doc]}
            return bounded(json.dumps(info,indent=2).encode(),'pdf-info.json','application/json')
        if action=='order':
            doc.select(order_spec(options.get('pages'),n,duplicates=True));return bounded(pdf_bytes(doc),'selected.pdf','application/pdf')
        if action=='rotate-pages':
            angle=integer(options.get('angle'),90,270)
            if angle not in (90,180,270):raise ValueError('Invalid rotation')
            for idx in order_spec(options.get('pages'),n):doc[idx].set_rotation((doc[idx].rotation+angle)%360)
            return bounded(pdf_bytes(doc),'rotated.pdf','application/pdf')
        if action=='lossless':
            data=doc.tobytes(garbage=4,deflate=True,deflate_images=True,deflate_fonts=True,use_objstms=1)
            # Never return a larger file; original is already valid and unencrypted.
            return bounded(data if len(data)<len(raw) else raw,'optimized.pdf','application/pdf')
        if action=='render-pages':
            ids=order_spec(options.get('pages') or f'1-{n}',n);dpi=integer(options.get('dpi',150),72,300);fmt=options.get('format','png')
            if fmt not in ('png','jpg'):raise ValueError('Invalid image format')
            used=total=0;b=io.BytesIO()
            with zipfile.ZipFile(b,'w',zipfile.ZIP_STORED) as z:
                for i in ids:
                    pix,used=raster(doc[i],dpi,used);data=pix.tobytes('jpeg',jpg_quality=90) if fmt=='jpg' else pix.tobytes('png');total+=len(data)
                    if total>OUT-10000:raise ValueError('Output limit')
                    z.writestr(f'page-{i+1:03}.{fmt}',data)
            return bounded(b.getvalue(),'pages.zip','application/zip')
        if action in ('ocr-pdf','ocr-word'):
            lang=options.get('lang','eng');dpi=integer(options.get('dpi',200),150,300);mode=options.get('mode','all')
            if mode not in ('all','scan-only'):raise ValueError('Invalid OCR mode')
            if lang not in OCR_LANGS:raise ValueError('Unsupported OCR language')
            ids=order_spec(options.get('pages') or f'1-{n}',n)
            if len(ids)>10:raise ValueError('OCR limit: ten pages')
            tessdata=fitz.get_tessdata();used=total=0
            from docx import Document
            word=Document() if action=='ocr-word' else None
            with fitz.open() as result:
                for i in ids:
                    if word is None and mode=='scan-only' and doc[i].get_text().strip():
                        result.insert_pdf(doc,from_page=i,to_page=i);continue
                    pix,used=raster(doc[i],dpi,used);data=pix.pdfocr_tobytes(language=lang,tessdata=tessdata);total+=len(data)
                    if total>OUT:raise ValueError('OCR output limit')
                    with fitz.open(stream=data,filetype='pdf') as one:
                        if word is None:result.insert_pdf(one)
                        else:
                            if i!=ids[0]:word.add_page_break()
                            text=one[0].get_text(sort=True)
                            for line in text.splitlines():word.add_paragraph(' '.join(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',line).split()))
                if word is None:return bounded(pdf_bytes(result),'searchable.pdf','application/pdf')
                if not any(p.text.strip() for p in word.paragraphs):raise ValueError('No text recognized')
                b=io.BytesIO();word.save(b);return bounded(b.getvalue(),'ocr-text.docx',MIME['.docx'])
    raise ValueError('Unsupported operation')
