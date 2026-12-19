"""Insert the revised report's conclusion before the closing slide."""
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib.pyplot as plt
from extend_relationships import build

SLIDES = [
    ("11bi", "Conclusion  |  What the two validation steps establish", "freeze", [
        ("Physical model", "One held-out case tests the", "rack approximation. The hot", "window dominates its error."),
        ("Surrogate", "Both cubics match M1 closely.", "The constraints did not change", "the cubic coefficients."),
        ("Scope", "Use the twin for offline studies.", "Live control needs independent", "evidence and protection.")],
     "In the revised report, Chapter 1 describes proposed control, Chapter 9 compares errors and Chapter 10 gives the conclusion.")
]

if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.axis("off")
        for i, (step, label) in enumerate([
            ("01", "Freeze calibrated M1"),
            ("02", "Compare M1 with Case 4"),
            ("03", "Train and select on 50 M1 solutions"),
            ("04", "Freeze both cubic predictors"),
            ("05", "Test on 50 new M1 solutions and revisit Case 4"),
        ]):
            y = .88 - i * .19
            ax.axhspan(y-.075, y+.075, color="#e1f1ee" if i in (0, 3) else "#eef4f7")
            ax.text(.035, y, step, weight="bold", color="#08736f", va="center", size=13)
            ax.text(.125, y, label, color="#17374e", va="center", size=12)
        ax.set_ylim(0, 1)
        fig.savefig(Path(folder)/"freeze.pdf", bbox_inches="tight")
        plt.close(fig)
        build(SLIDES, Path(folder), "Revised report", before="Thanks for listening!")
