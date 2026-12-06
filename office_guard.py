"""Conservative archive screening for the localhost Office preview, not a sandbox."""
import zipfile, stat, pathlib, xml.etree.ElementTree as ET
MAX_UNPACKED=100*1024*1024

def validate(path):
    ext=pathlib.Path(path).suffix.lower()
    with zipfile.ZipFile(path) as z:
        infos=z.infolist(); names=set(); total=0
        if not infos or len(infos)>5000:raise ValueError('Invalid Office archive size')
        for i in infos:
            n=i.filename; parts=n.rstrip('/').split('/')
            if n in names or n.startswith('/') or '\\' in n or ':' in n or any(p in ('','.','..') for p in parts) or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits&1:raise ValueError('Unsafe Office archive entry')
            names.add(n);total+=i.file_size
            if total>MAX_UNPACKED or i.file_size>25*1024*1024 or (i.file_size>1024*1024 and i.file_size>max(i.compress_size,1)*250):raise ValueError('Office archive expansion limit')
            low=n.lower()
            if any(x in low for x in ('vbaproject','/activex/','/embeddings/','/externallinks/')) or low.startswith(('scripts/','basic/')):raise ValueError('Active or external Office content rejected')
            if low.endswith(('.xml','.rels')) and not i.is_dir():
                raw=z.read(i)
                # Reject DTD/entity declarations, including UTF-16 encoded declarations.
                if b'<!doctype' in raw.replace(b'\x00',b'').lower() or b'<!entity' in raw.replace(b'\x00',b'').lower():raise ValueError('XML declarations rejected')
                root=ET.fromstring(raw)
                for elem in root.iter():
                    if elem.attrib.get('TargetMode','').lower()=='external':raise ValueError('External Office relationships rejected')
                    if any(k.endswith('}href') and (':' in v or v.startswith(('/', '..'))) for k,v in elem.attrib.items()):raise ValueError('External Office links rejected')
        expected={'.docx':'word/document.xml','.xlsx':'xl/workbook.xml','.pptx':'ppt/presentation.xml'}
        if ext in expected and ('[Content_Types].xml' not in names or expected[ext] not in names):raise ValueError('Office file type mismatch')
        if ext in ('.odt','.ods','.odp'):
            mime={'.odt':'text','.ods':'spreadsheet','.odp':'presentation'}[ext]
            if 'mimetype' not in names or z.read('mimetype')!=('application/vnd.oasis.opendocument.'+mime).encode() or 'content.xml' not in names:raise ValueError('ODF file type mismatch')
