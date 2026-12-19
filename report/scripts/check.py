"""Verify the rendered preview and generate contact sheets in a temporary directory."""
from pathlib import Path
import tempfile, json, zipfile, re, hashlib
import pymupdf
from PIL import Image,ImageDraw
from docx import Document
from docx.oxml.ns import qn
R=Path('report')
B=R/'thermal_digital_twin_report.docx'
F=B.with_suffix('.pdf')
m=json.loads((R/'report_manifest.json').read_text())
doc=Document(B)
pdf=pymupdf.open(F)
print(len(pdf),m['counts'])
assert zipfile.ZipFile(B).testzip() is None
assert len(doc.tables)==m['counts']['tables']
equations=list(doc.element.iter(qn('m:oMath')))
assert len(equations)==m['counts']['equations']
assert all('\\' not in ''.join(e.itertext()) for e in equations)
assert all(list(doc.element.iter(qn(tag))) for tag in
           ['m:f','m:sSub','m:sSup','m:nary','m:acc','m:rad','m:bar'])
for bar in doc.element.iter(qn('m:bar')):
    assert bar.find('.//'+qn('m:pos')).get(qn('m:val'))=='top'
assert not any('Name]' in para.text or '{%' in para.text or '{@' in para.text
               for para in doc.paragraphs)
assert len(doc.inline_shapes)==m['counts']['figures']+1
assert all(not rel.is_external for rel in doc.part.rels.values() if 'image' in rel.reltype)
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==sha for p,sha in m['inventory_sha256'].items())
folder=Path(tempfile.mkdtemp(prefix='thermal-preview-'));print(folder)
issues=[]
eqs=[]
for i,p in enumerate(pdf):
    txt=p.get_text()
    if i%20==0:sheet=Image.new('RGB',(5*186,4*275),'#d0d5da')
    pix=p.get_pixmap(matrix=pymupdf.Matrix(.30,.30))
    im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    x,y=(i%5)*186,(i%20//5)*275
    sheet.paste(im,(x,y));ImageDraw.Draw(sheet).text((x+4,y+253),str(i+1),fill='black')
    if i%20==19 or i==len(pdf)-1:sheet.save(folder/f'{i//20}.jpg',quality=90)
    if len(txt)<240 or re.search(r'¿|∨|�|\\[a-zA-Z]|□|Error!|#REF!',txt):issues.append((i+1,'text'))
    for b in p.get_text('blocks'):
        if b[0]<28 or b[2]>570 or b[3]>830:issues.append((i+1,'edge',b[:4]))
    for w in p.get_text('words'):
        if w[0]>510 and re.fullmatch(r'\(\d+\)',w[4]):eqs.append(int(w[4][1:-1]))
def simple(s):return ''.join(s.split())
for group,items in m['contents'].items():
    for k,(title,num) in enumerate(items,1):
        if num>len(pdf) or simple(title) not in simple(pdf[num-1].get_text()):
            issues.append((num,'index',title))
print('issues',issues,'equation labels',len(eqs),'missing',sorted(set(range(1,m['counts']['equations']+1))-set(eqs)))
assert not issues and len(pdf)==m['counts']['planned_pages']
assert eqs==list(range(1,m['counts']['equations']+1))
m['rendered_pages']=len(pdf)
m['deliverables_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (B,F)}
(R/'report_manifest.json').write_text(json.dumps(m,indent=2))

