"""V29 local-only bounded worksheet insertion and slide text editor."""
import io, pathlib, re, tempfile, zipfile
from lxml import etree as ET
from document_next import S,P,A,R,q,parse,member,text,package_edit
from document_grid import workbook_grid,save_grid
from document_edit import result_json
from office_guard import validate
from pdf_local import bounded,LIMIT
import json
ACTIONS={'xlsx-grid-expand','pptx-grid','pptx-grid-save','pdf-span-list'}

def pack(z,updates):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as dest:
        for i in z.infolist():dest.writestr(i,updates.get(i.filename,z.read(i)))
    return out.getvalue()

def checked(f,raw):
    f.write_bytes(raw);validate(f)
    with zipfile.ZipFile(f) as z:
        if z.testzip() or any('signature' in n.lower() for n in z.namelist()):raise ValueError('Damaged or signed archive')

def cellpos(ref):
    m=re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]{0,6})',ref or '')
    if not m:raise ValueError('Invalid cell reference')
    col=0
    for c in m[1]:col=col*26+ord(c)-64
    row=int(m[2])
    if col>16384 or row>1048576:raise ValueError('Cell outside Excel range')
    return row,col

def refname(row,col):
    s=''
    while col:col,r=divmod(col-1,26);s=chr(65+r)+s
    return s+str(row)

def expand_grid(raw,opts):
    if opts.get('source')!='.xlsx':raise ValueError('XLSX required')
    edits=opts.get('edits');sheet=text(opts,'sheet',31)
    if not isinstance(edits,list) or not 1<=len(edits)<=8:raise ValueError('One to eight edits required')
    seen=set()
    for e in edits:
        if not isinstance(e,dict) or set(e)!= {'cell','value','valueType'} or not isinstance(e['cell'],str) or not re.fullmatch(r'[A-L](?:[1-9]|1[0-9]|20)',e['cell']) or e['cell'] in seen:raise ValueError('Invalid edit')
        seen.add(e['cell'])
    model=json.loads(workbook_grid(raw,opts)[0]);matches=[s for s in model['sheets'] if s['name']==sheet]
    if len(matches)!=1 or matches[0]['readOnly']:raise ValueError('Read-only sheet')
    missing=seen-set(matches[0]['cells'])
    if not missing:return save_grid(raw,opts)
    if not matches[0]['canCreate']:raise ValueError('Worksheet insertion unsupported')
    with tempfile.TemporaryDirectory() as tmp:
        f=pathlib.Path(tmp)/'input.xlsx';checked(f,raw)
        with zipfile.ZipFile(f) as z:
            book=parse(z.read('xl/workbook.xml'));sh=[x for x in book.findall('.//'+q(S,'sheet')) if x.get('name')==sheet][0]
            path=member(z,'xl/workbook.xml',sh.get(q(R,'id')),'worksheet');root=parse(z.read(path))
            # Insertion only in plain sheets, with no ranges whose meaning might change.
            allowed={'sheetPr','dimension','sheetViews','sheetFormatPr','cols','sheetData','pageMargins','pageSetup','printOptions','headerFooter'}
            if any(e.tag not in {q(S,k) for k in allowed} for e in root):raise ValueError('Structured worksheet insertion unsupported')
            if book.find(q(S,'definedNames')) is not None and len(book.find(q(S,'definedNames'))):raise ValueError('Named ranges unsupported for insertion')
            sd=root.find(q(S,'sheetData'));dim=root.find(q(S,'dimension'))
            if sd is None or dim is None:raise ValueError('Missing worksheet structure')
            rows={};prev=0;positions=[]
            for row in sd:
                if row.tag!=q(S,'row') or not row.get('r','').isdigit():raise ValueError('Invalid row')
                r=int(row.get('r'))
                if not prev<r<=1048576:raise ValueError('Unordered rows')
                rows[r]=row;prev=r;pc=0
                for c in row:
                    if c.tag!=q(S,'c'):raise ValueError('Unsupported row content')
                    rr,col=cellpos(c.get('r'))
                    if rr!=r or col<=pc:raise ValueError('Unordered cells')
                    pc=col;positions.append((rr,col))
            for ref in sorted(missing,key=cellpos):
                r,col=cellpos(ref);row=rows.get(r)
                if row is None:
                    row=ET.Element(q(S,'row'),r=str(r));index=next((i for i,e in enumerate(sd) if int(e.get('r'))>r),len(sd));sd.insert(index,row);rows[r]=row
                if 'spans' in row.attrib:del row.attrib['spans']
                index=next((i for i,e in enumerate(row) if cellpos(e.get('r'))[1]>col),len(row));row.insert(index,ET.Element(q(S,'c'),r=ref,t='n'));positions.append((r,col))
            positions.extend(cellpos(p) for p in dim.get('ref','').split(':'))
            r1,c1=min(r for r,c in positions),min(c for r,c in positions);r2,c2=max(r for r,c in positions),max(c for r,c in positions)
            a,b=refname(r1,c1),refname(r2,c2);dim.set('ref',a if a==b else a+':'+b)
            seeded=pack(z,{path:ET.tostring(root,encoding='UTF-8',xml_declaration=True)})
        if len(seeded)>LIMIT:raise ValueError('Intermediate size limit')
        checked(f,seeded)
    return save_grid(seeded,opts)

def slide_grid(raw,opts,save=False):
    if opts.get('source')!='.pptx':raise ValueError('PPTX required')
    with tempfile.TemporaryDirectory() as tmp:
        f=pathlib.Path(tmp)/'input.pptx';checked(f,raw)
        with zipfile.ZipFile(f) as z:
            pres=parse(z.read('ppt/presentation.xml'));slides=pres.findall('.//'+q(P,'sldId'))
            if not 1<=len(slides)<=30:raise ValueError('Slide limit: 30')
            idx=opts.get('slide','1')
            if not isinstance(idx,str) or not re.fullmatch(r'[1-9][0-9]?',idx) or int(idx)>len(slides):raise ValueError('Invalid slide')
            paths=[member(z,'ppt/presentation.xml',slide.get(q(R,'id')),'slide') for slide in slides]
            if len(set(paths))!=len(paths):raise ValueError('Duplicate slide reference')
            if any(parse(z.read(p)).get('show') in ('0','false') for p in paths):raise ValueError('Hidden slides unsupported: preview order may differ')
            path=paths[int(idx)-1];root=parse(z.read(path));runs=[]
            # Only direct ordinary shape text, not tables, charts, notes, grouped shapes or fields.
            for shape in root.findall('./'+q(P,'cSld')+'/'+q(P,'spTree')+'/'+q(P,'sp')):
                label=shape.find('./'+q(P,'nvSpPr')+'/'+q(P,'cNvPr'));name=label.get('name','') if label is not None else ''
                for t in shape.findall('./'+q(P,'txBody')+'/'+q(A,'p')+'/'+q(A,'r')+'/'+q(A,'t')):
                    v=t.text or ''
                    if v and len(v)<=200 and all(ord(c)>=32 for c in v):runs.append((t,name[:80]))
            if len(runs)>100:raise ValueError('Slide text run limit: 100')
            if not save:return result_json({'slideCount':len(slides),'slide':int(idx),'runs':[{'id':i,'shape':name,'value':t.text} for i,(t,name) in enumerate(runs)]},'slide-grid.json')
            edits=opts.get('edits');seen=set()
            if not isinstance(edits,list) or not 1<=len(edits)<=8:raise ValueError('One to eight edits required')
            for edit in edits:
                if not isinstance(edit,dict) or set(edit)!= {'id','value'}:raise ValueError('Invalid edit')
                i=edit['id']
                if type(i) is not int or i in seen or not 0<=i<len(runs):raise ValueError('Invalid or duplicate run')
                seen.add(i);t=runs[i][0];v=text(edit,'value',200)
                if len(v)>len(t.text):raise ValueError('Replacement longer than original')
                t.text=v
            data=pack(z,{path:ET.tostring(root,encoding='UTF-8',xml_declaration=True)})
        checked(f,data)
    return bounded(data,'edited-slides.pptx','application/vnd.openxmlformats-officedocument.presentationml.presentation')

def pdf_spans(raw,opts):
    import fitz
    from document_edit import open_pdf,no_signed_or_xfa,single_page
    from document_grid import latin_text
    with open_pdf(raw) as d:
        no_signed_or_xfa(d);p=single_page(d,opts)
        if p.rotation or p.cropbox!=p.mediabox or any(a.type[0]==fitz.PDF_ANNOT_REDACT for a in p.annots() or []):raise ValueError('Unrotated uncropped page without pending redactions required')
        before=p.get_text();spans=[]
        for b in p.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
            if b['type']!=0:continue
            for line in b['lines']:
                if tuple(line['dir'])!=(1.,0.):continue
                for s in line['spans']:
                    v=s['text'];r=fitz.Rect(s['bbox'])
                    if not 6<=s['size']<=72 or before.count(v)!=1 or not p.rect.contains(r) or r.is_empty:continue
                    try:latin_text({'value':v},'value')
                    except ValueError:continue
                    spans.append({'text':v,'x':r.x0/p.rect.width*100,'y':r.y0/p.rect.height*100,'w':r.width/p.rect.width*100,'h':r.height/p.rect.height*100})
                    if len(spans)>200:raise ValueError('Text span limit: 200')
        return result_json({'page':p.number+1,'spans':spans},'pdf-spans.json')

def convert(action,raw,opts):
    if action=='pdf-span-list':return pdf_spans(raw,opts)
    if action=='xlsx-grid-expand':return expand_grid(raw,opts)
    if action=='pptx-grid':return slide_grid(raw,opts)
    if action=='pptx-grid-save':return slide_grid(raw,opts,True)
    raise ValueError('Unknown action')
