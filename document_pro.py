"""Bounded document conversion features for the local-only studio.
Not a public sandbox. Layout reconstruction is approximate; no redaction or signatures.
"""
import io, json, math, re, zipfile, base64, pathlib, stat
import fitz
from PIL import Image, ImageFont
from pdf_local import LIMIT, OUT, PAGES, integer, bounded
ACTIONS={'word-layout','excel-tables','powerpoint','image-optimize','annotate','stamp-image','thumbnails','office-batch'}

def clean(s):
    return ''.join(c for c in str(s or '') if ord(c) in (9,10,13) or 32<=ord(c)<=0xd7ff or 0xe000<=ord(c)<=0xfffd or 0x10000<=ord(c)<=0x10ffff)

def ids(options,n):
    from document_studio import order_spec
    return order_spec(options.get('pages') or f'1-{n}',n)

def tables(page,strategy,geometry=False):
    if strategy not in ('lines','text'):raise ValueError('Invalid table strategy')
    found=[]
    for t in page.find_tables(strategy=strategy).tables:
        if t.row_count*t.col_count>20000:raise ValueError('Table size limit')
        rows=t.extract()
        if len(rows)<2 or t.col_count<2 or not any(any(v and str(v).strip() for v in r) for r in rows):continue
        record=(fitz.Rect(t.bbox),[[clean(v) for v in row] for row in rows])
        found.append((*record, [r.cells for r in t.rows]) if geometry else record)
        if len(found)>30:raise ValueError('Table count limit')
    return found

def table_geometry(rectangles,rows,cols):
    # Merge only if cell rectangles form a complete, non-overlapping rectangular grid.
    rects=[(ri,ci,r) for ri,row in enumerate(rectangles) for ci,r in enumerate(row) if r is not None]
    def edges(values):
        result=[]
        for value in sorted(values):
            if not result or value-result[-1]>.5:result.append(value)
        return result
    xs=edges(v for _,_,r in rects for v in (r[0],r[2]));ys=edges(v for _,_,r in rects for v in (r[1],r[3]))
    if len(xs)!=cols+1 or len(ys)!=rows+1:return None
    def idx(axis,value):
        i=min(range(len(axis)),key=lambda i:abs(axis[i]-value))
        return i if abs(axis[i]-value)<=.5 else -1
    covered=set();spans=[]
    for ri,ci,r in rects:
        x0,y0,x1,y1=idx(xs,r[0]),idx(ys,r[1]),idx(xs,r[2]),idx(ys,r[3])
        if min(x0,y0,x1,y1)<0 or (y0,x0)!=(ri,ci) or x1<=x0 or y1<=y0:return None
        cells={(y,x) for y in range(y0,y1) for x in range(x0,x1)}
        if covered & cells:return None
        covered.update(cells);spans.append((y0,x0,y1-1,x1-1))
    if len(covered)!=rows*cols:return None
    return xs,ys,spans

def raster(page,dpi,used):
    from document_studio import raster
    return raster(page,dpi,used)

def word_layout(doc,opts,auto_report=None):
    from docx import Document
    from docx.shared import Inches,Pt
    from docx.enum.section import WD_SECTION_START, WD_ORIENT
    from docx.enum.table import WD_ROW_HEIGHT_RULE
    from document_word import styled_run
    d=Document()
    text_total=image_total=images=cells=ocr_pixels=0;selected=ids(opts,len(doc))
    if len(selected)>30:raise ValueError('Word limit: 30 pages')
    for index,i in enumerate(selected):
        p=doc[i]
        if p.rotation:p.remove_rotation()
        scan_text=None;scan_lines=[]
        if auto_report is not None:
            native=clean(p.get_text(sort=True)).strip()
            if not native and (p.get_image_info() or p.get_drawings()):
                from extra_engine import OCR_LANGS
                lang=opts.get('lang','eng')
                if lang not in OCR_LANGS:raise ValueError('Unsupported OCR language')
                pix,ocr_pixels=raster(p,integer(opts.get('dpi',200),150,300),ocr_pixels)
                with fitz.open(stream=pix.pdfocr_tobytes(language=lang,tessdata=fitz.get_tessdata()),filetype='pdf') as scanned:
                    scan_text=clean(scanned[0].get_text(sort=True)).strip()
                    scan_lines=[line for block in scanned[0].get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES,sort=True)['blocks'] for line in block.get('lines',[]) if clean(''.join(span['text'] for span in line['spans'])).strip()]
                if not scan_text:raise ValueError(f'No OCR text on page {i+1}; use visual Word copy')
            auto_report.append({'source_page':i+1,'mode':'ocr-text' if scan_text is not None else 'native-layout' if native or p.get_image_info() or p.get_drawings() else 'blank','native_characters':len(native),'ocr_characters':len(scan_text or ''),'images':len(p.get_image_info()),'vector_paths':len(p.get_drawings())})
        ts=[] if scan_text is not None else tables(p,opts.get('strategy','lines'),geometry=True); events=[]
        for rect,rows,geometry in ts:events.append((rect.y0,rect.x0,'table',(rows,geometry),rect))
        # Avoid extracting embedded images into RAM until bounding boxes and pixel budget are checked.
        for b in ([] if scan_text is not None else p.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES,sort=True)['blocks']):
            if b['type']!=0:continue
            for line in b['lines']:
                rect=fitz.Rect(line['bbox'])
                if any((rect & tr).get_area()>=.65*max(rect.get_area(),1) for tr,_,__ in ts):continue
                events.append((rect.y0,rect.x0,'line',line,rect))
        for img in ([] if scan_text is not None else p.get_image_info()):
            rect=fitz.Rect(img['bbox']); pixels=img['width']*img['height']
            if not rect.is_empty and pixels>0:
                images+=1
                if images>80 or pixels>16_000_000:raise ValueError('Image budget')
                events.append((rect.y0,rect.x0,'image',None,rect))
        # Vector artwork (icons, logos, charts) is neither text nor an embedded image:
        # render clusters of drawings that are not table borders or backgrounds behind text.
        if scan_text is None:
            occupied=[e[4] for e in events if e[2] in ('table','image')]
            shapes=[fitz.Rect(dr['rect']) for dr in p.get_drawings()]
            shapes=[r for r in shapes if not r.is_empty and min(r.width,r.height)>=2
                    and not any((r & o).get_area()>=.5*r.get_area() for o in occupied)]
            clusters=[]
            for r in shapes:
                hit=next((c for c in clusters if (c+(-4,-4,4,4)).intersects(r)),None)
                if hit is not None:hit.include_rect(r)
                else:clusters.append(fitz.Rect(r))
            merged=True
            while merged:
                merged=False
                for i in range(len(clusters)):
                    for j in range(i+1,len(clusters)):
                        if (clusters[i]+(-4,-4,4,4)).intersects(clusters[j]):
                            clusters[i].include_rect(clusters[j]);del clusters[j];merged=True;break
                    if merged:break
            lines=[e[4] for e in events if e[2]=='line'];page_area=max(p.rect.get_area(),1)
            for rect in clusters:
                rect=rect&p.rect
                # Never duplicate editable text inside the picture, and skip full-page fills.
                if rect.is_empty or rect.get_area()>=.8*page_area or any((rect & l).get_area()>.5 for l in lines):continue
                images+=1
                if images>80:raise ValueError('Image budget')
                events.append((rect.y0,rect.x0,'image',None,rect))
        if not 144<=p.rect.width<=1584 or not 144<=p.rect.height<=1584:raise ValueError('Unsupported Word page size')
        sec=d.sections[0] if index==0 else d.add_section(WD_SECTION_START.NEW_PAGE)
        sec.orientation=WD_ORIENT.LANDSCAPE if p.rect.width>p.rect.height else WD_ORIENT.PORTRAIT
        sec.page_width=Pt(p.rect.width);sec.page_height=Pt(p.rect.height)
        sec.left_margin=sec.right_margin=Pt(min(36,p.rect.width*.08));sec.top_margin=sec.bottom_margin=Pt(min(36,p.rect.height*.08))
        available=(sec.page_width-sec.left_margin-sec.right_margin)/914400
        if index:
            f=d.paragraphs[-1].paragraph_format;f.space_before=f.space_after=Pt(0);f.line_spacing=Pt(1);d.paragraphs[-1].add_run().font.size=Pt(1)
        if scan_text is not None:
            # OCR geometry is approximate: estimate editable font size from recognized line height.
            for line in scan_lines:
                txt=clean(''.join(span['text'] for span in line['spans'])).strip();text_total+=len(txt)
                if text_total>500000:raise ValueError('Text budget')
                size=max(8,min(40,fitz.Rect(line['bbox']).height));par=d.add_paragraph();par.paragraph_format.space_after=Pt(2);run=par.add_run(txt);run.font.name='Liberation Sans';run.font.size=Pt(size)
            continue
        if auto_report is not None and not events:
            d.add_paragraph();continue
        # Explicit opt-in two-column reading order. Full-width blocks split the reading bands.
        reading=opts.get('reading','rows')
        if reading not in ('rows','columns'):raise ValueError('Invalid reading order')
        rowkey=lambda e:(round(e[0],1),e[1],e[2])
        ordered=sorted(events,key=rowkey)
        if reading=='columns':
            mid=p.rect.x0+p.rect.width/2
            broad=[e for e in ordered if e[4].x0<mid-8 and e[4].x1>mid+8]
            narrow=[e for e in ordered if e not in broad]
            columnkey=lambda e:(0 if (e[4].x0+e[4].x1)/2<mid else 1,*rowkey(e))
            ordered=[]
            for separator in broad:
                band=[e for e in narrow if e[0]<separator[0]];ordered.extend(sorted(band,key=columnkey));ordered.append(separator);narrow=[e for e in narrow if e[0]>=separator[0]]
            ordered.extend(sorted(narrow,key=columnkey))
        last_bottom=sec.top_margin.pt
        for _,__,kind,obj,rect in ordered:
            gap=max(0,min(48,rect.y0-last_bottom-3)) if auto_report is not None and reading=='rows' else 0
            last_bottom=max(last_bottom,rect.y1)
            if gap>3 and kind in ('table','image'):
                spacer=d.add_paragraph();spacer.paragraph_format.space_before=spacer.paragraph_format.space_after=Pt(0);spacer.paragraph_format.line_spacing=Pt(gap);spacer.add_run().font.size=Pt(1)
            if kind=='table':
                obj,rectangles=obj
                cells+=sum(len(r) for r in obj)
                if cells>50000:raise ValueError('Cell budget')
                t=d.add_table(rows=len(obj),cols=max(map(len,obj)));t.style='Table Grid';t.autofit=False
                width=min(available,max(.4,rect.width/72));geometry=table_geometry(rectangles,len(obj),len(t.columns))
                if geometry:
                    xs,ys,spans=geometry;widths=[Inches(width*(b-a)/(xs[-1]-xs[0])) for a,b in zip(xs,xs[1:])]
                else:widths=[Inches(width/len(t.columns))]*len(t.columns)
                for ci,col in enumerate(t.columns):col.width=widths[ci]
                for row in t.rows:
                    for ci,cell in enumerate(row.cells):cell.width=widths[ci]
                if geometry:
                    if auto_report is not None:
                        for ri,row in enumerate(t.rows):row.height=Pt(max(6,min(120,ys[ri+1]-ys[ri])));row.height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST
                    for ri,ci,er,ec in spans:
                        cell=t.cell(ri,ci)
                        if (ri,ci)!=(er,ec):cell=cell.merge(t.cell(er,ec))
                        cell.text=obj[ri][ci]
                else:
                    for ri,row in enumerate(obj):
                        for ci,val in enumerate(row):t.cell(ri,ci).text=val
            elif kind=='line':
                par=d.add_paragraph();par.paragraph_format.space_after=Pt(2);par.paragraph_format.space_before=Pt(gap)
                for s in obj['spans']:
                    txt=clean(s['text']);text_total+=len(txt)
                    if text_total>500000:raise ValueError('Text budget')
                    styled_run(par,{**s,'text':txt,'size':max(6,min(48,s['size']))})
            else:
                # Render just the visible region. This preserves visible image appearance, not original image bytes.
                clip=rect & p.rect
                if clip.is_empty:continue
                pixels=math.ceil(clip.width*2)*math.ceil(clip.height*2)
                if pixels>4_000_000:raise ValueError('Image region too large')
                pix=p.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,alpha=False,colorspace=fitz.csRGB)
                image_total+=len(pix.samples)
                if image_total>64_000_000:raise ValueError('Image budget')
                d.add_picture(io.BytesIO(pix.tobytes('png')),width=Inches(min(available,max(.2,clip.width/72))))
    if not (d.tables or d.inline_shapes or any(p.text.strip() for p in d.paragraphs)):raise ValueError('No recoverable content; use OCR')
    b=io.BytesIO();d.save(b);return bounded(b.getvalue(),'reconstructed.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document')

def excel_tables(doc,opts):
    # Application conversion implementation; extracted cells intentionally remain literal strings.
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    w=Workbook();w.remove(w.active);count=cells=0
    for i in ids(opts,len(doc)):
        p=doc[i]
        if p.rotation:p.remove_rotation()
        for _,rows in tables(p,opts.get('strategy','lines')):
            count+=1
            if count>100:raise ValueError('Table limit')
            ws=w.create_sheet(f'P{i+1}_T{count}');widths={}
            for r,row in enumerate(rows,1):
                for c,value in enumerate(row,1):
                    cells+=1
                    if cells>100000 or len(value)>32767:raise ValueError('Cell limit')
                    cell=ws.cell(r,c,value);cell.data_type='s';cell.alignment=Alignment(vertical='top',wrap_text=True)
                    if r==1:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='203E61')
                    widths[c]=max(widths.get(c,8),min(45,max(map(len,value.splitlines()),default=0)+2))
            for c,width in widths.items():ws.column_dimensions[get_column_letter(c)].width=width
            ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
    if not count:raise ValueError('No tables found; try text strategy or OCR')
    b=io.BytesIO();w.save(b);return bounded(b.getvalue(),'tables.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

def powerpoint(doc,opts):
    from pptx import Presentation
    from pptx.util import Inches
    selected=ids(opts,len(doc));dpi=integer(opts.get('dpi',144),72,200)
    if len(selected)>30:raise ValueError('Slide limit 30')
    p=Presentation();p.slide_width=Inches(13.333);p.slide_height=Inches(7.5);used=0
    for i in selected:
        pix,used=raster(doc[i],dpi,used);s=p.slides.add_slide(p.slide_layouts[6]);ratio=min(p.slide_width/pix.width,p.slide_height/pix.height);w,h=int(pix.width*ratio),int(pix.height*ratio)
        s.shapes.add_picture(io.BytesIO(pix.tobytes('png')),(p.slide_width-w)//2,(p.slide_height-h)//2,width=w,height=h)
    b=io.BytesIO();p.save(b);return bounded(b.getvalue(),'pages.pptx','application/vnd.openxmlformats-officedocument.presentationml.presentation')

def number(opts,key,lo,hi,default=None):
    n=opts.get(key,default)
    if isinstance(n,bool) or not isinstance(n,(int,float)) or not math.isfinite(n) or not lo<=n<=hi:raise ValueError('Invalid '+key)
    return n

def annotate(doc,opts,image=None):
    from document_studio import pdf_bytes
    selected=ids(opts,len(doc));x=number(opts,'x',0,99,10)/100;y=number(opts,'y',0,99,10)/100;w=number(opts,'width',1,100,50)/100;h=number(opts,'height',1,100,15)/100
    if x+w>1.00001 or y+h>1.00001:raise ValueError('Overlay outside page')
    if image is not None:
        with Image.open(io.BytesIO(image)) as im:
            if im.format not in ('PNG','JPEG') or im.width*im.height>8_000_000:raise ValueError('Image format or size')
            im.load();buf=io.BytesIO();im.convert('RGBA').save(buf,format='PNG');image=buf.getvalue()
    else:
        text=opts.get('text','');kind=opts.get('kind','text');size=number(opts,'size',6,72,14)
        if not isinstance(text,str) or not 1<=len(text)<=300 or clean(text)!=text or kind not in ('text','note','highlight'):raise ValueError('Invalid annotation')
        path=ImageFont.truetype('DejaVuSans.ttf',12).path;font=fitz.Font(fontfile=path)
        if kind=='text' and any(not font.has_glyph(ord(c)) for c in text if c not in '\n\r'):raise ValueError('Unsupported glyph')
    for i in selected:
        p=doc[i]
        if p.rotation:p.remove_rotation()
        r=p.rect;box=fitz.Rect(r.width*x,r.height*y,r.width*(x+w),r.height*(y+h))
        if image is not None:p.insert_image(box,stream=image,keep_proportion=True,overlay=True)
        elif kind=='text':
            p.insert_font(fontname='NovaOverlay',fontfile=path)
            if p.insert_textbox(box,text,fontname='NovaOverlay',fontsize=size,color=(0.1,.2,.35),overlay=True)<0:raise ValueError('Text does not fit')
        elif kind=='note':p.add_text_annot(box.tl,text)
        else:
            a=p.add_rect_annot(box);a.set_colors(stroke=(1,.8,0),fill=(1,.9,.1));a.set_opacity(.25);a.set_info(content=text);a.update()
    return bounded(pdf_bytes(doc),'annotated.pdf','application/pdf')

def batch(raw,opts):
    from document_studio import office,FAMILIES
    target=opts.get('target','.pdf');out=io.BytesIO();total=0
    with zipfile.ZipFile(io.BytesIO(raw)) as src,zipfile.ZipFile(out,'w',zipfile.ZIP_STORED) as dest:
        entries=src.infolist()
        if not 1<=len(entries)<=5:raise ValueError('Choose 1–5 Office files')
        names=set();expanded=0
        for i in entries:
            name=i.filename;ext=pathlib.Path(name).suffix.lower();mode=(i.external_attr>>16)&0o170000
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,60}\.[A-Za-z0-9]{3,4}',name) or ext not in FAMILIES or i.flag_bits&1 or mode not in (0,stat.S_IFREG) or name.casefold() in names:raise ValueError('Unsafe batch item')
            names.add(name.casefold());expanded+=i.file_size
            if expanded>LIMIT or i.file_size<1:raise ValueError('Batch input limit')
        for k,i in enumerate(entries,1):
            ext=pathlib.Path(i.filename).suffix.lower();data,_,_=office(src.read(i),dict(opts,source=ext),'office-export' if target=='.pdf' else 'office-format');total+=len(data)
            if total>OUT-10000:raise ValueError('Batch output limit')
            dest.writestr(f'{k:02}-{pathlib.Path(i.filename).stem}{target}',data)
    return bounded(out.getvalue(),'office-batch.zip','application/zip')

def convert(action,raw,opts):
    if action=='office-batch':return batch(raw,opts)
    image=None
    if action=='stamp-image':
        size=integer(opts.get('pdf_bytes'),1,len(raw)-1);raw,image=raw[:size],raw[size:]
        if len(image)>5*1024*1024:raise ValueError('Image limit')
    if not raw.startswith(b'%PDF-'):raise ValueError('Invalid PDF')
    with fitz.open(stream=raw,filetype='pdf') as doc:
        if doc.needs_pass or not 1<=len(doc)<=PAGES:raise ValueError('Invalid or encrypted PDF')
        if action=='word-layout':return word_layout(doc,opts)
        if action=='excel-tables':return excel_tables(doc,opts)
        if action=='powerpoint':return powerpoint(doc,opts)
        if action in ('annotate','stamp-image'):return annotate(doc,opts,image)
        if action=='thumbnails':
            if len(doc)>30:raise ValueError('Organizer limit 30 pages')
            items=[]
            for p in doc:
                scale=min(180/p.rect.width,240/p.rect.height,1);pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False,colorspace=fitz.csRGB)
                items.append({'page':p.number+1,'jpeg':base64.b64encode(pix.tobytes('jpeg',jpg_quality=75)).decode('ascii')})
            return bounded(json.dumps(items).encode(),'thumbnails.json','application/json')
        if action=='image-optimize':
            from document_studio import pdf_bytes
            profile=opts.get('preset','balanced');settings={'small':(120,55),'balanced':(150,75),'print':(220,88)}
            if profile not in settings:raise ValueError('Invalid preset')
            dpi,quality=settings[profile];before=[p.get_text() for p in doc]
            seen=set();pixels=0
            for p in doc:
                for info in p.get_images(full=True):
                    if info[0] in seen:continue
                    seen.add(info[0]);count=info[2]*info[3];pixels+=count
                    if count>32_000_000 or pixels>96_000_000 or len(seen)>200:raise ValueError('Embedded image budget')
            doc.rewrite_images(dpi_threshold=round(dpi*1.4),dpi_target=dpi,quality=quality,lossless=True,lossy=True,bitonal=False)
            data=pdf_bytes(doc)
            with fitz.open(stream=data,filetype='pdf') as check:
                if [p.get_text() for p in check]!=before:raise ValueError('Text preservation check failed')
            return bounded(data if len(data)<len(raw) else raw,'image-optimized.pdf','application/pdf')
    raise ValueError('Unsupported operation')
