"""Run from repository root. Read only archival evidence."""
import json, csv, hashlib, re
from pathlib import Path
import pandas as pd
import numpy as np
from PIL import Image
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_TAB_ALIGNMENT,WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
import latex2mathml.converter,mathml2omml
R=Path('report')
B=Path('models/M1-A-cubic-v1')
I=Path('results/21_synthetic_validation')/B.name
E=Path('results/22_experimental_validation')/B.name
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
assert sha(B/'manifest.json')=='4d0693f6fa2f19d38190f6b694ef876edb84bf8b85d4540d90d4dceb189a9038'
for p,h in read(B/'manifest.json')['sha256'].items():assert sha(B/p)==h
mod=read(B/'pi_pce.json')
assert mod['coefficients']==read(B/'standard_pce.json')['coefficients']
assert len(mod['coefficients'])==20
tables={}
def tab(k,header,rows):
    data=[header.split('|')]+[list(map(str,r)) for r in rows]
    assert all(len(r)==len(data[0]) for r in data),k
    tables[k]=data
    with open(R/'tables'/(k+'.csv'),'w') as f:csv.writer(f,lineterminator='\n').writerows(data)
def df(p):return pd.read_csv(p)
d=pd.concat([df('data/derived/workload/'+n+'.csv') for n in ('development','held_out')]).sort_values('observation_id')
assert len(d)==19
tab('windows','ID|Case|Start (local)|End|n|P W|Inlet °C|S|Peak °C|Screen',[(r.observation_id[-2:],r.case_id,r.start_time[5:16],r.end_time[11:16],r.sample_count,'%.1f'%r.total_cpu_power_W,'%.2f'%r.server_inlet_air_temp_tunnel_C,'%.4f'%r.tunnel_fan_setpoint_fraction,'%.2f'%r.equilibrium_max_cpu_temp_C,r.classification.replace('no apparent','clear')) for r in d.itertuples()])
tab('basis','Index|Power order|Inlet order|Fan order|Coefficient (°C)',[(j,*a,format(c,'.12g')) for j,(a,c) in enumerate(zip(mod['powers'],mod['coefficients']))])
tab('mapping','Law|Fit RMSE|CV RMSE|MAE|R²|Bias',[(a.model.replace("cube_root","cube root"),'%.3f'%a.RMSE,'%.3f'%b.RMSE,'%.3f'%b.MAE,'%.5f'%b.R2,'%.3f'%b.bias) for a,b in zip(df('results/05_setpoint/metrics.csv').iloc[:8:2].itertuples(),df('results/05_setpoint/metrics.csv').iloc[1:8:2].itertuples())])
tab('degree','Model|p|RMSE|MAE|Max abs.|Under|κ max|Sign fails',[(r.family.replace('standard_pce','OLS').replace('pi_pce','PI'),r.degree,*['%.3f'%v for v in (r.rmse_K,r.mae_K,r.max_abs_K,r.under_K,r.max_condition)],r.violations) for r in df(B/'candidates.csv').itertuples()])
tab('scores','Scope|n|RMSE|MAE|Bias|Max abs.|Under|nRMSE %',[(r.region.replace('_',' '),r.n,*['%.4f'%v for v in (r.rmse_K,r.mae_K,r.bias_K,r.max_abs_K,r.under_K,r.nrmse_pct)]) for r in df(I/'scores.csv').iloc[:4].itertuples()])
tab('moments','Statistic|Test CFD|Test cubic|Analytical|Paired|Design',[({'mean_C':'Mean (°C)','variance_K2':'Variance (K²)','sd_K':'SD (K)'}[r.moment],*['%.5f'%v for v in (r.CFD_test,r.surrogate_test,r.analytical_reference,r.paired,r.design)]) for r in df(I/'moments.csv').iloc[:3].itertuples()])
w=df(E/'windows.csv')
for name in ['pi_pce','standard_pce']:
    np.testing.assert_allclose(w.CFD_error_K+w[name+'_approx_K'],w[name+'_total_K'],atol=1e-12)
tab('errors','ID|Measured|CFD|PCE|PI-PCE|CFD error|Approx.|Total',[(r.observation_id[-2:],*['%.3f'%v for v in (r.experimental_C,r.CFD_C,r.standard_pce_C,r.pi_pce_C,r.CFD_error_K,r.pi_pce_approx_K,r.pi_pce_total_K)]) for r in w.itertuples()])
metrics=df(E/'metrics.csv')
def score(group):
    rows=metrics[(metrics.group==group)&(metrics.prediction=='pi_pce_C')&(metrics.reference=='experimental_C')]
    return rows.iloc[0]
test=df(I/'scores.csv').iloc[0]
tab('summary','Reference|Evaluation set|RMSE (K)',[
    ['Frozen M1','50 independent synthetic points',f'{test.rmse_K:.3f}'],
    ['Sensors','3 windows without apparent throttling',f'{score("normal").rmse:.3f}'],
    ['Sensors','All 4 windows in reserved Case 4',f'{score("all").rmse:.3f}']])
tab('domain','Input|Unit|Lower|Upper',[(name,unit,f'{lo:.6f}',f'{hi:.6f}')
    for (name,unit),(lo,hi) in zip([('Total CPU power','W'),('Inlet air','°C'),('Fan setting','fraction')],mod['bounds'])])
for line in (R/'source/tables.txt').read_text().splitlines():
    if line:
        k,h,*rows=line.split('~');tab(k,h,[r.split('|') for r in rows])
doc=Document()
s=doc.sections[0];s.page_height=Cm(29.7);s.page_width=Cm(21)
s.left_margin=s.right_margin=Cm(2.15);s.top_margin=Cm(2.1);s.bottom_margin=Cm(2)
s.different_first_page_header_footer=True
ink,blue,teal='192F42','164B74','08736F'
def style(run,size,color=ink,bold=False):
    run.font.name='Liberation Sans';run.font.size=Pt(size);run.bold=bold;run.font.color.rgb=RGBColor.from_string(color)
    return run
normal=doc.styles['Normal'];normal.font.name='Liberation Serif';normal.font.size=Pt(11.5)
normal.paragraph_format.line_spacing=1.13;normal.paragraph_format.space_after=Pt(7)
normal.font.color.rgb=RGBColor.from_string(ink)
def el(parent,tag,**attrs):
    e=OxmlElement('w:'+tag)
    for k,v in attrs.items():e.set(qn('w:'+k),str(v))
    parent.append(e);return e
def begin(p,instr):
    el(p.add_run()._r,'fldChar',fldCharType='begin')
    el(p.add_run()._r,'instrText').text=' '+instr+' '
    el(p.add_run()._r,'fldChar',fldCharType='separate')
def end(p):el(p.add_run()._r,'fldChar',fldCharType='end')
def field(p,instr,v):
    begin(p,instr);style(p.add_run(str(v)),9,blue,True);end(p)
def bar(p,a,b):
    p.paragraph_format.tab_stops.add_tab_stop(Cm(16.65),WD_TAB_ALIGNMENT.RIGHT)
    style(p.add_run(a+'\t'+b),8,teal,True)
bar(s.header.paragraphs[0],'THERMAL SYSTEMS    /    HEATWISE','INTERNAL REPORT     /     DEC 2026')
f=s.footer.paragraphs[0];bar(f,'M1   /   CUBIC LEGENDRE SURROGATE','M1-A-CUBIC-V1      /      ');field(f,'PAGE',1)
def title(t,new=True,level=0):
    p=doc.add_paragraph(style=('Heading '+str(level) if level else 'Normal'))
    p.paragraph_format.page_break_before=new
    p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(12)
    style(p.add_run(t),21 if level!=2 else 17,blue,True)
def sub(t):
    p=doc.add_paragraph(style='Heading 3')
    p.paragraph_format.space_before=Pt(6);p.paragraph_format.space_after=Pt(5)
    style(p.add_run(t),12,teal,True)
def caption(tag,n,t):
    p=doc.add_paragraph();p.paragraph_format.space_before=Pt(3)
    style(p.add_run(tag+' '),9,blue,True);field(p,'SEQ '+tag+' \\* ARABIC',n)
    style(p.add_run('    '+t),9,blue)
    p.paragraph_format.keep_with_next=tag=='Table'
def table(k):
    data=tables[k];n=len(data[0]);t=doc.add_table(rows=0,cols=n);t.autofit=False
    weights=np.array({'summary':[1,2.7,.8],'paths':[1,2.1],'variants':[1,2,1,1],'cal':[1.5,1.3,1.3],'materials':[1,1,1.6,2.1],'mapping':[1.2,1,1.4,.8,.8,.8],'windows':[.55,.65,1.65,.85,.5,1,.97,.88,1,1.3],'basis':[1,1,1,1,2],'scores':[1.8, .5,1,1,1,1,1,1.3]}.get(k,([1,2.4,2] if n==3 else [1,2] if n==2 else [1]*n)))
    for c,v in zip(t.columns,weights):c.width=Cm(16.6*v/sum(weights))
    for j,row in enumerate(data):
        rr=t.add_row()
        if j==0:el(rr._tr.get_or_add_trPr(),'tblHeader')
        for c,txt in zip(rr.cells,row):
            el(c._tc.get_or_add_tcPr(),'shd',fill=blue if j==0 else 'EAF3F5' if j%2 else 'F5F8FA')
            p=c.paragraphs[0];p.paragraph_format.line_spacing=1.03
            p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(3.3)
            style(p.add_run(txt),8 if n>=8 else 9.3,'FFFFFF' if j==0 else ink,j==0)
    doc.add_paragraph().paragraph_format.line_spacing=Pt(2)
def eq(t,n):
    m=mathml2omml.convert(latex2mathml.converter.convert(t))
    m=m.replace("</m:groupChr><m:e>","</m:groupChrPr><m:e>")
    obj=parse_xml(m.replace('<m:oMath>','<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'))
    # LibreOffice requires explicit hidden optional degree and n-ary limits.
    for accent in list(obj.iter(qn("m:limUpp"))):
        if "".join(accent.find(qn("m:lim")).itertext())=="^":
            acc=OxmlElement("m:acc");pr=OxmlElement("m:accPr")
            char=OxmlElement("m:chr");char.set(qn("m:val"),"\u0302")
            pr.append(char);acc.append(pr);acc.append(accent.find(qn("m:e")))
            accent.getparent().replace(accent,acc)
    # A volume average requires a bar over its base, not a floating group character.
    for group in list(obj.iter(qn("m:groupChr"))):
        char = group.find(".//" + qn("m:chr"))
        if char is not None and char.get(qn("m:val")) == "¯":
            bar = OxmlElement("m:bar")
            props = OxmlElement("m:barPr")
            position = OxmlElement("m:pos")
            position.set(qn("m:val"), "top")
            props.append(position)
            bar.append(props)
            bar.append(group.find(qn("m:e")))
            group.getparent().replace(group, bar)
    for rad in obj.iter(qn("m:rad")):
        rad.insert(0,OxmlElement("m:deg"))
        pr=OxmlElement("m:radPr")
        flag=OxmlElement("m:degHide");flag.set(qn("m:val"),"1")
        pr.append(flag);rad.insert(0,pr)
    for nary in obj.iter(qn("m:nary")):
        for key in ["sub","sup"]:
            item=nary.find(qn("m:"+key))
            if item is None or not "".join(item.itertext()):
                flag=OxmlElement("m:"+key+"Hide");flag.set(qn("m:val"),"1");nary[0].append(flag)
    p=doc.add_paragraph();p.paragraph_format.tab_stops.add_tab_stop(Cm(8),WD_TAB_ALIGNMENT.CENTER)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(16.55),WD_TAB_ALIGNMENT.RIGHT)
    p.add_run('\t');p._p.append(obj);style(p.add_run('\t('+str(n)+')'),9,teal)
def fig(path,h):
    p=doc.add_paragraph();p.alignment=1;p.paragraph_format.keep_with_next=True
    with Image.open(path) as im:width=min(16.6,h*im.width/im.height)
    p.add_run().add_picture(str(path),width=Cm(width))
def picture(key):
    if key.startswith('i/'):return I/(key[2:]+'.png')
    if key.startswith('e/'):return E/(key[2:]+'.png')
    return (Path('results') if '/' in key else R/'figures')/(key+'.png')
lines=(R/'source/manuscript.txt').read_text().strip().splitlines()
toc={'#':[],'@':[],'%':[]}
pics=set();page=1
for l in lines:
    if not l:continue
    if l[0] in '#+!':page+=1
    if l[0] in toc:toc[l[0]].append((l.split('|')[1] if '|' in l else l[1:],page))
titletext='HEATWISE thermal digital twin'
doc.core_properties.title=titletext;doc.core_properties.author='Thermal systems research project'
bar(doc.add_paragraph(), 'HEATWISE     /     THERMAL SYSTEMS', 'INTERNAL REPORT     •     18 DEC 2026')
p=doc.add_paragraph()
p.paragraph_format.space_before=Pt(46)
style(p.add_run(titletext),29,blue,True)
style(doc.add_paragraph().add_run('From an air-cooled server to a physics-informed polynomial surrogate'),15,teal)
doc.add_paragraph().paragraph_format.space_after=Pt(12)
fig(picture('fins'),7)
doc.add_paragraph().paragraph_format.space_after=Pt(12)
sub('Release decision')
doc.add_paragraph('The frozen cubic reproduces steady CFD predictions closely. Its accuracy against the rack depends on the physical model and the operating regime. Use it for offline studies and cooling demonstrations.')
style(doc.add_paragraph().add_run('M1-A-cubic-v1     /     50 training solves     /     50 independent CFD checks'),10,blue,True)
sub('How closely does the cubic match its reference?')
for label, value in [('Independent CFD',test.rmse_K),('Experiment with no apparent throttling',score('normal').rmse),('Experiment including the hot window',score('all').rmse)]:
    bar(doc.add_paragraph(),label,f'{value:.3f} K RMSE')
counts={'@':0,'%':0,'=':0}
for l in lines:
    if not l:continue
    op,t=l[0],l[1:]
    if op in '#+!':title(t.split('|')[0],level={'#':1,'+':2,'!':0}[op])
    elif op=='^':sub(t)
    elif op=='=':
        counts[op]+=1;eq(t,counts[op])
    elif op in '@%':
        counts[op]+=1;k,short,desc=t.split('|')
        if op=='@':
            path=picture(k);pics.add(path);fig(path,11.4 if 'selection' in k else 8.6)
        caption('Figure' if op=='@' else 'Table',counts[op],short+'. '+desc)
        if op=='%':table(k)
    elif op=='~':
        group=t
        for num,(name,pg) in enumerate(toc[group],1):
            p=doc.add_paragraph();p.paragraph_format.space_after=Pt(3 if len(toc[group])>25 else 7)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(16.5),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
            if num==1:begin(p,{'#':r'TOC \o "1-1" \h \z','@':r'TOC \c "Figure" \h','%':r'TOC \c "Table" \h'}[group])
            style(p.add_run(('' if group=='#' else f'{num:02d}    ')+name+'\t'+str(pg)),9.5 if group=='@' else 10)
            if num==len(toc[group]):end(p)
    elif op=='&':
        for i,b in enumerate((R/'references/sources.txt').read_text().splitlines(),1):
            p=doc.add_paragraph();p.paragraph_format.space_after=Pt(6)
            style(p.add_run(f'[{i}]   '+b),9.2)
    elif op=='$':
        p=doc.add_paragraph()
        p.paragraph_format.space_after=Pt(1)
        run=p.add_run(t)
        run.font.name='Liberation Mono'
        run.font.size=Pt(8)
    elif op=='>':
        p=doc.add_paragraph();p.paragraph_format.space_after=Pt(4)
        style(p.add_run(t),10,blue,True)
    else:
        for tag,k in [('Figure','@'),('Table','%'),('Eq.','=')]:l=l.replace('{'+k+'}',tag+' '+str(counts[k]))
        doc.add_paragraph(l)
doc.save(R/'thermal_digital_twin_report.docx')
paths=set(pics) | {picture('fins'), B/'manifest.json', I/'scores.csv', I/'moments.csv', E/'metrics.csv', E/'windows.csv'}
for pat in ['scripts/workspace.py','scripts/results.tsv','configs/cfd/*.json','configs/experiments/*.json','configs/twin.json','data/raw/*.csv','data/raw/README.md','docs/paper.pdf','presentation/pdf/heatwise-thermal-twin-shortened.pdf','presentation/extend*.py','src/thermal_twin/*.py','models/M1-A-cubic-v1/*','data/derived/workload/*.csv','data/processed/steady_state.csv','configs/preprocessing_config.py','geometry/*.txt','data/synthetic/M1-v1-sequential/releases/M1-A-cubic-v1/*.csv','results/[0-9]*/*.csv','results/[0-9]*/*.json','results/21_synthetic_validation/*/*.csv','results/22_experimental_validation/*/*.csv','results/20_training_review/A/*.csv','report/source/*','report/scripts/*.py','report/references/*']:
    paths.update(Path('.').glob(pat))
paths.update(R/'tables'/(key+'.csv') for key in tables)
manifest=dict(title=titletext,counts=dict(figures=counts['@'],tables=counts['%'],equations=counts['='],planned_pages=page),contents=toc,inventory_sha256={str(p):sha(p) for p in sorted(paths) if p.is_file()})
(R/'report_manifest.json').write_text(json.dumps(manifest,indent=2))
print(manifest['counts'])
