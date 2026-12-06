"""Local conversion engine; not exposed to the internet."""
import pathlib

def convert(source, destination):
    source=pathlib.Path(source).resolve(); destination=pathlib.Path(destination).resolve()
    if source.suffix.lower() not in {'.docx','.xlsx','.pptx','.odt','.ods','.odp'} or destination.suffix.lower() != '.pdf':
        raise ValueError('Unsupported conversion')
    if not source.is_file() or source.stat().st_size > 25*1024*1024: raise ValueError('Missing or oversized file')
    # Use the same bounded export settings and page validation as the Studio.
    from document_studio import convert as studio_convert
    kind=source.suffix.lower()
    action='word-pdf' if kind in ('.docx','.odt') else 'office-export'
    data,_,_=studio_convert(action,source.read_bytes(),{'source':kind})
    destination.write_bytes(data)

if __name__=='__main__':
    import sys
    convert(*sys.argv[1:])
