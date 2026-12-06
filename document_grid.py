"""V28 local-only grid preview, bounded atomic multi-cell edits and Unicode PDF replacement."""
import io, json, pathlib, re, tempfile, zipfile, unicodedata
from collections import Counter
from lxml import etree as ET
import fitz
from PIL import ImageFont
from document_next import S,R,W,XML,q,parse,member,package_edit,text
from document_edit import open_pdf,no_signed_or_xfa,single_page,result_json
from office_guard import validate
from pdf_local import bounded,LIMIT
ACTIONS={'xlsx-grid','xlsx-grid-save','replace-unicode','docx-replace'}

def workbook_grid(raw,opts):
    if opts.get('source')!='.xlsx':raise ValueError('XLSX required')
    with tempfile.TemporaryDirectory() as td:
        f=pathlib.Path(td)/'grid.xlsx';f.write_bytes(raw);validate(f)
        with zipfile.ZipFile(f) as z:
            if z.testzip():raise ValueError('Damaged workbook')
            book=parse(z.read('xl/workbook.xml'));sheets=book.findall('.//'+q(S,'sheet'))
            if not 1<=len(sheets)<=20:raise ValueError('Sheet limit: 20')
            shared=[]
            if 'xl/sharedStrings.xml' in z.namelist():
                shared=[''.join(t.text or '' for t in si.iter(q(S,'t'))) for si in parse(z.read('xl/sharedStrings.xml')).findall(q(S,'si'))]
            protection=book.find(q(S,'workbookProtection'))
            readonly=(protection is not None and bool(protection.attrib or len(protection))) or 'xl/calcChain.xml' in z.namelist() or any(n.lower().startswith(('xl/charts/','xl/pivotcache/','xl/pivottables/','xl/tables/')) or 'signature' in n.lower() for n in z.namelist())
            readonly=readonly or any(any(e.tag==q(S,'f') for e in parse(z.read(n)).iter()) for n in z.namelist() if n.startswith('xl/worksheets/') and n.endswith('.xml'))
            result=[]
            for sheet in sheets:
                name=sheet.get('name');path=member(z,'xl/workbook.xml',sheet.get(q(R,'id')),'worksheet');root=parse(z.read(path));cells={}
                sheet_readonly=readonly or root.find(q(S,'sheetProtection')) is not None or root.find(q(S,'mergeCells')) is not None
                for c in root.findall('.//'+q(S,'c')):
                    ref=c.get('r','');m=re.fullmatch(r'([A-L])([1-9]|1[0-9]|20)',ref)
                    if not m:continue
                    if ref in cells:raise ValueError('Duplicate cell')
                    typ=c.get('t','n');v=c.findtext(q(S,'v')) or '';formula=c.findtext(q(S,'f'))
                    if formula is not None:v='='+formula
                    elif typ=='s':
                        if not v.isdigit() or int(v)>=len(shared):raise ValueError('Invalid shared string')
                        v=shared[int(v)]
                    elif typ=='inlineStr':v=''.join(t.text or '' for t in c.iter(q(S,'t')))
                    editable=(not sheet_readonly and formula is None and typ in ('n','s','inlineStr','str','b') and len(v)<=300 and all(ord(x)>=32 for x in v))
                    cells[ref]={'value':v[:300],'kind':'number' if typ=='n' and v and formula is None else 'text','editable':editable}
                allowed={'sheetPr','dimension','sheetViews','sheetFormatPr','cols','sheetData','pageMargins','pageSetup','printOptions','headerFooter'}
                named=book.find(q(S,'definedNames'))
                can_create=not sheet_readonly and (named is None or not len(named)) and root.find(q(S,'dimension')) is not None and all(e.tag in {q(S,k) for k in allowed} for e in root)
                result.append({'name':name,'cells':cells,'readOnly':bool(sheet_readonly),'canCreate':bool(can_create)})
    return result_json({'sheets':result,'rows':20,'columns':12},'workbook-grid.json')

def save_grid(raw,opts):
    if opts.get('source')!='.xlsx':raise ValueError('XLSX required')
    edits=opts.get('edits');sheet=text(opts,'sheet',31)
    if not isinstance(edits,list) or not 1<=len(edits)<=8:raise ValueError('One to eight edits required')
    seen=set();data=raw
    for edit in edits:
        if not isinstance(edit,dict) or set(edit)!= {'cell','value','valueType'}:raise ValueError('Invalid edit')
        ref=edit['cell']
        if not isinstance(ref,str) or not re.fullmatch(r'[A-L](?:[1-9]|1[0-9]|20)',ref) or ref in seen:raise ValueError('Invalid or duplicate cell')
        seen.add(ref)
        data=package_edit(data,dict(edit,source='.xlsx',sheet=sheet),'xlsx-cell')[0]
        if len(data)>LIMIT:raise ValueError('Intermediate size limit')
    return bounded(data,'edited-grid.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

def latin_text(opts,key):
    s=text(opts,key,100)
    # No shaping, combining marks, bidi controls, or unsupported scripts in this simple editor.
    if any(not (32<=ord(c)<=126 or (0x00A1<=ord(c)<=0x024F or 0x0370<=ord(c)<=0x052F) and unicodedata.category(c)[0] in ('L','N','P','S')) for c in s):raise ValueError('Latin, Greek and Cyrillic letters supported; no complex scripts')
    return s

def replace_unicode(raw,opts):
    from document_studio import pdf_bytes
    old=latin_text(opts,'find');new=latin_text(opts,'replacement')
    with open_pdf(raw) as d:
        no_signed_or_xfa(d);p=single_page(d,opts)
        if old==new or p.rotation or p.cropbox!=p.mediabox or any(a.type[0]==fitz.PDF_ANNOT_REDACT for a in p.annots() or []):raise ValueError('Unrotated uncropped page required')
        spans=[s for b in p.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks'] if b['type']==0 for l in b['lines'] if tuple(l['dir'])==(1.,0.) for s in l['spans']]
        matches=[s for s in spans if s['text']==old];before=p.get_text()
        if len(matches)!=1 or before.count(old)!=1:raise ValueError('Unique exact span required')
        s=matches[0];r=fitz.Rect(s['bbox']);size=s['size'];origin=fitz.Point(s['origin'])
        face='DejaVuSans'+('-BoldOblique' if s['flags']&16 and s['flags']&2 else '-Bold' if s['flags']&16 else '-Oblique' if s['flags']&2 else '')+'.ttf'
        path=ImageFont.truetype(face,12).path;font=fitz.Font(fontfile=path)
        if not 6<=size<=72 or any(not font.has_glyph(ord(c)) for c in new) or font.text_length(new,fontsize=size)>r.width+.1:raise ValueError('Replacement does not fit or glyph unsupported')
        if any((r & fitz.Rect(a['bbox'])).get_area()>.01 for a in spans if a is not s) or any((r & fitz.Rect(a['bbox'])).get_area()>.01 for a in p.get_image_info()) or any((r & a.rect).get_area()>.01 for a in list(p.widgets() or [])+list(p.annots() or [])) or any((r & link['from']).get_area()>.01 for link in p.get_links()):raise ValueError('Overlapping content')
        if origin.y-font.ascender*size<0 or origin.y-font.descender*size>p.rect.height:raise ValueError('Replacement outside page')
        color=tuple(((s['color']>>shift)&255)/255 for shift in (16,8,0))
        p.add_redact_annot(r,fill=False,cross_out=False);p.apply_redactions(images=0,graphics=0,text=0)
        p.insert_font(fontname='NovaUnicodeEdit',fontfile=path);p.insert_text(origin,new,fontname='NovaUnicodeEdit',fontsize=size,color=color)
        after=p.get_text();expected=before.replace(old,new,1)
        if new not in after or Counter(after.replace('\n',''))!=Counter(expected.replace('\n','')):raise ValueError('Text verification failed')
        return bounded(pdf_bytes(d),'edited-unicode.pdf','application/pdf')

def replace_docx(raw,opts):
    if opts.get('source')!='.docx':raise ValueError('DOCX only')
    old=text(opts,'find',300);new=text(opts,'replacement',300)
    if old==new or len(new)>len(old):raise ValueError('Replacement no longer than original required')
    with tempfile.TemporaryDirectory() as td:
        f=pathlib.Path(td)/'input.docx';f.write_bytes(raw);validate(f)
        with zipfile.ZipFile(f) as z:
            if z.testzip() or any('signature' in n.lower() for n in z.namelist()):raise ValueError('Damaged or signed archive')
            if 'word/settings.xml' in z.namelist():
                settings=parse(z.read('word/settings.xml'))
                if any(e.tag in (q(W,'documentProtection'),q(W,'writeProtection'),q(W,'trackRevisions')) for e in settings.iter()):raise ValueError('Protected or tracked document')
            name='word/document.xml';root=parse(z.read(name));body=root.find(q(W,'body'))
            if body is None:raise ValueError('Missing body')
            # Conservative: skip documents with fields or revision markup rather than modify field results or tracked text.
            if any(e.tag in {q(W,x) for x in ('fldChar','fldSimple','instrText','ins','del','moveFrom','moveTo','sdt')} for e in body.iter()):raise ValueError('Fields, tracked revisions or content controls unsupported')
            matches=[e for e in body.iter(q(W,'t')) if e.text==old and e.getparent().tag==q(W,'r') and all(c.tag in (q(W,'rPr'),q(W,'t')) for c in e.getparent()) and len(e.getparent().findall(q(W,'t')))==1 and e.getparent().getparent().tag==q(W,'p')]
            if len(matches)!=1 or sum((e.text or '').count(old) for e in body.iter(q(W,'t')))!=1:raise ValueError('Unique complete text run required')
            matches[0].text=new;matches[0].set(q(XML,'space'),'preserve')
            out=io.BytesIO()
            with zipfile.ZipFile(out,'w') as o:
                for i in z.infolist():o.writestr(i,ET.tostring(root,encoding='UTF-8',xml_declaration=True) if i.filename==name else z.read(i))
        data=out.getvalue();f.write_bytes(data);validate(f)
        with zipfile.ZipFile(f) as z:
            if z.testzip():raise ValueError('Output CRC failure')
        return bounded(data,'edited-word.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document')

def convert(action,raw,opts):
    if action=='docx-replace':return replace_docx(raw,opts)
    if action=='xlsx-grid':return workbook_grid(raw,opts)
    if action=='xlsx-grid-save':return save_grid(raw,opts)
    if action=='replace-unicode':return replace_unicode(raw,opts)
    raise ValueError('Unknown action')
