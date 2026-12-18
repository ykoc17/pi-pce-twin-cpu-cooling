"""Show the distinction between historical analyses and the released twin."""
from pathlib import Path
from tempfile import TemporaryDirectory
import matplotlib.pyplot as plt
from extend_relationships import build

slides = [("11bf", "Reproduction  |  Which fan input belongs where?", "inputs", [
    ("Historical studies", "Raw F helps identify windows.", "Earlier regressions used F.", "Their settings live in legacy/."),
    ("Released twin", "Supply the measured setpoint S.", "M1 uses Q(S). Both cubics", "take S directly."),
    ("Reproduction guide", "Appendix C covers isolated", "studies, validation rules and", "the frozen release check.")],
    "The command line still imports the historical settings during startup. The frozen predictors use their own release files.")]

if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.axis("off")
        for y, title, detail in [(.85, "19 steady windows", "Retain the original case and time identifiers"),
                                 (.51, "CFD development", "P, inlet temperature and Q(S)  →  M1"),
                                 (.17, "Frozen prediction", "P, inlet temperature and S  →  maximum CPU temperature")]:
            ax.axhspan(y-.12, y+.12, color="#eaf3f7")
            ax.text(.04, y+.025, title, color="#006b80", weight="bold", size=14)
            ax.text(.04, y-.065, detail, color="#17374e", size=11)
        ax.set_ylim(0, 1)
        fig.savefig(Path(folder)/"inputs.pdf", bbox_inches="tight")
        plt.close(fig)
        build(slides, Path(folder), "Repository guide", before="Thanks for listening!")
