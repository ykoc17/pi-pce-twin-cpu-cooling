"""Insert the development relationship slides once into the cumulative deck."""
import pymupdf as pdf

from extend_airflow import ROOT, TARGET, notes, slide, text

FIGURES = ROOT / "results/relationships"
SLIDES = [
    ("5d", "Fan control  |  Estimating the logged setpoint", "setpoint", [
        ("Four development cases", "999 records from cases 1, 2, 3", "and 5. The setpoint is recorded", "as a fraction. F has no verified unit."),
        ("Predicting omitted cases", "The cube root gives the smallest", "mean case RMSE at 0.77 percentage", "points. Power law gives 1.26."),
        ("Offline estimate only", "Use F from 0.120 to 0.766.", "The experiment does not establish", "the response to a new command.")],
     "S = 1.13339 times the cube root of F minus 0.12104. Case 4 remains reserved."),
    ("5e", "CPU allocation  |  How much of the power goes to CPU 1?", "split", [
        ("One representative server", "Divide total CPU power by nine.", "CPU 1 receives the observed share", "and CPU 2 receives the remainder."),
        ("15 steady windows", "CPU 1 shares span 49.6% to 62.5%.", "Vertical bars show the range", "across individual servers."),
        ("Keep variants open", "Compare 50% and 53.25% shares.", "A linear power rule barely changes", "the mean case error.")],
     "Mean omitted-case RMSE in percentage points of CPU 1 share    |    Equal 4.63     Constant 3.67     Linear 3.76"),
    ("5f", "CPU allocation  |  Three hot windows drive the association", "thermal_diagnostics", [
        ("Possible throttling", "CPU 2 averages around 94 °C", "in three windows. CPU 1 runs", "0.30 to 0.44 GHz faster."),
        ("Sensitivity check", "The correlation of frequency gap", "with CPU 1 share falls from 0.94", "to 0.27 without those windows."),
        ("Model implication", "Temperature and frequency reflect", "operating conditions. Keep them", "out of the power allocation rule.")],
     "The 94 °C screen is exploratory. The data contain no confirmed throttle flag."),
    ("5g", "Auxiliary loads  |  Electrical demand and air-side heat differ", "electrical", [
        ("Electrical residual", "Subtract CPU power from metered", "server power. The nine-server", "residual spans 284 to 1,226 W."),
        ("Electrical candidates", "Mean case RMSE is 70 W for a", "quadratic and 104 W for a line.", "The heat fraction remains unknown."),
        ("Energy balance", "Meter power exceeds estimated", "air-side heat by 208 to 557 W.", "Test alternative heat paths in CFD.")],
     "Crosses show calculated air-side heat minus CPU power. The difference cannot isolate individual loss mechanisms."),
]


def build(slides=SLIDES, figures=FIGURES, section="Empirical relationships",
          before="Polynomial Chaos Expansion"):
    temp = TARGET.with_suffix(".pending.pdf")
    with pdf.open(TARGET) as src, pdf.open() as extra:
        if any(slides[0][1] in page.get_text() for page in src):
            raise ValueError("These slides are already present")
        at = next(i for i, page in enumerate(src) if page.get_text().startswith(before))
        for code, title, stem, blocks, caption in slides:
            page = slide(extra, src[at-1], code, title, section)
            with pdf.open(figures / f"{stem}.pdf") as plot:
                page.show_pdf_page(pdf.Rect(9, 40, 298, 209), plot, 0)
            notes(page, blocks)
            text(page, 13, 218, caption, 6)
        with pdf.open(TARGET) as deck:
            deck.insert_pdf(extra, start_at=at)
            deck.save(temp, deflate=True)
        with pdf.open(temp) as result:
            assert len(result) == len(src) + len(extra)
            for i, old in enumerate(src):
                new = result[i if i < at else i+len(extra)]
                assert old.get_pixmap().digest == new.get_pixmap().digest
                assert len(old.get_links()) == len(new.get_links())
            print(f"Verified {len(src)} preserved pages and {len(extra)} additions")
    temp.replace(TARGET)


if __name__ == "__main__":
    build()
