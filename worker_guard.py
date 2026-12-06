"""Validate outputs from a local conversion worker. Not a security sandbox."""
import json, os, stat, re
from pathlib import Path

def read_regular(path,limit):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or not 0<st.st_size<=limit:raise ValueError('Invalid worker file')
        raw=f.read(limit+1)
        if len(raw)!=st.st_size or len(raw)>limit:raise ValueError('Changed worker file')
        return raw

def validated_result(output,metadata,limit):
    from document_studio import MIME
    info=json.loads(read_regular(metadata,4096));name=info['name'];mime=info['mime']
    if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}',name):raise ValueError('Invalid result name')
    ext=Path(name).suffix.lower();allowed=dict(MIME,**{'.zip':'application/zip','.json':'application/json','.png':'image/png','.txt':'text/plain'})
    if allowed.get(ext)!=mime:raise ValueError('Invalid result MIME')
    data=read_regular(output,limit)
    signatures={'.pdf':b'%PDF-', '.png':b'\x89PNG\r\n\x1a\n', '.json':b'', '.txt':b''}
    if not data.startswith(signatures.get(ext,b'PK\x03\x04')):raise ValueError('Invalid output signature')
    if ext=='.json':json.loads(data)
    if ext=='.txt':data.decode('utf-8',errors='strict')
    return data,name,mime
