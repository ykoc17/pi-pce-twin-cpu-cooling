"""Insert the airflow update after preprocessing, preserving all original pages."""

import json
from pathlib import Path

import pandas as pd
import pymupdf as pdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/airflow"
NAME = "heatwise-thermal-twin-shortened"
SOURCE = ROOT / "presentation" / NAME / "pdf" / f"{NAME}.pdf"
TARGET = ROOT / "presentation/pdf" / SOURCE.name
BLUE = (0, .32, .62)
GREEN = (0, .44, .35)
INK = (.08, .14, .2)


def text(page, x, y, value, size=8, bold=False, color=INK):
    font = "hebo" if bold else "helv"
    assert x + pdf.get_text_length(value, fontname=font, fontsize=size) < 447, value
    page.insert_text((x, y), value, fontname=font, fontsize=size, color=color)


def slide(doc, original, code, title, section="Airflow update"):
    rect = original.rect
    page = doc.new_page(width=rect.width, height=rect.height)
    text(page, 13, 25, title, 9.5, True, BLUE)
    for y in [30, 225]:
        page.draw_line((13, y), (440, y), color=(.5,)*3, width=.4)
    logo = pdf.Rect(364, 226, 447, 254)
    page.insert_image(logo, pixmap=original.get_pixmap(matrix=pdf.Matrix(4, 4), clip=logo))
    text(page, 15, 236, code, 5, True, BLUE)
    text(page, 45, 236, "Physics-Informed PCE   |   Yagiz Koc / Ina Dzhingarska   |   " + section, 5, color=BLUE)
    return page


def plot(page, name):
    with pdf.open(OUT / f"{name}.pdf") as src:
        page.show_pdf_page(pdf.Rect(9, 40, 298, 209), src, 0)


def notes(page, blocks):
    for i, (heading, *lines) in enumerate(blocks):
        y = 52 + i*55
        text(page, 304, y, heading, 8, True, BLUE)
        for j, line in enumerate(lines):
            text(page, 304, y+13+10*j, line, 7.3)


def build():
    if TARGET.exists():
        with pdf.open(TARGET) as current, pdf.open(SOURCE) as original:
            if len(current) > len(original) + 3:
                raise ValueError("The cumulative deck has later additions. Rebuild in a separate checkout.")
    model = json.loads((OUT / "model.json").read_text())
    assert model["selected"] == "cube_root" and model["development_cases"] == [1, 2, 3, 5]
    scores = pd.read_csv(OUT / "metrics.csv").query("sample == 'pooled_oof'").set_index("model")
    with pdf.open(SOURCE) as src, pdf.open(SOURCE) as deck, pdf.open() as extra:
        at = next(i for i, page in enumerate(src) if page.get_text().startswith("Polynomial Chaos Expansion"))
        assert "Preprocessing" in src[at-1].get_text()
        page = slide(extra, src[at-1], "5a", "Airflow mapping  |  From the tunnel signal to measured flow")
        plot(page, "curves")
        notes(page, [
            ("Four development cases", "999 five-minute records from", "cases 1, 2, 3 and 5. Case 4 stays", "reserved for final validation."),
            ("What the sensors report", "F is the raw tunnel fan signal.", "Its unit is unverified. The fan", "setpoint is a separate fraction."),
            ("What the twin uses", "The venturi meter supplies Q in", "m³/h. We estimate Q from F and", "keep P, inlet temperature and F", "as the three model inputs.")])
        text(page, 13, 218, "HEATWISE air-cooling data   |   Diamonds show case means. Fits use individual measurements.", 6)
        page = slide(extra, src[at-1], "5b", "Model comparison  |  Predicting a complete omitted case")
        text(page, 14, 48, "Fit on three development cases and predict the fourth. Repeat for all four groups.", 8.5)
        for i, key in enumerate(["Model", "linear", "quadratic", "power", "cube_root"]):
            y = 74 + 18*i
            if i in (0, 4):
                page.draw_rect((13, y-12, 440, y+5), fill=(.93,.96,.98) if not i else (.87,.96,.93), width=0)
            if not i:
                values = ["Model", "Pooled R²", "MAE", "RMSE", "Mean case RMSE"]
            else:
                row = scores.loc[key]
                values = ["Offset cube root" if i==4 else ("Power law" if i==3 else key.title()),
                          f"{row.R2:.4f}", f"{row.MAE:.2f}", f"{row.RMSE:.2f}",
                          f"{model['models'][key]['mean_case_RMSE']:.2f}"]
            for x, val in zip([19, 142, 223, 283, 354], values):
                text(page, x, y, val, 8, i in (0,4), GREEN if i==4 else BLUE if not i else INK)
        text(page, 14, 164, "Errors in m³/h. The final column gives each case equal weight. Other columns pool all omitted records.", 7)
        c = model["models"]["cube_root"]["coefficients"]
        text(page, 14, 188, f"Q(F) = {c['b']:.3f} F", 12, True, BLUE)
        text(page, 106, 182, "1/3", 7, True, BLUE)
        text(page, 119, 188, f"- {abs(c['a']):.3f}   m³/h", 12, True, BLUE)
        text(page, 14, 205, "This two-parameter fit has the lowest mean case error. Its offset is empirical.", 8.5)
        page = slide(extra, src[at-1], "5c", "Validation  |  Where the airflow estimate is uncertain")
        plot(page, "residuals")
        notes(page, [
            ("Outside the training range", "Omitting case 1 or 5 tests an", "endpoint. Without case 5 the", "quadratic turns downward."),
            ("Inside the range", "Cases 2 and 3 lie in gaps.", "Case 2 gives the largest cube-root", "RMSE at 4.75 m³/h."),
            ("Operating limits", "The fit is positive and increasing", "from F = 0.120 to 0.766. Gaps", "remain sparsely supported.", "Do not extend the fit to zero.")])
        text(page, 13, 218, "Errors are prediction minus measurement. Vertical scales differ across panels.", 6)
        deck.insert_pdf(extra, start_at=at)
        TARGET.parent.mkdir(exist_ok=True)
        deck.save(TARGET, deflate=True)
        with pdf.open(TARGET) as result:
            assert len(result) == len(src) + len(extra)
            for i, old in enumerate(src):
                new = result[i if i < at else i+len(extra)]
                assert old.get_pixmap().digest == new.get_pixmap().digest
                assert len(old.get_links()) == len(new.get_links())
            print(f"Verified {len(src)} original pages in {TARGET.name}")


if __name__ == "__main__":
    build()
