"""Insert the compact report's evidence guide into the cumulative deck."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv

import matplotlib.pyplot as plt
from extend_relationships import ROOT, build

SLIDES = [
    ("11bh", "Internal report  |  Three errors, three questions", "evidence", [
        ("Chapters 1–6", "How well does one simulated", "server represent the rack?", "See the Case 4 flow check."),
        ("Chapters 7–9", "How closely does the cubic", "follow M1? Compare predictions", "on the same 50 test points."),
        ("Chapters 10–11", "What evidence is still needed", "for control? Appendix C gives", "the offline replay commands.")],
     "The two experimental groups share three windows. Adding the hot window changes the result within one reserved case.")
]

if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        with (ROOT / "report/tables/summary.csv").open() as stream:
            errors = [float(row["RMSE (K)"]) for row in csv.DictReader(stream)]
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.barh([2, 1, 0], errors, color=["#08736f", "#23588a", "#23588a"], height=.55)
        ax.set_yticks([2, 1, 0], ["50 CFD points", "3 clear windows", "All 4 windows"])
        for y, value in zip([2, 1, 0], errors):
            ax.text(value+.08, y, f"{value:.3f}", va="center", size=12, weight="bold")
        ax.set_xlim(0, 6.6)
        ax.set_xlabel("Root mean squared error (K)")
        ax.tick_params(labelsize=11, length=0)
        ax.set_title("Frozen cubic against CFD and rack sensors", loc="left", weight="bold", color="#17374e")
        ax.spines[:].set_visible(False)
        fig.savefig(Path(folder)/"evidence.pdf", bbox_inches="tight")
        plt.close(fig)
        build(SLIDES, Path(folder), "Internal report", before="Thanks for listening!")
