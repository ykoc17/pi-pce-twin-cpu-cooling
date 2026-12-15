"""Record the approved Stage II scope after the original outlook."""
import pymupdf as pdf
from extend_airflow import BLUE, GREEN, TARGET, slide, text

TITLE = "Approved Stage II design  |  The twin controls cooling only"


def build():
    temp = TARGET.with_suffix(".pending.pdf")
    with pdf.open(TARGET) as src, pdf.open() as extra:
        if any(TITLE in page.get_text() for page in src):
            raise ValueError("Approval already recorded")
        at = next(i for i, page in enumerate(src) if page.get_text().startswith("Thanks for listening"))
        page = slide(extra, src[at-1], "11a", TITLE, "Design review   |   15 Dec 2026")
        text(page, 13, 49, "Keep CPU power as an external input. Choose the lowest feasible fan setpoint.", 10, True, GREEN)
        for x, label, first, second in [
            (13, "External conditions", "Total CPU power P in watts", "Inlet air temperature in °C"),
            (161, "Thermal prediction", "For each setpoint S, estimate", "the hottest settled CPU mean."),
            (309, "Only control variable", "Set the tunnel fan fraction S.", "Scheduling stays external.")]:
            page.draw_rect((x,63,x+131,111),fill=(.93,.96,.98),width=0)
            text(page,x+6,76,label,8,True,BLUE)
            text(page,x+6,90,first,7.5)
            text(page,x+6,101,second,7.5)
        for x in [147,295]:
            page.draw_line((x,87),(x+10,87),color=BLUE)
            page.draw_polyline([(x+6,84),(x+10,87),(x+6,90)],color=BLUE)
        text(page,13,131,"Decision rule",9,True,BLUE)
        text(page,13,146,"Minimize S within actuator limits. The predicted mean temperature plus k standard deviations must",8)
        text(page,13,157,"stay below the operating limit. If no setting qualifies, issue a warning and escalate to the operator.",8)
        text(page,13,177,"What Stage II must verify",9,True,BLUE)
        text(page,13,191,"Check how cooling changes CPU power and whether the fan follows commands. Establish a defensible",8)
        text(page,13,202,"temperature limit and uncertainty margin before use. The 94 °C screening value is not a safety limit.",8)
        text(page,13,218,"This decision supersedes earlier proposals to optimize CPU power or workload. Case 4 remains reserved.",6)
        with pdf.open(TARGET) as deck:
            deck.insert_pdf(extra,start_at=at)
            deck.save(temp,deflate=True)
        with pdf.open(temp) as result:
            assert len(result)==len(src)+1
            def shifted(i):
                return i + (i >= at)
            for i, old in enumerate(src):
                new=result[shifted(i)]
                assert old.get_pixmap().digest == new.get_pixmap().digest
                assert len(old.get_links()) == len(new.get_links())
                for a,b in zip(old.get_links(),new.get_links()):
                    assert shifted(a.get("page",-1)) == b.get("page",-1)
            print(len(result),at+1)
    temp.replace(TARGET)


if __name__=="__main__":
    build()
