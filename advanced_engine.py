"""V11 conversion functions for local preview only. Never expose untrusted inputs without worker isolation."""
import base64, io, json, re, stat, tempfile, zipfile
from pathlib import Path
import fitz
from extra_engine import safe_name
import extra_engine, office_engine, media_engine
LIMIT=25*1024*1024
OUT=50*1024*1024
MAX_FILES=20
PDF_ACTIONS={'pdf-excel','pdf-encrypt','pdf-unlock','pdf-watermark','pdf-number','pdf-metadata','pdf-images'}
OFFICE={'.docx','.xlsx','.pptx','.odt','.ods','.odp'}

def bounded(data, limit=OUT):
    if len(data)>limit: raise ValueError('Output limit')
    return data

def valid_name(name):
    name=safe_name(name)
    if name.rstrip(' .')!=name or re.match(r'^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)',name,re.I): raise ValueError('Unsafe filename')
    return name

def pdf_op(action, raw, options):
    with fitz.open(stream=raw,filetype='pdf') as doc:
        if not doc.is_pdf or not 0<len(doc)<=150: raise ValueError('Invalid PDF or page limit')
        if doc.needs_pass:
            if action!='pdf-unlock' or not doc.authenticate(str(options.get('password',''))): raise ValueError('Password required or incorrect')
        elif action=='pdf-unlock': raise ValueError('PDF is not encrypted')
        if action=='pdf-excel':
            from openpyxl import Workbook
            wb=Workbook(); wb.remove(wb.active); count=0; cells=0
            for p in doc:
                for table in p.find_tables().tables:
                    count+=1
                    if count>100: raise ValueError('Too many tables')
                    ws=wb.create_sheet(f'P{p.number+1}_T{count}')
                    for r,row in enumerate(table.extract(),1):
                        for c,val in enumerate(row,1):
                            cells+=1
                            if cells>100000: raise ValueError('Too many cells')
                            if val is not None:
                                cell=ws.cell(r,c,str(val)); cell.data_type='s' # never execute extracted formulas
            if not count: raise ValueError('No tables detected; scanned PDFs need OCR')
            b=io.BytesIO(); wb.save(b); return bounded(b.getvalue()),'tables.xlsx','application/octet-stream'
        if action=='pdf-images':
            out=io.BytesIO(); total=0; seen=set()
            with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
                for p in doc:
                    for info in p.get_images():
                        xref=info[0]
                        if xref in seen: continue
                        seen.add(xref)
                        if len(seen)>100: raise ValueError('Too many images')
                        img=doc.extract_image(xref)
                        if not img: continue
                        total+=len(img['image'])
                        if total>OUT: raise ValueError('Image output limit')
                        ext=img['ext'] if re.fullmatch('[a-z0-9]+',img['ext']) else 'bin'
                        z.writestr(f'image-{xref}.{ext}',img['image'])
                if not z.namelist(): raise ValueError('No embedded images')
            return bounded(out.getvalue()),'images.zip','application/zip'
        if action=='pdf-encrypt':
            password=str(options.get('password',''))
            if not 8<=len(password.encode('utf-8'))<=40: raise ValueError('Password must be 8–40 UTF-8 bytes')
            import secrets
            data=doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256,user_pw=password,owner_pw=secrets.token_hex(16),garbage=3)
        elif action=='pdf-unlock':
            data=doc.tobytes(encryption=fitz.PDF_ENCRYPT_NONE,garbage=3)
        else:
            if action=='pdf-metadata':
                doc.set_metadata({}); doc.del_xml_metadata()
            elif action in ('pdf-number','pdf-watermark'):
                label=str(options.get('text',''))
                if action=='pdf-watermark' and (not 1<=len(label)<=80 or any(ord(c)<32 for c in label)): raise ValueError('Text length 1–80')
                # Use an installed font, not a large embedded CJK font.
                from PIL import ImageFont
                font_path=ImageFont.truetype('DejaVuSans.ttf',12).path
                font=fitz.Font(fontfile=font_path) if action=='pdf-watermark' else fitz.Font('helv')
                if action=='pdf-watermark' and any(not font.has_glyph(ord(c)) for c in label): raise ValueError('Unsupported watermark glyph')
                for p in doc:
                    # Use unrotated coordinates (rotation is normalized by remove_rotation).
                    if p.rotation: p.remove_rotation()
                    r=p.rect; text=label if action=='pdf-watermark' else str(p.number+1)
                    size=min(24 if action=='pdf-watermark' else 10, max(4,(r.width-16)/max(font.text_length(text,fontsize=1),1)))
                    if r.height<25 or r.width<25: raise ValueError('Page too small')
                    x=(r.width-font.text_length(text,fontsize=size))/2
                    y=r.height/2 if action=='pdf-watermark' else r.height-12
                    fontname='NovaStamp' if action=='pdf-watermark' else 'helv'
                    if action=='pdf-watermark': p.insert_font(fontname=fontname,fontfile=font_path)
                    p.insert_text((x,y),text,fontname=fontname,fontsize=size,color=(0.3,0.3,0.3),fill_opacity=.25 if action=='pdf-watermark' else .85,overlay=True)
            else: raise ValueError('Unknown operation')
            data=doc.tobytes(garbage=3,deflate=True)
        return bounded(data),action+'.pdf','application/pdf'

def read_uploads(raw):
    items=json.loads(raw)
    if not isinstance(items,list) or not 1<=len(items)<=MAX_FILES: raise ValueError('File count limit')
    names=set(); result=[]; total=0
    for item in items:
        name=valid_name(item['name']); key=name.casefold()
        if key in names: raise ValueError('Duplicate file name')
        names.add(key); content=base64.b64decode(item['data'],validate=True); total+=len(content)
        if not content or total>LIMIT: raise ValueError('Input size limit')
        result.append((name,content))
    return result

def zip_many(items):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in items: z.writestr(valid_name(name),content)
    return bounded(b.getvalue())

def extract_many(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if not 1<=len(infos)<=MAX_FILES: raise ValueError('File count limit')
        names=set(); total=0; result=[]
        for i in infos:
            name=valid_name(i.filename); mode=(i.external_attr>>16)&0o170000
            if i.is_dir() or mode not in (0,stat.S_IFREG) or i.flag_bits&1 or name.casefold() in names: raise ValueError('Unsupported archive member')
            names.add(name.casefold()); total+=i.file_size
            if total>LIMIT: raise ValueError('Expanded size limit')
            with z.open(i) as f:
                data=f.read(i.file_size+1)
                if len(data)!=i.file_size: raise ValueError('Invalid member')
            result.append({'name':name,'data':base64.b64encode(data).decode('ascii')})
    return bounded(json.dumps(result,ensure_ascii=False).encode()),'files.json','application/json'

def batch(items,target):
    if target not in {'.pdf',*media_engine.FORMATS}: raise ValueError('Unsupported target')
    if len(items)>5: raise ValueError('Batch limit 5 files')
    out=[]; total=0; names=set()
    with tempfile.TemporaryDirectory() as d:
        for i,(name,data) in enumerate(items):
            src=Path(name).suffix.lower()
            if not ((target=='.pdf' and src in OFFICE) or (target in media_engine.FORMATS and src in media_engine.INPUTS)): raise ValueError('Unsupported conversion')
            a=Path(d)/f'in{i}{src}'; b=Path(d)/f'out{i}{target}'; a.write_bytes(data)
            (office_engine if target=='.pdf' else media_engine).convert(a,b)
            total+=b.stat().st_size
            if total>OUT: raise ValueError('Output limit')
            new=Path(name).stem+target
            if new.casefold() in names: new=f'{i+1}-{new}'
            if new.casefold() in names: raise ValueError('Duplicate output')
            names.add(new.casefold());out.append((new,b.read_bytes()))
    return zip_many(out)

def convert(action,raw,options):
    if action in PDF_ACTIONS: return pdf_op(action,raw,options)
    if action=='zip-many': return zip_many(read_uploads(raw)),'files.zip','application/zip'
    if action=='unzip-many': return extract_many(raw)
    if action=='batch-convert': return batch(read_uploads(raw),options.get('target')),'converted.zip','application/zip'
    raise ValueError('Unsupported action')
