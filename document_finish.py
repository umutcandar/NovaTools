"""V25 local-only document operations. No production sandbox or exact editable layout promise."""
import io, math, json, zipfile
import fitz
from pdf_local import bounded, integer, OUT, PAGES
ACTIONS={'word-facsimile','powerpoint-text','crop-pages','split-groups','office-combine'}

def visual_word(doc,opts):
    from docx import Document
    from docx.enum.section import WD_SECTION_START
    from docx.shared import Pt
    from document_studio import raster
    from document_pro import ids
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d=Document(); selected=ids(opts,len(doc)); dpi=integer(opts.get('dpi',144),72,200);used=0
    if len(selected)>30:raise ValueError('30 page limit')
    for k,i in enumerate(selected):
        page=doc[i];w,h=page.rect.width,page.rect.height
        if not 72<=w<=1584 or not 72<=h<=1584:raise ValueError('Unsupported Word paper size')
        sec=d.sections[0] if k==0 else d.add_section(WD_SECTION_START.NEW_PAGE)
        sec.page_width=Pt(w);sec.page_height=Pt(h)
        sec.left_margin=sec.right_margin=sec.top_margin=sec.bottom_margin=Pt(0)
        sec.header_distance=sec.footer_distance=Pt(0)
        pix,used=raster(page,dpi,used)
        p=d.add_paragraph();f=p.paragraph_format;f.space_after=f.space_before=Pt(0);f.line_spacing=1;f.keep_with_next=False;f.keep_together=True
        # Leave a little room for the paragraph and section break markers in Word.
        r=p.add_run();r.font.size=Pt(1);r.add_picture(io.BytesIO(pix.tobytes('png')),width=Pt(w*min(1,(h-5)/h)),height=Pt(h-5))
        if k:
            # Section break paragraph belongs to previous section; minimize its height.
            prev=d.paragraphs[-2];prev.paragraph_format.space_before=prev.paragraph_format.space_after=Pt(0);prev.paragraph_format.line_spacing=Pt(1)
            prev.add_run().font.size=Pt(1)
    b=io.BytesIO();d.save(b);return bounded(b.getvalue(),'visual-pages.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document')

def editable_slides(doc,opts):
    from pptx import Presentation
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_AUTO_SIZE
    from document_pro import ids,clean
    selected=ids(opts,len(doc));p=Presentation();p.slide_width=Pt(960);p.slide_height=Pt(540);count=0
    if len(selected)>30:raise ValueError('30 slide limit')
    for i in selected:
        page=doc[i]
        if page.rotation:page.remove_rotation()
        scale=min(960/page.rect.width,540/page.rect.height); ox=(960-page.rect.width*scale)/2;oy=(540-page.rect.height*scale)/2
        slide=p.slides.add_slide(p.slide_layouts[6]);bg=slide.background.fill;bg.solid();bg.fore_color.rgb=RGBColor(255,255,255)
        for block in page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES,sort=True)['blocks']:
            if block['type']!=0:continue
            for line in block['lines']:
                if abs(line['dir'][0]-1)>.01 or abs(line['dir'][1])>.01:continue
                for s in line['spans']:
                    txt=clean(s['text']);r=fitz.Rect(s['bbox']) & page.rect
                    if not txt.strip() or r.is_empty:continue
                    count+=1
                    if count>6000:raise ValueError('Text box limit')
                    x=ox+r.x0*scale;y=oy+r.y0*scale;w=min(960-x,max(2,r.width*scale*1.08));h=min(540-y,max(2,r.height*scale*1.25))
                    if w<=0 or h<=0:continue
                    box=slide.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h));tf=box.text_frame;tf.word_wrap=False;tf.auto_size=MSO_AUTO_SIZE.NONE
                    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
                    par=tf.paragraphs[0];run=par.add_run();run.text=txt;font=run.font;font.name='Arial';font.size=Pt(max(1,min(150,s['size']*scale)));font.bold=bool(s['flags']&16);font.italic=bool(s['flags']&2);font.color.rgb=RGBColor.from_string(f"{s['color'] & 0xffffff:06X}")
    if not count:raise ValueError('No horizontal selectable text; use image slides or OCR')
    b=io.BytesIO();p.save(b);return bounded(b.getvalue(),'editable-text.pptx','application/vnd.openxmlformats-officedocument.presentationml.presentation')

def split_groups(doc,opts):
    from document_studio import order_spec,pdf_bytes
    value=opts.get('groups')
    if not isinstance(value,str) or not 1<=len(value)<=1000:raise ValueError('Invalid groups')
    groups=value.split(';')
    if not 1<=len(groups)<=30:raise ValueError('Group limit')
    b=io.BytesIO();total=pages=0
    with zipfile.ZipFile(b,'w',zipfile.ZIP_STORED) as z:
        for k,g in enumerate(groups,1):
            selected=order_spec(g,len(doc));pages+=len(selected)
            if pages>PAGES:raise ValueError('Combined page limit')
            with fitz.open() as out:
                for i in selected:out.insert_pdf(doc,from_page=i,to_page=i)
                data=pdf_bytes(out)
            total+=len(data)
            if total>OUT-10000:raise ValueError('Output limit')
            z.writestr(f'part-{k:02}.pdf',data)
    return bounded(b.getvalue(),'pdf-parts.zip','application/zip')

def crop(doc,opts):
    from document_pro import ids,number
    from document_studio import pdf_bytes
    left,top,right,bottom=[number(opts,k,0,49,0)/100 for k in ('left','top','right','bottom')]
    for i in ids(opts,len(doc)):
        p=doc[i]
        if p.rotation:p.remove_rotation()
        r=p.cropbox;new=fitz.Rect(r.x0+r.width*left,r.y0+r.height*top,r.x1-r.width*right,r.y1-r.height*bottom)
        if new.width<12 or new.height<12:raise ValueError('Crop too small')
        p.set_cropbox(new)
    return bounded(pdf_bytes(doc),'cropped.pdf','application/pdf')

def combine_office(raw,opts):
    from document_pro import batch
    from document_studio import pdf_bytes
    data,_,_=batch(raw,dict(opts,target='.pdf'))
    with zipfile.ZipFile(io.BytesIO(data)) as z,fitz.open() as out:
        for name in z.namelist():
            with fitz.open(stream=z.read(name),filetype='pdf') as doc:
                if len(out)+len(doc)>PAGES:raise ValueError('Combined page limit')
                out.insert_pdf(doc)
        return bounded(pdf_bytes(out),'combined-office.pdf','application/pdf')

def convert(action,raw,opts):
    if action=='office-combine':return combine_office(raw,opts)
    if not raw.startswith(b'%PDF-'):raise ValueError('Invalid PDF')
    with fitz.open(stream=raw,filetype='pdf') as doc:
        if doc.needs_pass or not 1<=len(doc)<=PAGES:raise ValueError('Invalid or encrypted PDF')
        return {'word-facsimile':visual_word,'powerpoint-text':editable_slides,'crop-pages':crop,'split-groups':split_groups}[action](doc,opts)
