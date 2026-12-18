"""Static illustrations for the manuscript only."""
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,Rectangle
import numpy as np
import csv
D=Path('report/figures')
blue,teal,orange,ink='#23588a','#087975','#bb4d22','#15354a'
plt.rcParams.update({'font.size':12,'text.color':ink,'axes.spines.top':False,'axes.spines.right':False})
def finish(name):
    plt.savefig(D/(name+'.png'),dpi=280,bbox_inches='tight',pad_inches=.12)
    plt.close()
def diagram(name,rows,edges,solid=()):
    fig,a=plt.subplots(figsize=(11,1.48*len(rows)))
    a.set(xlim=(-.55,2.55),ylim=(len(rows)-.53,-.53))
    a.axis("off")
    for i,txt in enumerate('|'.join(rows).split('|')):
        if not txt:continue
        x,y=i%3,i//3
        c=orange if txt.startswith('!') else teal if i in solid else blue
        a.add_patch(FancyBboxPatch((x-.407,y-.321),.814,.642,boxstyle='round,pad=0.01,rounding_size=0.05',fc=c if i in solid else 'white',ec=c,lw=1.6))
        a.text(x,y,txt.strip('!').replace('/','\n'),ha='center',va='center',color='white' if i in solid else c,weight='bold',size=11.6)
    for edge in edges.split():
        i,j=map(int,edge[:2])
        x,y=i%3,i//3
        u,v=j%3,j//3
        dx,dy=.42*np.sign(u-x),.34*np.sign(v-y)
        a.annotate('',(u-dx,v-dy),(x+dx,y+dy),arrowprops=dict(arrowstyle='-|>',mutation_scale=15,color=orange if '!' in edge else ink,lw=1.6))
    if name in ('rig','architecture'):
        y=1 if name=='rig' else 2
        a.set_ylim(y+.76,-.53)
        a.plot([2,2,0],[y+.34,y+.6,y+.6],color=ink,lw=1.4)
        a.annotate('',(0,y+.32),(0,y+.63),arrowprops=dict(arrowstyle='-|>',mutation_scale=15,color=ink,lw=1.4))
        a.text(1,y+.60,' Pressure feedback ' if name=='rig' else ' Applied cooling ',ha='center',va='center',size=10,bbox={'fc':'white','ec':'none','pad':1})
    finish(name)
diagram('rig',['Tunnel fan/actuator S|Venturi flow Q/Inlet sensors|Nine passages/18 CPUs','Pressure control/rack taps|Power and on-die/telemetry|Exhaust air/outlet sensors'],'01 12 25 24 30',range(6))
diagram('architecture',['HEATWISE/windows + Q(S)|M1 CFD/synthetic cases|Frozen PI-PCE/version 1','Operational log/quality + residuals|Slow review/validate replacement|Fast proposal/local risk + SQP','Server system/telemetry|!Safety authority/sensors + limits|Cooling actuator/feedback'],'01 12 34 41 25 57! 67! 78! 63 45',(0,1,2))
diagram('local',['Fixed power P/command S|Global cubic/20 coefficients|Inlet interval/centre ± δ','Conditional/mean and SD|Four coefficients/in local basis|Evaluate at four/Gauss nodes'],'01 21 15 54 43')
diagram('sqp',['Bounded iterate/compute risk|Linearize and/form scalar QP|Direction and/multipliers','KKT + original/risk checks|Damp or reset/curvature|Merit line search/recheck risk'],'01 12 25 54 43 30')
diagram('fast',['Sample + align/P, inlet, status|Quality + support/check settling|Local projection/compute moments','Pass to safety/log decision|Verify original/limits + rate|Minimize S/in allowed range','!Invalid input/withhold proposal|!Infeasible or stale/escalate|!Solver failure/reject candidate'],'01 12 25 54 43 36! 47! 58! 67! 87!')
diagram('slow',['Archive qualified/steady windows|Monitor bias +/regime coverage|Investigate sensors/and physics','Fresh CFD design/versioned labels|Recheck mesh/and conservation|Refit identifiable/parameters only','Refit both/check signs|Independent/test gate|Approve release/or roll back'],'01 12 25 54 43 36 67 78')
diagram('safety',['Independent/live telemetry|Valid + safe?/check watchdog|Feasible, fresh/command?','!Reject proposal/alarm and latch|!Approved fallback/increase cooling|Apply command/check tracking','!Escalate hardware/protection|!Heat persists or/no feedback|Observe physical/response'],'01 12 25 58 13! 24! 34! 47! 87! 76!')
fig,a=plt.subplots(figsize=(11,3.8))
a.axis('off');a.set(xlim=(0,12),ylim=(0,4))
for j,t in enumerate(['Resolved schematic','M0   /   inactive air','M1   /   effective zone']):
    x=j*4+.3
    a.text(x+1.6,3.65,t,ha='center',weight='bold')
    a.add_patch(Rectangle((x,.45),3.2,.43,color=ink))
    a.text(x+1.6,.65,'Conducting base',ha='center',va='center',color='white')
    if not j:
        for xx in np.linspace(x+.15,x+2.94,8):a.add_patch(Rectangle((xx,.88),.1,2.05,color=blue))
    else:
        a.add_patch(Rectangle((x,.88),3.2,2.1,fc='#d8efeb' if j==2 else '#edf2f6',ec=teal,ls='--'))
        a.text(x+1.6,2.43,'Drag + exchange' if j==2 else 'Free passage',ha='center')
        a.annotate('',(x+3,1.85),(x+.15,1.85),arrowprops=dict(arrowstyle='->',color=blue,lw=2))
        if j==2:
            for xx in [x+.6,x+1.6,x+2.6]:a.annotate('',(xx,1.7),(xx,.87),arrowprops=dict(arrowstyle='->',color=orange,lw=2))
finish('fins')
fig,(a,b)=plt.subplots(1,2,figsize=(11,4.2),layout='constrained')
x=np.linspace(-1,1,201)
for j in range(4):a.plot(x,np.sqrt(2*j+1)*np.polynomial.legendre.Legendre.basis(j)(x),label=f'j = {j}')
a.set(xlabel='Canonical input',ylabel='Orthonormal mode');a.legend(ncol=2,fontsize=10)
b.axvspan(0,2,color='#d8efeb'); b.axvline(0,color=teal)
for r in [.3,.65,1,1.5]:b.add_patch(plt.Circle((-.65,0),r,fc='none',ec=blue,lw=1))
b.scatter([-.65,0,.81],[0,0,.75],c=[orange,teal,ink],s=56)
b.set(xlim=(-2,2),ylim=(-1.5,1.5),xlabel='Transformed coefficient 1',ylabel='Coefficient 2')
for xx,yy,t in [(-1.22,-.21,'OLS'),(.1,-.21,'Constrained'),(.16,.97,'Feasible OLS')]:b.text(xx,yy,t)
finish('basis')
def example():
    s=np.linspace(.45,.90,300)
    mu=84.05-10*s+2*s**2
    sd=np.sqrt((1.03-.2*s)**2/3+.01/5+.0004/7)
    opt=.5777367767952634
    fig,(a,b)=plt.subplots(1,2,figsize=(11,4.2),layout='constrained')
    for u in [.5,.7,.9]:
        y=84-10*u+2*u*u+(1-.2*u)*x+.15*x*x+.05*x**3
        a.plot(35+x,y,label=f'S = {u}')
    a.set(xlabel='Illustrative inlet (°C)',ylabel='Toy peak (°C)');a.legend()
    b.axvspan(.45,opt,color='#fbe6df');b.axvspan(opt,.90,color='#d8efeb')
    b.plot(s,mu,label='Mean',c=blue);b.plot(s,mu+2*sd,label='Mean + 2 SD',c=ink)
    b.axhline(80,c=orange,ls='--',label='Toy limit');b.scatter(opt,80,c=orange,zorder=4)
    b.text(.457,76.4,'Infeasible',size=10);b.text(.63,81.25,'Feasible')
    b.annotate('S* ≈ 0.578',(opt,80),(.675,80.42),arrowprops={'arrowstyle':'->'})
    b.set(xlabel='Fan fraction',ylabel='Toy temperature (°C)',ylim=(75.6,82));b.legend(fontsize=9,loc='lower center',ncol=3)
    finish('example')
    nodes,w=np.polynomial.legendre.leggauss(4)
    with open('report/tables/illustration.csv','w') as f:
        out=csv.writer(f);out.writerow(['S','mean','variance','SD','g','gradient','direction'])
        for u in [.5,.5762681360729778,.5777362324170592,opt]:
            z=1.03-.2*u;m=84.05-10*u+2*u*u;v=z*z/3+.01/5+.0004/7
            g=m+2*np.sqrt(v)-80;h=-10+4*u-.4*z/(3*np.sqrt(v))
            t=m-.05+(1-.2*u)*nodes+.15*nodes**2+.05*nodes**3
            co=(t*w/2)@np.polynomial.legendre.legvander(nodes,3)*np.sqrt([1,3,5,7])
            np.testing.assert_allclose(co,[m,z/np.sqrt(3),.1/np.sqrt(5),.02/np.sqrt(7)],atol=1e-12)
            np.testing.assert_allclose(v,co[1:]@co[1:])
            out.writerow([u,m,v,np.sqrt(v),g,h,-g/h])
        assert abs(g)<1e-10
example()
fig,a=plt.subplots(figsize=(11,4.2))
a.axis('off');a.set(xlim=(-.48,3.48),ylim=(8,-1))
for i,t in enumerate(['Plant','Optimizer','Safety','Archive']):
    a.text(i,-.4,t,ha='center',weight='bold')
    a.plot([i,i],[0,8],color='#aabecb',ls='--')
for j,(i,k,t) in enumerate([(0,2,'Independent temperatures and health'),(0,1,'Power and inlet'),(1,2,'Candidate + status'),(2,0,'Approved S or fallback'),(0,2,'Tracking and heat response'),(2,3,'Decision record'),(0,3,'Settled observations'),(3,1,'Approved version only')]):
    a.annotate('',(k,j+.55),(i,j+.55),arrowprops={'arrowstyle':'->','color':orange if i==2 else blue,'lw':1.6})
    a.text((i+k)/2,j+.39,t,ha='center',fontsize=10)
finish('sequence')
