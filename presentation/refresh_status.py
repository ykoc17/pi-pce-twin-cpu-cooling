"""One-time editorial pass on the approved 78-page cumulative presentation."""
import pymupdf as pdf
from extend_airflow import TARGET, text, BLUE, GREEN, INK

KEEP = [0,4,7,10,14,22,23,24,26,25,19,20,21,27,28,29,30,35,40,42,46,48,50,52,*range(53,76),77]
# Only obsolete bodies are replaced. Keep the original headers, navigation and footers.
PANELS = {
26: ("Airflow  |  How prediction errors vary across cases", [
 ("Power dependence","The error correlation with CPU power ranges from -0.10 to +0.89 by case."),
 ("Inlet temperature","Within each case the absolute correlation stays below 0.10."),
 ("Model choice","Keep Q(S) as the flow input. Test load effects under independently varied cooling conditions.")]),
42: ("Measured-data benchmark  |  Predicting an omitted development case", [
 ("15 development windows","Fit on three of cases 1, 2, 3 and 5. Predict the fourth and repeat. Keep case 4 reserved."),
 ("Linear fit","Ordinary PCE gives 6.97 °C RMSE. The constrained fit gives 6.59 °C."),
 ("Quadratic fit","The ordinary fit is unstable at 992.66 °C RMSE. The constrained fit gives 3.22 °C. Sparse coverage limits how far we can generalize this result.")]),
48: ("Cooling control  |  The operator specifies the temperature limit", [
 ("External conditions","The twin receives CPU power and inlet temperature. It evaluates candidate fan setpoints S."),
 ("Engineering policy","Hardware engineers and operators specify the permissible CPU temperature. The observed 94 °C plateau is a screening clue, not an operating limit."),
 ("Control decision","Choose the lowest feasible S. If no setting satisfies the thermal constraint, warn the operator. Scheduling remains external.")]),
50: ("Project status  |  From measurements to verified simulations", [
 ("Stage I complete","The experimental analysis supports a power-based thermal model and a single cooling control. The workload replacement did not pass review."),
 ("Next: OpenFOAM","Verify the geometry, build a two-dimensional conjugate heat transfer case and check mesh convergence, energy balance and interface heat transfer."),
 ("After verification","Compare physical variants and calibrate with development cases. Generate synthetic training data only after the CFD model passes validation.")]),
56: ("A3  |  Dependence among the 15 development observations", [
 ("Inlet temperature and fan setpoint","Pearson r = 0.886 and Spearman rank correlation = 0.847. The experimental design couples the two settings."),
 ("CPU power","Pearson correlations are 0.172 with inlet temperature and 0.135 with fan setpoint. These summarize the selected windows only."),
 ("Sensitivity analysis","Independent reference distributions allow a controlled comparison of inputs. Use separate operational distributions for forecasting.")]),
64: ("B4  |  Why the ordinary quadratic fit became unstable", [
 ("Design matrix","Scale each training input to [-1, 1] and evaluate normalized Legendre terms. The ratio of largest to smallest singular value measures conditioning."),
 ("Full development design","15 observations support 4 linear or 10 quadratic coefficients. The condition number rises from 4.87 to 822."),
 ("Omitting case 3","Only ten rows remain for ten quadratic coefficients. The condition number reaches 7,878. Full rank alone cannot ensure stable predictions.")]),
66: ("C2  |  Planned comparison on synthetic CFD data", [
 ("Common training data","Use identical verified CFD temperatures, input scaling, polynomial bases and training budgets for both methods."),
 ("What changes","Ordinary PCE minimizes squared error. PI-PCE also imposes slope constraints where verified simulations support the proposed signs."),
 ("Independent checks","Compare errors on unseen CFD points. Separately assess the full prediction chain against reserved measurements.")]),
68: ("C4  |  Protecting the final validation case", [
 ("Development folds","Keep each case together. Fit airflow and other empirical mappings from the training cases of each fold. Use only development evidence to choose models."),
 ("Freeze before scoring","Lock the simulator, calibration, surrogate and assessment criteria. Predict case 4 using P, inlet temperature and S alone."),
 ("Report all four windows","Show signed errors, worst underprediction and support flags. Two windows fall outside the joint development hull. Label screening results separately.")]),
73: ("E1  |  From a measured input to a CFD boundary", [
 ("Inputs and outputs","The thermal model uses external CPU power P, inlet temperature and setpoint S. Predict the maximum settled CPU temperature and monitor pressure separately."),
 ("Flow allocation","Convert Q(S) from m³/h to m³/s. Under equal sharing and zero bypass, divide by nine and by the clear area of one server to obtain inlet speed."),
 ("Sensor comparison","A representative two-CPU simulation needs a validated link to the hottest of 18 interval means. A mesh peak alone cannot establish that link.")]),
74: ("E2  |  Monitoring and fallback", [
 ("At each decision","Read CPU temperatures, inlet temperature and power. Check data quality, model coverage and actuator tracking before recommending a setpoint."),
 ("If cooling is insufficient","Report unmet demand and issue a thermal warning. Recommend maximum cooling only if justified. Any workload reduction goes to the external scheduler."),
 ("After a change","Recheck measured temperatures and power. Cooling can restore CPU frequency and increase demand. Keep hardware protection active and validate model updates offline.")]),
75: ("E3  |  Minimum cooling effort under a thermal constraint", [
 ("Minimize S within the actuator limits","Require mean(T_max) + k × SD(T_max) to stay at or below T_safe. Optionally limit the change in S from its previous value."),
 ("Configurable policy parameters","Engineering requirements set T_safe. Risk policy sets k. Vary them in scenario studies and avoid counting the same safety allowance twice."),
 ("One-dimensional search","Use bisection only if the entire risk measure decreases or stays flat as S rises. Otherwise search all feasible intervals. The constraint cannot guarantee absence of throttling.")]),
77: ("F1  |  What still needs engineering review?", [
 ("Thermal policy","Obtain an approved T_safe for the sensor definition and hardware. Confirm the uncertainty allowance and treatment of short temperature excursions."),
 ("Airflow and pressure","Verify fan command semantics, flow sharing and pressure tap locations. Resolve the Pa versus kPa discrepancy with the experiment owners."),
 ("Power and heat paths","Check the CPU position labels, heat sink assumptions and the fraction of auxiliary power entering the modeled air. Verify the load forecast under changing cooling.")])
}


def edit(page, i, number):
    additions=[]
    def change(rect, value="", size=8, bold=False, color=INK, at=None):
        x,y,r,b=rect
        page.add_redact_annot(pdf.Rect(rect),fill=False)
        if value:
            additions.append((*(at or (x,b-1)),value,size,bold,color))
    def phrase(old,new,size=7.6):
        rects=page.search_for(old)
        assert len(rects)==1,(i,old,rects)
        r=rects[0]
        change((r.x0+.2,r.y0+1,r.x1-.2,r.y1-1),new,size,at=(r.x0,r.y1-1.6))
    if i==0:
        change((13,209,59,217),"15.12.2026",8)
    if i==4:
        change((90,176,364,187),"Goal: minimize cooling effort for the supplied CPU load within a thermal limit",8,True,BLUE,(78,185))
    if i==7:
        change((217,181,279,190),"fan setpoint S.",8,at=(218,188))
    if i==10:
        change((16,150,435,180),"Next, use verified CFD simulations to generate training data for both surrogate models.",8,True,BLUE,(20,165))
    if i==19:
        change((303,151,444,207),"CFD starting point",8,True,BLUE,(304,162))
        additions.extend([(304,175,"Start with equal shares. Test",7.3),(304,185,"unequal splits as a sensitivity",7.3),(304,195,"study after screening hot cases.",7.3)])
    if i==22:
        change((303,151,444,208),"Why keep F?",8,True,BLUE,(304,162))
        additions.extend([(304,175,"F is the raw tunnel signal. Its unit",7.3),(304,185,"is unverified. We retain it for the",7.3),(304,195,"airflow comparison only.",7.3)])
    if i in PANELS:
        title,blocks=PANELS[i]
        change((12,17,442,29),title,9.5,True,BLUE,(13,25))
        change((8,32,445,223) if i!=26 else (301,35,445,210))
    if i==40:
        change((16,38,435,50),"Use the same training targets for both fits and test the expected heating and cooling trends.",8,False,INK,(21,47))
    if i==46:
        change((10,176,440,205),"For each candidate S, hold external power fixed and propagate uncertainty in inlet temperature.",8,at=(14,185))
        additions.append((14,198,"Use the resulting mean and standard deviation to evaluate thermal risk.",8))
    if i==54:
        phrase("Model input","Recorded channel",6.6)
    if i==55:
        change((13,17,398,29),"A2  |  Historical coverage of the raw fan signal F",9.5,True,BLUE,(13,25))
        change((245,146,439,193),"3. Thermal screening",8,True,BLUE,(249,157))
        additions.extend([(249,169,"Keep all 19 windows. Screen individual CPU",7),
                          (249,179,"temperatures, frequencies and power separately",7),
                          (249,189,"for the workload study.",7)])
    if i==59:
        change((264,80,440,219))
    if i==61:
        phrase("Raw fan signal [unit unverified]","Fan setpoint S [fraction]",7)
    if i==63:
        change((12,108,442,117))
        additions.extend([(13,115,"Fan setpoint S",7),(175,115,"0.435091",7),(298,115,"0.902143",7),(412,115,"fraction",7)])
    if i==65:
        phrase("measured-data fit only","unconstrained fit",7.5)
        change((12,45,428,56),"Both methods use identical targets and the same polynomial basis.",8,True)
    if i in [40,65,67,69,71,72]:
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines",[]):
                for span in line["spans"]:
                    for char in span["chars"]:
                        if char["c"]!="F" or len(span["chars"])>2: continue
                        r=pdf.Rect(char["bbox"])
                        if r.y0<30 or r.y1>208: continue
                        x,y=char["origin"]
                        change((r.x0+.7,r.y0+1,r.x1-.7,r.y1-1),"S",span["size"]*.94,at=(x,y))
    if i==71:
        phrase("0.4","0.6",7)
    if i in range(19,31):
        change((13,230,25,239),f"5{chr(97+number-5)}",5,True,BLUE,(15,236))
    if i not in (0,26) and i not in range(19,31):
        for r in page.search_for("01.12.2026"):
            change((r.x0+.5,r.y0+.5,r.x1-.5,r.y1-.5),"15.12.2026",4.3,False,BLUE,(r.x0,r.y1-.7))
    if page.first_annot:
        page.apply_redactions(images=0,graphics=0)
    for args in additions: text(page,*args)
    if i in PANELS:
        narrow=i==26
        page.draw_rect((301,34,446,210) if narrow else (6,32,447,224),fill=(1,1,1),width=0)
        for j,(head,body) in enumerate(blocks):
            x,y=(304,52+55*j) if narrow else (21,54+61*j)
            if not narrow:
                page.draw_rect((13,y-14,440,y+35),fill=(.94,.96,.98),width=0)
            text(page,x,y,head,8 if narrow else 9,True,BLUE)
            area=pdf.Rect(x,y+5,439 if narrow else 431,y+44 if narrow else y+35)
            if i==75 and j==0:
                import io
                from matplotlib.mathtext import math_to_image
                buffer=io.BytesIO()
                math_to_image(r"$\min_S\ S\quad \mathrm{s.t.}\quad \mu_T(S)+ k\sigma_T(S) \leq T_{\mathrm{safe}},\quad S_{\min} \leq S \leq S_{\max}$",buffer,format="pdf")
                with pdf.open(stream=buffer.getvalue(),filetype="pdf") as eq:
                    page.show_pdf_page(pdf.Rect(22,57,248,74),eq,0)
                text(page,21,84,"Optionally bound the change from the previous fan setpoint. Keep CPU power and inlet conditions external.",7.7)
                continue
            assert page.insert_textbox(area,body,fontsize=7.2 if narrow else 8.3,color=INK)>=0,(i,body)
        if i in (42,48):
            text(page,14,219,"Validation protocol: C4" if i==42 else "Details:   E1    E2    E3",6,True,BLUE)
    if i==59:
        page.draw_rect((262,81,443,220),fill=(1,1,1),width=0)
        for j,(head,body) in enumerate([
            ("Original selection","The plot shows raw F, which helped identify stable periods."),
            ("Current inputs","Average P, inlet temperature and measured S over those same windows."),
            ("Temperature target","Average each CPU first, then take the largest of the 18 means.")]):
            y=94+42*j
            text(page,267,y,head,8,True,BLUE)
            page.insert_textbox((267,y+4,438,y+38),body,fontsize=7.5,color=INK)


def build():
    temp=TARGET.with_suffix(".review.pdf")
    with pdf.open(TARGET) as src,pdf.open() as out:
        assert len(src)==78
        for n,i in enumerate(KEEP):
            out.insert_pdf(src,from_page=i,to_page=i,links=False,final=int(n==len(KEEP)-1))
            edit(out[n],i,n)
        for n,i in enumerate(KEEP):
            for link in src[i].get_links():
                area=link["from"]
                if "uri" in link:
                    out[n].insert_link(dict(kind=pdf.LINK_URI,uri=link["uri"],**{"from":area}))
                elif "page" in link:
                    target=link["page"]
                    if i==42 and target==68: area=pdf.Rect(13,211,85,222)
                    if i==48 and target in (73,74,75):
                        x=38+(target-73)*14
                        area=pdf.Rect(x,211,x+14,222)
                    out[n].insert_link(dict(kind=pdf.LINK_GOTO,page=KEEP.index(target),to=pdf.Point(0,0),**{"from":area}))
        out.set_toc([[1,title,KEEP.index(i)+1] for title,i in [
            ("Introduction",0),("Experimental evidence",14),("Surrogate models",35),
            ("Cooling control",48),("Appendix",53)]])
        out.set_metadata(src.metadata)
        out.save(temp,garbage=4,deflate=True)
    with pdf.open(temp) as check:
        for i,page in zip(KEEP,check):
            print(i, " ".join(page.get_text().split())[:65]) if i in PANELS else None
            if i in [40,65,67,69,71,72]: print(i,[w[4] for w in page.get_text("words") if "F" in w[4]])
            if i in [0,4,7,10,19,22,26,40,42,48,54,59,61,63,65,67,69,71,72,75]:
                page.get_pixmap().save(f"/tmp/rev{i}.png")
        assert len(check)==len(KEEP)
        with pdf.open(TARGET) as src:
            for n,i in enumerate(KEEP):
                before=src[i].get_links()
                after=check[n].get_links()
                assert len(before)==len(after)
                for a,b in zip(before,after):
                    if "page" in a:
                        assert b["page"]==KEEP.index(a["page"])
                    else:
                        assert a["uri"]==b["uri"]
        print(len(check),sum(len(q.get_links()) for q in check))
    temp.replace(TARGET)


if __name__=="__main__":
    build()
