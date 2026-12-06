"""Page-positioned editable text and Word export diagnostics, local only.
No guarantee of MS Word rendering parity; unsupported PDF geometry fails closed.
"""
import io, json, math, re, unicodedata, zipfile, pathlib, stat
from collections import Counter
import fitz
from pdf_local import PAGES, LIMIT, OUT, bounded
from document_pro import clean, ids

ACTIONS={'word-positioned','word-pdf','word-pdf-report','word-text','word-auto','word-auto-report','word-batch','word-pdf-batch','word-pdfa'}
DOCX='application/vnd.openxmlformats-officedocument.wordprocessingml.document'

def font_family(name,flags):
    # Use metric-compatible open families for common PDF fonts. Do not embed or distribute fonts.
    n=re.sub(r'^[A-Z]{6}\+','',name or '').lower().replace(' ','').replace('-','')
    if 'dejavusansmono' in n:return 'DejaVu Sans Mono'
    if 'dejavusans' in n:return 'DejaVu Sans'
    if 'dejavuserif' in n:return 'DejaVu Serif'
    if 'calibri' in n or 'carlito' in n:return 'Carlito'
    if 'cambria' in n or 'caladea' in n:return 'Caladea'
    if flags&8 or 'courier' in n or 'mono' in n:return 'Liberation Mono'
    if flags&4 or 'times' in n or 'serif' in n:return 'Liberation Serif'
    return 'Liberation Sans'

def styled_run(par,span):
    from docx.shared import Pt,RGBColor
    from docx.oxml.ns import qn
    run=par.add_run(clean(span['text']));f=run.font
    f.name=font_family(span.get('font'),span['flags']);f.size=Pt(span['size']);f.bold=bool(span['flags']&16);f.italic=bool(span['flags']&2);f.color.rgb=RGBColor.from_string(f"{span['color']&0xffffff:06X}")
    rf=run._r.get_or_add_rPr().rFonts
    for a in ('eastAsia','cs'):rf.set(qn('w:'+a),f.name)
    return run

def normalized(s):return ' '.join(unicodedata.normalize('NFC',s).split())

def positioned(raw,opts):
    from docx import Document
    from docx.shared import Pt
    from docx.enum.section import WD_SECTION_START, WD_ORIENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from document_studio import office
    d=Document();normal=d.styles['Normal'];normal.font.size=Pt(10)
    expected=[];count=0
    with fitz.open(stream=raw,filetype='pdf') as pdf:
        if pdf.needs_pass or not 1<=len(pdf)<=PAGES:raise ValueError('Invalid or encrypted PDF')
        selected=ids(opts,len(pdf))
        if len(selected)>15:raise ValueError('Positioned Word limit: 15 pages')
        for idx,i in enumerate(selected):
            p=pdf[i];w,h=p.rect.width,p.rect.height
            if p.rotation or p.cropbox!=p.mediabox or not 144<=w<=1584 or not 144<=h<=1584:raise ValueError('Unsupported page geometry')
            if p.get_image_info() or p.get_drawings() or p.get_links() or p.first_annot or p.first_widget:raise ValueError('Use reconstructed Word or visual copy for graphics, forms, links and images')
            if any(t['type']==3 or t.get('opacity',1)<.99 for t in p.get_texttrace()):raise ValueError('Invisible or translucent text not supported')
            sec=d.sections[0] if idx==0 else d.add_section(WD_SECTION_START.NEW_PAGE)
            sec.orientation=WD_ORIENT.LANDSCAPE if w>h else WD_ORIENT.PORTRAIT
            sec.page_width=Pt(w);sec.page_height=Pt(h);sec.left_margin=sec.right_margin=sec.top_margin=sec.bottom_margin=Pt(0);sec.header_distance=sec.footer_distance=Pt(0)
            if idx:
                f=d.paragraphs[-1].paragraph_format;f.space_before=f.space_after=Pt(0);f.line_spacing=Pt(1);d.paragraphs[-1].add_run().font.size=Pt(1)
            lines=[]
            for block in p.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES,sort=True)['blocks']:
                for line in block.get('lines',[]):
                    spans=[s for s in line['spans'] if s['text']]
                    if not spans:continue
                    if line['wmode']!=0 or abs(line['dir'][0]-1)>.001 or abs(line['dir'][1])>.001:raise ValueError('Only horizontal left-to-right text supported')
                    text=''.join(s['text'] for s in spans)
                    if not text.strip():continue
                    if clean(text)!=text or any(unicodedata.bidirectional(c) in ('R','AL','AN') or c=='\ufffd' or ord(c)>0x52f for c in text):raise ValueError('Unsupported script or glyph')
                    size=max(s['size'] for s in spans);baseline=spans[0]['origin'][1];x=spans[0]['origin'][0]
                    if not 6<=size<=48 or any(not 6<=s['size']<=48 or abs(s['origin'][1]-baseline)>1 for s in spans):raise ValueError('Unsupported font metrics or mixed baseline')
                    box=fitz.Rect(line['bbox']);y=baseline-size*.95;fw=min(w-x-2,max(box.width*1.28+6,box.width+20));fh=size*1.45
                    if x<0 or y<0 or fw<box.width or y+fh>h or not p.rect.contains(box):raise ValueError('Text near page boundary')
                    count+=1
                    if count>1200:raise ValueError('Text line limit')
                    par=d.add_paragraph();f=par.paragraph_format;f.space_before=f.space_after=Pt(0);f.line_spacing=Pt(size*1.16);f.keep_with_next=False;f.keep_together=True;f.widow_control=False
                    fr=OxmlElement('w:framePr')
                    for k,v in {'w':round(fw*20),'h':round(fh*20),'hRule':'exact','x':round(x*20),'y':round(y*20),'hAnchor':'page','vAnchor':'page','wrap':'none','hSpace':0,'vSpace':0}.items():fr.set(qn('w:'+k),str(v))
                    par._p.get_or_add_pPr().append(fr)
                    for s in spans:styled_run(par,s)
                    lines.append((normalized(text),x,baseline,box.width))
            if not lines:raise ValueError('No supported text; use OCR or visual copy')
            tail=d.add_paragraph();tail.paragraph_format.space_before=tail.paragraph_format.space_after=Pt(0);tail.paragraph_format.line_spacing=Pt(1);tail.add_run().font.size=Pt(1)
            expected.append((w,h,lines))
    b=io.BytesIO();d.save(b);data=b.getvalue()
    # Fail closed if local rendering loses text or significantly shifts line positions.
    rendered=office(data,{'source':'.docx','preset':'print'},'office-export')[0]
    with fitz.open(stream=rendered,filetype='pdf') as result:
        if len(result)!=len(expected):raise ValueError('Word page count mismatch; use visual copy')
        for page,(w,h,lines) in zip(result,expected):
            if abs(page.rect.width-w)>2 or abs(page.rect.height-h)>2:raise ValueError('Word paper size mismatch')
            actual=[]
            for block in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
                for line in block.get('lines',[]):
                    spans=line['spans'];text=normalized(''.join(s['text'] for s in spans))
                    if text:actual.append((text,*spans[0]['origin'],fitz.Rect(line['bbox']).width))
            if Counter(x[0] for x in actual)!=Counter(x[0] for x in lines):raise ValueError('Word text verification failed; use reconstructed Word')
            for txt,x,y,width in lines:
                match=min((j for j in range(len(actual)) if actual[j][0]==txt),key=lambda j:abs(actual[j][1]-x)+abs(actual[j][2]-y))
                _,xx,yy,ww=actual.pop(match)
                if abs(x-xx)>3 or abs(y-yy)>5 or abs(ww-width)>max(8,width*.15):raise ValueError('Word positioning verification failed; use visual copy')
    return bounded(data,'positioned-word.docx',DOCX)

def word_pdf(raw,opts,report=False):
    from document_studio import office
    if opts.get('source') not in ('.docx','.odt'):raise ValueError('Word or Writer document required')
    data,_,_=office(raw,{**opts,'preset':opts.get('preset','print')},'office-export')
    # Check every page is parseable and collect *actual output* font data (not font matching claims).
    pages=[];fonts={}
    with fitz.open(stream=data,filetype='pdf') as doc:
        if doc.needs_pass or not 1<=len(doc)<=PAGES:raise ValueError('Invalid output')
        for p in doc:
            if not all(math.isfinite(v) and v>0 for v in (p.rect.width,p.rect.height)):raise ValueError('Invalid output geometry')
            text=p.get_text();pages.append({'page':p.number+1,'width_pt':round(p.rect.width,2),'height_pt':round(p.rect.height,2),'text_characters':len(text.strip()),'image_count':len(p.get_image_info())})
            for font in p.get_fonts(full=True):
                xref,ext,kind,name=font[:4];key=(xref,name)
                if key in fonts:continue
                embedded=False
                if xref>0:
                    try:embedded=bool(doc.extract_font(xref)[3])
                    except (ValueError,RuntimeError):pass
                fonts[key]={'name':name,'type':kind,'embedded_detected':embedded}
    if not report:return bounded(data,'word.pdf','application/pdf')
    info={'pages':pages,'page_count':len(pages),'bytes':len(data),'profile':opts.get('preset','print'),'output_fonts':list(fonts.values()),'notes':['Output-only diagnostics; not a PDF/A or accessibility certificate.','Font embedding detection is best effort. Font substitutions and source layout parity are not verified.','Zero extracted text may mean a blank or image-only page. Review visual appearance.']}
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('word.pdf',data);z.writestr('conversion-report.json',json.dumps(info,ensure_ascii=False,indent=2))
    return bounded(b.getvalue(),'word-pdf-report.zip','application/zip')

def automatic_word(raw,opts,report=False):
    from document_pro import word_layout
    from document_studio import office
    from docx import Document
    from PIL import Image,ImageDraw
    pages=[]
    if not raw.startswith(b'%PDF-'):raise ValueError('Invalid PDF')
    with fitz.open(stream=raw,filetype='pdf') as source:
        if source.needs_pass or not 1<=len(source)<=PAGES:raise ValueError('Invalid or encrypted PDF')
        selected=ids(opts,len(source))
        if len(selected)>10:raise ValueError('Automatic mode limit: ten pages')
        # Extract native text before reconstruction; rotation normalization can mutate source pages.
        native=Counter(token for i in selected for token in normalized(source[i].get_text()).split())
        data=word_layout(source,opts,auto_report=pages)[0]
        if not report:return bounded(data,'automatic.docx',DOCX)
        d=Document(io.BytesIO(data));words=Counter(normalized(' '.join(e.text or '' for e in d.element.xpath('.//w:t'))).split())
        covered=sum((native & words).values())
        rendered=office(data,{'source':'.docx','preset':'print'},'office-export')[0]
        summary={'source_pages':pages,'output_native_token_overlap':round(covered/sum(native.values()),4) if native else None,'native_token_count':sum(native.values()),'notes':['OCR used only on pages with no extracted text. Image text on native/mixed pages may be missed.','Editable reconstruction is approximate; vector artwork, exact fonts and pagination may change.','Token overlap is not a proof of correct text or layout. Review all pages.','Preview compares page indices, not semantic page alignment.']}
        buf=io.BytesIO();total=len(data)+len(rendered)
        with fitz.open(stream=rendered,filetype='pdf') as output,zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            summary['rendered_page_count']=len(output);summary['selected_page_count']=len(selected);summary['page_count_matches']=len(output)==len(selected)
            z.writestr('automatic.docx',data);z.writestr('rendered.pdf',rendered)
            # Bounded side-by-side comparison: source selected page and output same index.
            for k in range(min(10,max(len(selected),len(output)))):
                pair=[]
                for pg in (source[selected[k]] if k<len(selected) else None,output[k] if k<len(output) else None):
                    canvas=Image.new('RGB',(480,650),'#eeeeee')
                    if pg is not None:
                        scale=min(460/pg.rect.width,620/pg.rect.height,2)
                        pix=pg.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,alpha=False)
                        im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples);canvas.paste(im,((480-im.width)//2,20))
                    pair.append(canvas)
                comparison=Image.new('RGB',(960,680),'white');draw=ImageDraw.Draw(comparison);draw.text((12,8),'SOURCE',fill='black');draw.text((492,8),'WORD RENDER',fill='black');comparison.paste(pair[0],(0,30));comparison.paste(pair[1],(480,30));png=io.BytesIO();comparison.save(png,format='PNG');total+=len(png.getvalue())
                if total>OUT-20000:raise ValueError('Comparison output limit')
                z.writestr(f'comparison-{k+1:02}.png',png.getvalue())
            summary['comparison_pages']=min(10,max(len(selected),len(output)))
            z.writestr('conversion-report.json',json.dumps(summary,ensure_ascii=False,indent=2))
        return bounded(buf.getvalue(),'word-comparison.zip','application/zip')

def word_batch(raw,opts,to_pdf):
    # Atomic output: all inputs must pass; no nested archives, extraction paths or duplicates.
    out=io.BytesIO();expanded=total=0;names=set()
    with zipfile.ZipFile(io.BytesIO(raw)) as src,zipfile.ZipFile(out,'w',zipfile.ZIP_STORED) as dest:
        entries=src.infolist()
        if not 1<=len(entries)<=5:raise ValueError('Choose 1–5 documents')
        for item in entries:
            n=item.filename;ext=pathlib.Path(n).suffix.lower();mode=(item.external_attr>>16)&0o170000
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,60}\.[A-Za-z0-9]{3,4}',n) or ext not in (('.docx','.odt') if to_pdf else ('.pdf',)) or item.flag_bits&1 or mode not in (0,stat.S_IFREG) or n.casefold() in names:raise ValueError('Unsafe batch item')
            names.add(n.casefold());expanded+=item.file_size
            if item.file_size<1 or expanded>LIMIT:raise ValueError('Batch input limit')
        for i,item in enumerate(entries,1):
            data=src.read(item)
            result=word_pdf(data,{**opts,'source':pathlib.Path(item.filename).suffix.lower()},False)[0] if to_pdf else automatic_word(data,opts)[0]
            total+=len(result)
            if total>OUT-10000:raise ValueError('Batch output limit')
            dest.writestr(f'{i:02}-{pathlib.Path(item.filename).stem}'+('.pdf' if to_pdf else '.docx'),result)
    return bounded(out.getvalue(),'word-batch.zip','application/zip')

def pdfa_candidate(raw,opts):
    from document_studio import office
    if opts.get('source') not in ('.docx','.odt') or opts.get('pages'):raise ValueError('Full Word document required')
    data=office(raw,{**opts,'preset':'print','archive':True},'office-export')[0]
    with fitz.open(stream=data,filetype='pdf') as d:
        xmp=d.get_xml_metadata()
        if not re.search(r'<pdfaid:part>\s*2\s*</pdfaid:part>',xmp) or not re.search(r'<pdfaid:conformance>\s*B\s*</pdfaid:conformance>',xmp,re.I):raise ValueError('PDF/A identifier missing')
        if d.is_encrypted:raise ValueError('Encrypted archive output')
        info={'requested':'PDF/A-2b','identifier_detected':True,'independent_validation':'not performed','page_count':len(d),'notes':['Candidate only; validate with an independent PDF/A validator before archival use.']}
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('pdfa-candidate.pdf',data);z.writestr('archive-report.json',json.dumps(info,indent=2))
    return bounded(b.getvalue(),'pdfa-candidate.zip','application/zip')

def convert(action,raw,opts):
    if action in ('word-batch','word-pdf-batch'):return word_batch(raw,opts,action=='word-pdf-batch')
    if action=='word-pdfa':return pdfa_candidate(raw,opts)
    if action in ('word-pdf','word-pdf-report'):return word_pdf(raw,opts,action=='word-pdf-report')
    if not raw.startswith(b'%PDF-'):raise ValueError('Invalid PDF')
    if action in ('word-auto','word-auto-report'):return automatic_word(raw,opts,action=='word-auto-report')
    if action=='word-positioned':return positioned(raw,opts)
    if action=='word-text':
        from docx import Document
        d=Document();total=0
        with fitz.open(stream=raw,filetype='pdf') as pdf:
            if pdf.needs_pass or not 1<=len(pdf)<=PAGES:raise ValueError('Invalid or encrypted PDF')
            for k,i in enumerate(ids(opts,len(pdf))):
                text=clean(pdf[i].get_text(sort=True));total+=len(text)
                if total>500000:raise ValueError('Text limit')
                if not text.strip():raise ValueError('Image-only page; use OCR')
                if k:d.add_page_break()
                for line in text.splitlines():d.add_paragraph(line)
        b=io.BytesIO();d.save(b);return bounded(b.getvalue(),'editable-text.docx',DOCX)
    raise ValueError('Unsupported operation')
