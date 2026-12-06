"""V26 bounded document editing, comparison and Office diagnostics (localhost only)."""
import io, json, math, pathlib, re, tempfile, zipfile
import fitz
from PIL import Image, ImageDraw, ImageChops
from pdf_local import LIMIT, OUT, PAGES, bounded
from document_pro import ids, number
ACTIONS={'redact-raster','replace-text','form-create','form-list','form-fill','compare-pdf','office-preview','office-audit','office-repack','pdf-preview'}

def result_json(data,name):
    return bounded(json.dumps(data,ensure_ascii=False,indent=2).encode(),name,'application/json')

def open_pdf(raw):
    if not raw.startswith(b'%PDF-'):raise ValueError('Invalid PDF')
    d=fitz.open(stream=raw,filetype='pdf')
    if d.needs_pass or not 1<=len(d)<=PAGES:d.close();raise ValueError('Invalid or encrypted PDF')
    return d

def ascii_text(opts,key,limit=100,empty=False):
    s=opts.get(key,'')
    if not isinstance(s,str) or len(s)>limit or (not empty and not s.strip()) or any(not 32<=ord(c)<=126 for c in s):raise ValueError('Printable ASCII only: '+key)
    return s

def single_page(doc,opts):
    a=ids(opts,len(doc))
    if len(a)!=1:raise ValueError('Select exactly one page')
    return doc[a[0]]

def rect_for(p,opts):
    x,y,w,h=[number(opts,k,0 if k in ('x','y') else 0.1,100)/100 for k in ('x','y','width','height')]
    if x+w>1.0000001 or y+h>1.0000001:raise ValueError('Rectangle outside page')
    r=p.rect
    return fitz.Rect(r.x0+r.width*x,r.y0+r.height*y,r.x0+r.width*(x+w),r.y0+r.height*(y+h))

def no_signed_or_xfa(d):
    if d.get_sigflags()>0:raise ValueError('Signed or signature-enabled document unsupported')
    if d.xref_get_key(d.pdf_catalog(),'AcroForm/XFA')[0]!='null':raise ValueError('XFA forms unsupported')
    if d.xref_get_key(d.pdf_catalog(),'OpenAction')[0]!='null' or d.xref_get_key(d.pdf_catalog(),'Names/JavaScript')[0]!='null':raise ValueError('Active document actions unsupported')
    for p in d:
        for w in p.widgets() or []:
            if w.field_type==fitz.PDF_WIDGET_TYPE_SIGNATURE:raise ValueError('Signature field unsupported')
            if any(getattr(w,k,None) for k in ('script','script_stroke','script_format','script_change','script_calc','script_blur','script_focus')):raise ValueError('Active form scripts unsupported')

def redaction(doc,opts):
    # Intentionally create a completely new image-only PDF, not a copy of original objects.
    # Coordinates are displayed page percentages; every page is rebuilt, even unselected pages.
    from document_studio import raster,pdf_bytes
    selected=set(ids(opts,len(doc)))
    if not opts.get('pages') or opts.get('confirm') is not True:raise ValueError('Explicit page selection and confirmation required')
    if len(doc)>20:raise ValueError('20 page limit')
    used=total=0
    with fitz.open() as out:
        for i,p in enumerate(doc):
            pix,used=raster(p,200,used)
            im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
            if i in selected:
                r=rect_for(p,opts);pr=p.rect
                # Round outward and add 2 pixels to account for antialiasing at the boundary.
                x0=max(0,math.floor((r.x0-pr.x0)*pix.width/pr.width)-2);y0=max(0,math.floor((r.y0-pr.y0)*pix.height/pr.height)-2)
                x1=min(pix.width-1,math.ceil((r.x1-pr.x0)*pix.width/pr.width)+2);y1=min(pix.height-1,math.ceil((r.y1-pr.y0)*pix.height/pr.height)+2)
                ImageDraw.Draw(im).rectangle((x0,y0,x1,y1),fill='black')
            b=io.BytesIO();im.save(b,format='PNG');total+=b.tell()
            if total>OUT:raise ValueError('Output size limit')
            q=out.new_page(width=p.rect.width,height=p.rect.height);q.insert_image(q.rect,stream=b.getvalue())
        data=pdf_bytes(out)
    with open_pdf(data) as check:
        if any(p.get_text().strip() or p.get_links() or list(p.annots() or []) or list(p.widgets() or []) for p in check) or check.embfile_count():raise ValueError('Redaction verification failed')
    return bounded(data,'redacted-image-only.pdf','application/pdf')

def replace(doc,opts):
    from document_studio import pdf_bytes
    no_signed_or_xfa(doc);p=single_page(doc,opts)
    old=ascii_text(opts,'find');new=ascii_text(opts,'replacement')
    if old==new or p.rotation or p.cropbox!=p.mediabox or any(a.type[0]==fitz.PDF_ANNOT_REDACT for a in p.annots() or []):raise ValueError('Use unrotated uncropped page and different text')
    # Only a unique entire horizontal text span. No substring, arbitrary font, or paragraph reflow.
    spans=[s for b in p.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks'] if b['type']==0 for l in b['lines'] if tuple(l['dir'])==(1.0,0.0) for s in l['spans']]
    matches=[s for s in spans if s['text']==old]
    if len(matches)!=1 or p.get_text().count(old)!=1:raise ValueError('Need one exact unique span')
    s=matches[0];r=fitz.Rect(s['bbox']);origin=fitz.Point(s['origin']);size=s['size'];font='hebo' if s['flags']&16 else 'helv'
    if s['flags']&2:font='hebi' if s['flags']&16 else 'heit'
    if not 6<=size<=72 or fitz.get_text_length(new,fontname=font,fontsize=size)>r.width+.1:raise ValueError('Replacement must fit original span')
    if any((r & fitz.Rect(a['bbox'])).get_area()>0.01 for a in spans if a is not s):raise ValueError('Overlapping text')
    if any((r & fitz.Rect(a['bbox'])).get_area()>0.01 for a in p.get_image_info()):raise ValueError('Overlapping image')
    if any((r & fitz.Rect(a.rect)).get_area()>0.01 for a in (p.widgets() or [])):raise ValueError('Overlapping form')
    before=p.get_text();color=tuple(((s['color']>>shift)&255)/255 for shift in (16,8,0))
    p.add_redact_annot(r,fill=False,cross_out=False);p.apply_redactions(images=0,graphics=0,text=0)
    p.insert_text(origin,new,fontname=font,fontsize=size,color=color)
    after=p.get_text();expected=before.replace(old,new,1)
    # Insertion can change extraction order, but all original non-target characters must survive.
    from collections import Counter
    if Counter(after.replace('\n',''))!=Counter(expected.replace('\n','')):raise ValueError('Text verification failed')
    return bounded(pdf_bytes(doc),'edited-text.pdf','application/pdf')

def form(doc,opts,action):
    from document_studio import pdf_bytes
    no_signed_or_xfa(doc)
    fields=[(p.number,w.field_name,w.field_type,w.field_value) for p in doc for w in (p.widgets() or [])]
    if len(fields)>200:raise ValueError('Form count limit')
    if action=='form-list':return result_json({'fields':[{'page':p+1,'name':n,'type':t,'value':v} for p,n,t,v in fields]},'form-fields.json')
    name=ascii_text(opts,'field',60);value=ascii_text(opts,'value',100,empty=True)
    if action=='form-create':
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,59}',name) or any(n==name for _,n,_,_ in fields):raise ValueError('Invalid or duplicate field name')
        p=single_page(doc,opts)
        if p.rotation or p.cropbox!=p.mediabox:raise ValueError('Use unrotated uncropped page')
        rect=rect_for(p,opts)
        if rect.height<18 or rect.width<40 or any((rect & w.rect).get_area()>0 for w in (p.widgets() or [])):raise ValueError('Invalid or overlapping field')
        if fitz.get_text_length(value,fontname='helv',fontsize=12)>rect.width-8:raise ValueError('Value too wide')
        w=fitz.Widget();w.field_name=name;w.field_type=fitz.PDF_WIDGET_TYPE_TEXT;w.rect=rect;w.field_value=value;w.text_font='Helv';w.text_fontsize=12;w.border_color=(.25,.3,.4);w.fill_color=(1,1,1);w.border_width=1;w.text_maxlen=100;p.add_widget(w)
    else:
        found=[(p,t) for p,n,t,v in fields if n==name]
        if len(found)!=1 or found[0][1]!=fitz.PDF_WIDGET_TYPE_TEXT:raise ValueError('Unique text field required')
        p=doc[found[0][0]];w=next(w for w in p.widgets() if w.field_name==name)
        if w.field_flags & (fitz.PDF_FIELD_IS_READ_ONLY | fitz.PDF_TX_FIELD_IS_MULTILINE | fitz.PDF_TX_FIELD_IS_PASSWORD | fitz.PDF_TX_FIELD_IS_COMB | fitz.PDF_TX_FIELD_IS_FILE_SELECT):raise ValueError('Unsupported field flags')
        if w.text_maxlen and len(value)>w.text_maxlen:raise ValueError('Field length limit')
        if fitz.get_text_length(value,fontname='helv',fontsize=w.text_fontsize or 12)>w.rect.width-8:raise ValueError('Value too wide')
        w.field_value=value;w.update()
    data=pdf_bytes(doc)
    with open_pdf(data) as check:
        vals=[w.field_value for p in check for w in (p.widgets() or []) if w.field_name==name]
        if vals!=[value]:raise ValueError('Form verification failed')
    return bounded(data,'form.pdf','application/pdf')

def comparison(raw,opts):
    from document_studio import raster
    n=opts.get('pdf_bytes')
    if type(n)!=int or not 0<n<len(raw):raise ValueError('Two PDFs required')
    with open_pdf(raw[:n]) as a,open_pdf(raw[n:]) as b:
        count=max(len(a),len(b))
        if count>10:raise ValueError('Compare maximum 10 pages')
        report=[];buf=io.BytesIO();used=total=0
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_STORED) as z:
            for i in range(count):
                if i>=min(len(a),len(b)):
                    report.append({'page':i+1,'status':'missing-in-first' if i>=len(a) else 'missing-in-second'});continue
                p,q=a[i],b[i];pa,used=raster(p,96,used);pb,used=raster(q,96,used)
                ia=Image.frombytes('RGB',(pa.width,pa.height),pa.samples);ib=Image.frombytes('RGB',(pb.width,pb.height),pb.samples)
                same=ia.size==ib.size and abs(p.rect.width-q.rect.width)<.01 and abs(p.rect.height-q.rect.height)<.01
                row={'page':i+1,'same_dimensions':same,'text_equal':p.get_text()==q.get_text(),'changed_pixel_percent':None}
                if same:
                    diff=ImageChops.difference(ia,ib);mask=ImageChops.lighter(ImageChops.lighter(*diff.split()[:2]),diff.split()[2]).point(lambda x:255 if x>0 else 0);row['changed_pixel_percent']=round(100*mask.histogram()[255]/(ia.width*ia.height),5)
                    overlay=ia.copy();overlay.paste((255,0,0),(0,0,ia.width,ia.height),mask);diff_image=Image.blend(ia,overlay,.65);canvas=Image.new('RGB',(ia.width*3,ia.height),'white');canvas.paste(ia,(0,0));canvas.paste(ib,(ia.width,0));canvas.paste(diff_image,(ia.width*2,0))
                else:
                    canvas=Image.new('RGB',(ia.width+ib.width,max(ia.height,ib.height)),'white');canvas.paste(ia,(0,0));canvas.paste(ib,(ia.width,0))
                data=io.BytesIO();canvas.save(data,'PNG');total+=data.tell()
                if total>OUT-100000:raise ValueError('Comparison size limit')
                z.writestr(f'page-{i+1:02}.png',data.getvalue());report.append(row)
            z.writestr('comparison.json',json.dumps({'first_pages':len(a),'second_pages':len(b),'dpi':96,'note':'Page index comparison only; image columns first, second, red change overlay if dimensions match. Not a semantic diff.','pages':report},indent=2))
        return bounded(buf.getvalue(),'comparison.zip','application/zip')

def office_tools(raw,opts,action):
    from document_studio import office,FAMILIES,convert
    from office_guard import validate
    ext=opts.get('source')
    if ext not in FAMILIES:raise ValueError('Unsupported Office format')
    if action=='office-preview':
        data,_,_=office(raw,dict(opts,pages=''),'office-export')
        with open_pdf(data) as d:return preview(d,opts)
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)/('input'+ext);p.write_bytes(raw);validate(p)
        with zipfile.ZipFile(p) as z:
            if z.testzip() is not None:raise ValueError('CRC failure')
            if action=='office-audit':return result_json({'format':ext,'archive_entries':len(z.infolist()),'uncompressed_bytes':sum(i.file_size for i in z.infolist()),'crc_ok':True,'xml_and_archive_guard_passed':True,'note':'Archive checks only, not proof of full Office compatibility or malware safety.'},'office-audit.json')
            if any('signature' in n.lower() for n in z.namelist()):raise ValueError('Signed package unsupported')
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w') as out:
                for info in z.infolist():
                    # Preserve member bytes; normalize zip metadata, not damaged XML or invalid archives.
                    item=zipfile.ZipInfo(info.filename);item.compress_type=zipfile.ZIP_STORED if info.filename=='mimetype' else zipfile.ZIP_DEFLATED
                    out.writestr(item,z.read(info))
        data=buf.getvalue();p.write_bytes(data);validate(p)
        from document_studio import MIME
        return bounded(data,'repacked'+ext,MIME[ext])

def preview(doc,opts):
    from document_studio import raster
    p=single_page(doc,dict(opts,pages=opts.get('pages') or '1'));pix,_=raster(p,120,0)
    return bounded(pix.tobytes('png'),'preview.png','image/png')

def convert(action,raw,opts):
    if action.startswith('office-'):return office_tools(raw,opts,action)
    if action=='compare-pdf':return comparison(raw,opts)
    with open_pdf(raw) as doc:
        if action=='pdf-preview':return preview(doc,opts)
        if action=='redact-raster':return redaction(doc,opts)
        if action=='replace-text':return replace(doc,opts)
        if action.startswith('form-'):return form(doc,opts,action)
    raise ValueError('Unknown operation')
