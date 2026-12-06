"""V27 local-only: OCR after destructive raster redaction, narrowly scoped OOXML edits,
text-only recovery from readable DOCX XML. No arbitrary file extraction or execution."""
import io,json,math,posixpath,re,stat,tempfile,zipfile,pathlib
from decimal import Decimal,InvalidOperation
from lxml import etree as ET
import fitz
from pdf_local import bounded,OUT
from document_edit import open_pdf,redaction
from office_guard import validate,MAX_UNPACKED
from extra_engine import OCR_LANGS
ACTIONS={'redact-searchable','xlsx-cell','pptx-replace','docx-recover'}
S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PK='http://schemas.openxmlformats.org/package/2006/relationships'
XML='http://www.w3.org/XML/1998/namespace'
def q(ns,local):return '{'+ns+'}'+local

def parse(raw):
    if len(raw)>25*1024*1024 or re.search(br'<!\s*(?:doctype|entity)',raw.replace(b'\0',b''),re.I):raise ValueError('Unsafe XML')
    return ET.fromstring(raw,parser=ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,huge_tree=False))

def text(opts,key,limit=300,empty=False):
    v=opts.get(key,'')
    if not isinstance(v,str) or len(v)>limit or (not empty and not v.strip()) or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF or ord(c) in (0xFFFE,0xFFFF) for c in v):raise ValueError('Invalid text: '+key)
    return v

def member(z,owner,rid,kind):
    dirname,base=posixpath.split(owner);rels=dirname+'/_rels/'+base+'.rels'
    rows=[x for x in parse(z.read(rels)) if x.tag==q(PK,'Relationship') and x.get('Id')==rid]
    if len(rows)!=1 or rows[0].get('TargetMode','').lower()=='external' or rows[0].get('Type')!=R+'/'+kind:raise ValueError('Invalid relationship')
    target=rows[0].get('Target','')
    if not target or any(c in target for c in '\\:%?#'):raise ValueError('Invalid target')
    path=posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join(dirname,target))
    if not path.startswith(dirname+'/') or path not in z.namelist():raise ValueError('Invalid target')
    return path

def package_edit(raw,opts,action):
    from document_studio import MIME
    ext='.xlsx' if action=='xlsx-cell' else '.pptx'
    if opts.get('source')!=ext:raise ValueError('Wrong Office format')
    with tempfile.TemporaryDirectory() as td:
        f=pathlib.Path(td)/('input'+ext);f.write_bytes(raw);validate(f)
        with zipfile.ZipFile(f) as z:
            if z.testzip() or any('signature' in n.lower() for n in z.namelist()):raise ValueError('Damaged or signed archive')
            updates={}
            if action=='xlsx-cell':
                book=parse(z.read('xl/workbook.xml'));sheet=text(opts,'sheet',31);matches=[n for n in book.findall('.//'+q(S,'sheet')) if n.get('name')==sheet]
                if len(matches)!=1:raise ValueError('Unique sheet name required')
                protection=book.find(q(S,'workbookProtection'))
                if protection is not None and (protection.attrib or len(protection)):raise ValueError('Protected workbook')
                # Refuse calculation chains: dependent cached values would become stale.
                if 'xl/calcChain.xml' in z.namelist() or any(n.lower().startswith(('xl/charts/','xl/pivotcache/','xl/pivottables/','xl/tables/')) for n in z.namelist()):raise ValueError('Cached or structured workbook content unsupported')
                path=member(z,'xl/workbook.xml',matches[0].get(q(R,'id')),'worksheet');root=parse(z.read(path));ref=text(opts,'cell',10).upper()
                if not re.fullmatch(r'[A-Z]{1,3}[1-9][0-9]{0,6}',ref):raise ValueError('Invalid cell reference')
                if root.find(q(S,'sheetProtection')) is not None or root.find(q(S,'mergeCells')) is not None:raise ValueError('Protected or merged worksheet unsupported')
                # Avoid stale dependent formulas or cached results across workbook.
                for name in z.namelist():
                    if name.startswith('xl/worksheets/') and name.endswith('.xml') and any(e.tag==q(S,'f') for e in parse(z.read(name)).iter()):raise ValueError('Formula-containing workbook unsupported in this editor')
                cells=[c for c in root.findall('.//'+q(S,'c')) if c.get('r')==ref]
                if len(cells)!=1:raise ValueError('Existing cell required')
                c=cells[0]
                if c.get('t','n') not in ('n','s','inlineStr','str','b') or any(k not in ('r','s','t') for k in c.attrib) or any(e.tag not in (q(S,'v'),q(S,'is')) for e in c):raise ValueError('Unsupported cell type')
                if c.get('t')=='s':
                    # count is optional; removing it avoids an outdated reference count.
                    shared=parse(z.read('xl/sharedStrings.xml'))
                    if 'count' in shared.attrib:
                        del shared.attrib['count'];updates['xl/sharedStrings.xml']=ET.tostring(shared,encoding='UTF-8',xml_declaration=True)
                v=text(opts,'value',300,empty=True);mode=opts.get('valueType','text')
                for child in list(c):c.remove(child)
                if mode=='number':
                    if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,3})?',v) or len(v)>40:raise ValueError('Invalid number')
                    d=Decimal(v)
                    if not d.is_finite() or abs(d)>Decimal('1e100') or (d and abs(d)<Decimal('1e-100')) or len(''.join(map(str,d.as_tuple().digits)).rstrip('0'))>15:raise ValueError('Numeric precision or range limit')
                    c.set('t','n');ET.SubElement(c,q(S,'v')).text=v
                elif mode=='text':
                    c.set('t','inlineStr');t=ET.SubElement(ET.SubElement(c,q(S,'is')),q(S,'t'));t.set(q(XML,'space'),'preserve');t.text=v
                else:raise ValueError('Invalid value type')
            else:
                pres=parse(z.read('ppt/presentation.xml'));slides=pres.findall('.//'+q(P,'sldId'));idx=opts.get('slide','1')
                if not isinstance(idx,str) or not re.fullmatch(r'[1-9]\d{0,2}',idx) or int(idx)>len(slides):raise ValueError('Invalid slide')
                path=member(z,'ppt/presentation.xml',slides[int(idx)-1].get(q(R,'id')),'slide');root=parse(z.read(path));old=text(opts,'find');new=text(opts,'replacement')
                matches=[e for e in root.iter(q(A,'t')) if e.text==old and e.getparent().tag==q(A,'r')]
                if len(matches)!=1 or old==new or len(new)>len(old):raise ValueError('Unique complete text run, replacement no longer than original')
                matches[0].text=new
            updates[path]=ET.tostring(root,encoding='UTF-8',xml_declaration=True)
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w') as out:
                for i in z.infolist():out.writestr(i,updates[i.filename] if i.filename in updates else z.read(i))
        data=buf.getvalue();f.write_bytes(data);validate(f)
        with zipfile.ZipFile(f) as z:
            if z.testzip():raise ValueError('Output CRC failure')
        return bounded(data,'edited'+ext,MIME[ext])

def recover_docx(raw,opts):
    if opts.get('source')!='.docx':raise ValueError('DOCX only')
    # Recovery never feeds damaged documents to Office; only reads the CRC-verified main XML.
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=set();total=0;infos=z.infolist()
        if not 1<=len(infos)<=5000:raise ValueError('Archive entry limit')
        for i in infos:
            n=i.filename;total+=i.file_size
            if n in names or n.startswith('/') or '\\' in n or ':' in n or any(p in ('','.','..') for p in n.rstrip('/').split('/')) or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits&1 or total>MAX_UNPACKED or i.file_size>25*1024*1024 or (i.file_size>1024*1024 and i.file_size>max(i.compress_size,1)*250):raise ValueError('Unsafe archive')
            if any(x in n.lower() for x in ('vbaproject','/activex/','/embeddings/')):raise ValueError('Active content unsupported')
            names.add(n)
        root=parse(z.read('word/document.xml'))
        if root.tag!=q(W,'document'):raise ValueError('Invalid DOCX main XML')
        body=root.find(q(W,'body'))
        if body is None:raise ValueError('Missing document body')
        lines=[''.join(t.text or '' for t in p.iter(q(W,'t'))) for p in body.iter(q(W,'p'))]
        if not any(s.strip() for s in lines):raise ValueError('No readable body text')
        return bounded(('\n'.join(lines)+'\n').encode('utf-8'),'recovered-body.txt','text/plain')

def searchable(raw,opts):
    lang=opts.get('lang','eng')
    if lang not in OCR_LANGS:raise ValueError('Unsupported language')
    # Only freshly masked pixels go into OCR, never the original PDF text or objects.
    from document_studio import raster,pdf_bytes
    with open_pdf(raw) as d:
        if len(d)>10:raise ValueError('OCR limit: ten pages')
        masked=redaction(d,opts)[0]
    used=total=0
    with open_pdf(masked) as d,fitz.open() as out:
        for p in d:
            pix,used=raster(p,200,used);data=pix.pdfocr_tobytes(language=lang,tessdata=fitz.get_tessdata());total+=len(data)
            if total>OUT:raise ValueError('OCR output limit')
            with open_pdf(data) as one:out.insert_pdf(one)
        data=pdf_bytes(out)
    with open_pdf(data) as d:
        if d.embfile_count() or any(p.get_links() or list(p.widgets() or []) or list(p.annots() or []) for p in d):raise ValueError('Unexpected OCR output objects')
    return bounded(data,'redacted-ocr.pdf','application/pdf')

def convert(action,raw,opts):
    if action=='redact-searchable':return searchable(raw,opts)
    if action=='docx-recover':return recover_docx(raw,opts)
    if action in ('xlsx-cell','pptx-replace'):return package_edit(raw,opts,action)
    raise ValueError('Unknown action')
