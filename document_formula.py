"""V30: conservative single-sheet arithmetic recalculation, never execute formula code."""
import ast, io, math, re, tempfile, pathlib, zipfile, tokenize
from lxml import etree as ET
from document_next import S,R,q,parse,member,text
from document_visual import checked,pack,cellpos,refname
from document_edit import result_json
from pdf_local import bounded
ACTIONS={'xlsx-formula-grid','xlsx-formula-save','pptx-grid-preview'}
REF=re.compile(r'[A-L](?:[1-9]|1[0-9]|20)\Z')
NUM=re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?\Z',re.ASCII)
RANGE=re.compile(r'\b(SUM|AVERAGE|MIN|MAX)\s*\(\s*([A-L][0-9]+)\s*:\s*([A-L][0-9]+)\s*\)')

def finite(x):
    if not math.isfinite(x) or abs(x)>1e100:raise ValueError('Numeric range exceeded')
    return x

def number(s):
    if not isinstance(s,str) or len(s)>80 or not NUM.fullmatch(s):raise ValueError('Invalid number')
    return finite(float(s))

def compute(cells):
    cache={};visiting=set()
    def cell(ref):
        if not REF.fullmatch(ref):raise ValueError('Reference outside A1:L20')
        if ref in cache:return cache[ref]
        if ref in visiting:raise ValueError('Circular reference')
        kind,value=cells.get(ref,('blank',''))
        if kind=='blank':return None
        if kind=='text':raise ValueError('Text reference unsupported')
        if kind=='number':return number(value)
        visiting.add(ref)
        try:
            if len(value)>200 or not re.fullmatch(r'[A-Z0-9 .,+*/():\-]+',value) or '**' in value or '//' in value or 'RANGE' in value:raise ValueError('Unsupported formula')
            try:
                for tok in tokenize.generate_tokens(io.StringIO(value).readline):
                    if tok.type==tokenize.NUMBER and not NUM.fullmatch(tok.string):raise ValueError('Unsupported numeric literal')
            except tokenize.TokenError as e:raise ValueError('Invalid formula') from e
            value=RANGE.sub(lambda m:f'{m[1]}({m[2]},{m[3]},RANGE)',value)
            try:tree=ast.parse(value.strip(),mode='eval')
            except (SyntaxError,RecursionError) as e:raise ValueError('Invalid formula') from e
            if sum(1 for _ in ast.walk(tree))>100:raise ValueError('Formula complexity limit')
            def visit(n):
                if isinstance(n,ast.Constant) and type(n.value) in (float,int):return finite(float(n.value))
                if isinstance(n,ast.Name):return cell(n.id) or 0.0
                if isinstance(n,ast.UnaryOp) and type(n.op) in (ast.UAdd,ast.USub):return finite(visit(n.operand)*(-1 if isinstance(n.op,ast.USub) else 1))
                if isinstance(n,ast.BinOp) and type(n.op) in (ast.Add,ast.Sub,ast.Mult,ast.Div):
                    a,b=visit(n.left),visit(n.right)
                    if isinstance(n.op,ast.Div) and b==0:raise ValueError('Division by zero')
                    return finite(a+b if isinstance(n.op,ast.Add) else a-b if isinstance(n.op,ast.Sub) else a*b if isinstance(n.op,ast.Mult) else a/b)
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('SUM','AVERAGE','MIN','MAX') and not n.keywords:
                    if len(n.args)==3 and isinstance(n.args[2],ast.Name) and n.args[2].id=='RANGE':
                        if not all(isinstance(a,ast.Name) and REF.fullmatch(a.id) for a in n.args[:2]):raise ValueError('Invalid range')
                        r,c=cellpos(n.args[0].id);rr,cc=cellpos(n.args[1].id)
                        if r>rr or c>cc:raise ValueError('Invalid range order')
                        vals=[cell(refname(y,x)) for y in range(r,rr+1) for x in range(c,cc+1)];vals=[v for v in vals if v is not None]
                    else:vals=[v for a in n.args if (v:=cell(a.id) if isinstance(a,ast.Name) else visit(a)) is not None]
                    if not vals:
                        if n.func.id=='AVERAGE':raise ValueError('Empty average')
                        return 0.0
                    return finite({'SUM':lambda:sum(vals),'AVERAGE':lambda:sum(vals)/len(vals),'MIN':lambda:min(vals),'MAX':lambda:max(vals)}[n.func.id]())
                raise ValueError('Unsupported formula syntax')
            cache[ref]=visit(tree.body);return cache[ref]
        finally:visiting.remove(ref)
    for ref,(kind,_) in cells.items():
        if kind in ('formula','number'):cell(ref)
    return cache

def workbook(raw,opts,save):
    if opts.get('source')!='.xlsx':raise ValueError('XLSX required')
    with tempfile.TemporaryDirectory() as tmp:
        f=pathlib.Path(tmp)/'input.xlsx';checked(f,raw)
        with zipfile.ZipFile(f) as z:
            # Strict single-sheet subset; no charts, tables, names, external/embedded content or extensions.
            permitted={'[Content_Types].xml','_rels/.rels','docProps/core.xml','docProps/app.xml','xl/workbook.xml','xl/_rels/workbook.xml.rels','xl/styles.xml','xl/sharedStrings.xml','xl/theme/theme1.xml'}
            book=parse(z.read('xl/workbook.xml'));sheets=book.findall('./'+q(S,'sheets')+'/'+q(S,'sheet'))
            if len(sheets)!=1 or sheets[0].get('state','visible')!='visible':raise ValueError('Single visible sheet required')
            sh=sheets[0];name=sh.get('name');path=member(z,'xl/workbook.xml',sh.get(q(R,'id')),'worksheet')
            if set(z.namelist())-permitted-{path}:raise ValueError('Structured package unsupported')
            allowed_book={'workbookPr','bookViews','sheets','definedNames','calcPr','workbookProtection'}
            if any(e.tag not in {q(S,x) for x in allowed_book} for e in book):raise ValueError('Unsupported workbook')
            for k in ('definedNames','workbookProtection'):
                e=book.find(q(S,k))
                if e is not None and (e.attrib or len(e)):raise ValueError('Protected or named workbook')
            root=parse(z.read(path));allowed={'sheetPr','dimension','sheetViews','sheetFormatPr','cols','sheetData','pageMargins','pageSetup','printOptions','headerFooter'}
            if any(e.tag not in {q(S,k) for k in allowed} for e in root):raise ValueError('Structured worksheet unsupported')
            sd=root.find(q(S,'sheetData'));dim=root.find(q(S,'dimension'))
            if sd is None or dim is None:raise ValueError('Missing worksheet structure')
            shared=[]
            if 'xl/sharedStrings.xml' in z.namelist():shared=[''.join(t.text or '' for t in x.iter(q(S,'t'))) for x in parse(z.read('xl/sharedStrings.xml')).findall(q(S,'si'))]
            cells={};nodes={};rows={};previous=0
            for row in sd:
                if row.tag!=q(S,'row') or not row.get('r','').isdigit():raise ValueError('Invalid row')
                r=int(row.get('r'));pc=0
                if not previous<r<=20:raise ValueError('Workbook outside A1:L20')
                previous=r;rows[r]=row
                for c in row:
                    ref=c.get('r','');typ=c.get('t','n')
                    if c.tag!=q(S,'c') or not REF.fullmatch(ref) or set(c.attrib)-{'r','s','t'}:raise ValueError('Unsupported cell')
                    rr,col=cellpos(ref)
                    if rr!=r or col<=pc:raise ValueError('Unordered cells')
                    pc=col;nodes[ref]=c;formula=c.find(q(S,'f'));v=c.findtext(q(S,'v')) or ''
                    if formula is not None:
                        if formula.attrib or typ!='n' or any(e.tag not in (q(S,'f'),q(S,'v')) for e in c):raise ValueError('Advanced formula unsupported')
                        cells[ref]=('formula',formula.text or '')
                    elif typ=='n' and not len(c):cells[ref]=('blank','')
                    elif typ=='n' and all(e.tag==q(S,'v') for e in c):cells[ref]=('number',v) if v else ('blank','')
                    elif typ in ('s','inlineStr','str'):
                        if typ=='s':
                            if not v.isdigit() or int(v)>=len(shared):raise ValueError('Invalid shared string')
                            v=shared[int(v)]
                        elif typ=='inlineStr':v=''.join(t.text or '' for t in c.iter(q(S,'t')))
                        cells[ref]=('text',v)
                    else:raise ValueError('Unsupported value type')
            calc0=book.find(q(S,'calcPr'))
            if calc0 is not None and (calc0.get('iterate') in ('1','true') or calc0.get('fullPrecision') in ('0','false')):raise ValueError('Unsupported calculation settings')
            # Validate existing formulas before allowing any edit.
            compute(cells)
            if not save:return result_json({'sheets':[{'name':name,'readOnly':False,'canCreate':True,'cells':{ref:{'value':('='+v if k=='formula' else v)[:300],'kind':k,'editable':k!='text'} for ref,(k,v) in cells.items()}}],'rows':20,'columns':12},'formula-grid.json')
            if opts.get('sheet')!=name:raise ValueError('Wrong sheet')
            edits=opts.get('edits');seen=set()
            if not isinstance(edits,list) or not 1<=len(edits)<=8:raise ValueError('One to eight edits required')
            for e in edits:
                if not isinstance(e,dict) or set(e)!={'cell','value','valueType'}:raise ValueError('Invalid edit')
                ref=e['cell'];mode=e['valueType'];v=text(e,'value',201,empty=True)
                if not isinstance(ref,str) or not REF.fullmatch(ref) or ref in seen or cells.get(ref,('blank',''))[0]=='text':raise ValueError('Invalid cell edit')
                seen.add(ref)
                if mode=='formula' and v.startswith('='):cells[ref]=('formula',v[1:])
                elif mode=='number':number(v);cells[ref]=('number',v)
                elif mode=='blank' and v=='':cells[ref]=('blank','')
                else:raise ValueError('Numeric or explicit formula edit required')
            calculated=compute(cells)
            for ref in seen|set(calculated):
                kind,v=cells[ref];c=nodes.get(ref);r,col=cellpos(ref)
                if c is None:
                    row=rows.get(r)
                    if row is None:row=ET.Element(q(S,'row'),r=str(r));sd.insert(next((i for i,e in enumerate(sd) if int(e.get('r'))>r),len(sd)),row);rows[r]=row
                    row.attrib.pop('spans',None);c=ET.Element(q(S,'c'),r=ref);row.insert(next((i for i,e in enumerate(row) if cellpos(e.get('r'))[1]>col),len(row)),c);nodes[ref]=c
                for child in list(c):c.remove(child)
                c.set('t','n')
                if kind=='formula':ET.SubElement(c,q(S,'f')).text=v;ET.SubElement(c,q(S,'v')).text=format(calculated[ref],'.17g')
                elif kind=='number':ET.SubElement(c,q(S,'v')).text=format(number(v),'.17g')
            pos=[cellpos(x) for x in nodes];a=refname(min(r for r,c in pos),min(c for r,c in pos));b=refname(max(r for r,c in pos),max(c for r,c in pos));dim.set('ref',a if a==b else a+':'+b)
            calc=book.find(q(S,'calcPr'))
            if calc is None:calc=ET.SubElement(book,q(S,'calcPr'))
            calc.attrib.clear();calc.set('calcMode','auto');calc.set('fullCalcOnLoad','1');calc.set('forceFullCalc','1')
            out=pack(z,{path:ET.tostring(root,encoding='UTF-8',xml_declaration=True),'xl/workbook.xml':ET.tostring(book,encoding='UTF-8',xml_declaration=True)})
        checked(f,out)
    return bounded(out,'calculated-grid.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

def convert(action,raw,opts):
    if action=='pptx-grid-preview':
        from document_visual import slide_grid
        from document_edit import convert as edit_convert
        saved=slide_grid(raw,opts,True)[0]
        return edit_convert('office-preview',saved,{'source':'.pptx','pages':opts['slide']})
    return workbook(raw,opts,action=='xlsx-formula-save')
