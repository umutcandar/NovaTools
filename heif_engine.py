"""Local-only HEIF/AVIF conversion using installed libheif utilities. Not a sandbox."""
from pathlib import Path
import re, shutil, subprocess, tempfile
from PIL import Image
LIMIT=10*1024*1024
PIXELS=24_000_000
INPUTS={'.heic','.heif','.avif'}
BRANDS={b'heic',b'heix',b'heim',b'heis',b'hevc',b'hevx',b'mif1',b'msf1',b'avif',b'avis'}

def convert(source,destination):
    source=Path(source).resolve(); destination=Path(destination).resolve()
    if source.suffix.lower() not in INPUTS or destination.suffix.lower()!='.jpg' or not source.is_file() or not 12<=source.stat().st_size<=LIMIT or destination.exists():raise ValueError('Unsupported or oversized image')
    with source.open('rb') as f:head=f.read(256)
    box=int.from_bytes(head[:4],'big')
    if head[4:8]!=b'ftyp' or box<16 or box>len(head) or not (set([head[8:12]]+[head[i:i+4] for i in range(16,box,4)])&BRANDS):raise ValueError('Invalid HEIF container')
    info=shutil.which('heif-info');decoder=shutil.which('heif-convert') or shutil.which('heif-dec')
    if not info or not decoder:raise ValueError('Install libheif command line utilities')
    meta=subprocess.run([info,str(source)],capture_output=True,check=True,timeout=15,text=True).stdout
    dims=re.findall(r'^image:\s*(\d+)x(\d+)\b',meta,re.M)
    if len(dims)!=1 or not 0<int(dims[0][0])*int(dims[0][1])<=PIXELS:raise ValueError('Only single images up to 24 megapixels are supported')
    with tempfile.TemporaryDirectory(prefix='nova-heif-') as tmp:
        target=Path(tmp)/'decoded.jpg'
        try:
            subprocess.run([decoder,'-q','92',str(source),str(target)],capture_output=True,check=True,timeout=45)
        except subprocess.CalledProcessError as exc:
            detail=(exc.stderr or b'').decode('utf-8','replace').strip()[-300:]
            raise ValueError(f'HEIF decoding failed: {detail}' if detail else 'HEIF decoding failed') from exc
        if not target.is_file() or not 0<target.stat().st_size<=50*1024*1024:raise ValueError('Missing or oversized output')
        with Image.open(target) as im:
            if im.format!='JPEG' or not 0<im.width*im.height<=PIXELS:raise ValueError('Invalid JPEG output')
            im.load()
            # New encoding omits source EXIF and other private metadata.
            im.convert('RGB').save(destination,format='JPEG',quality=90)
    if not 0<destination.stat().st_size<=50*1024*1024:
        destination.unlink(missing_ok=True);raise ValueError('Output exceeds size limit')
