"""One-shot worker for new document operations. Resource limits are defense in depth only."""
import sys, json, pathlib

def main():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU,(110,115))
        resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024*1024,64*1024*1024))
        if sys.platform.startswith('linux'):resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    except (ImportError, OSError, ValueError):
        raise SystemExit('Cannot establish worker limits')
    from document_studio import convert
    action,src,opt,dst,meta=sys.argv[1:];data,name,mime=convert(action,pathlib.Path(src).read_bytes(),json.loads(pathlib.Path(opt).read_text()))
    pathlib.Path(dst).write_bytes(data);pathlib.Path(meta).write_text(json.dumps({'name':name,'mime':mime}))
if __name__=='__main__':main()
