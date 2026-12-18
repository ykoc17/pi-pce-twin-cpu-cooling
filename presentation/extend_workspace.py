"""Insert the repository map after validation in the cumulative deck."""
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib.pyplot as plt
from extend_relationships import build

SLIDES = [
    ("11be", "Reproducibility  |  Finding the evidence", "guide", [
        ("Physical models", "M0 and M1 share the solver", "pipeline. Browse local cases in", "runs/by_model after indexing."),
        ("One frozen release", "M1-A-cubic-v1 contains both", "cubic surrogates and the M1", "configuration used for training."),
        ("New parameter studies", "Use a separate study folder.", "Start from raw measurements", "or the 50 training solutions.")],
     "Use scripts/workspace.py verify to check the frozen records before comparing a new study with the reference run.")
]

if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.axis("off")
        for i, (span, label) in enumerate([
            ("01–06", "Measurements and input mappings"),
            ("07–10", "Geometry and baseline verification"),
            ("11–15", "M1 development and CFD validation"),
            ("16–17", "Sampling design and training data"),
            ("18–20", "PCE fitting and training review"),
            ("21–22", "Synthetic and experimental validation"),
        ]):
            y = .85 - i * .15
            ax.axhspan(y-.06, y+.06, color="#eaf3f7")
            ax.text(.03, y, span, weight="bold", color="#006b80", va="center", size=13)
            ax.text(.22, y, label, color="#17374e", va="center", size=13)
        ax.set_ylim(0, 1)
        ax.set_title("Numbered folders in results/", loc="left", weight="bold", color="#17374e")
        fig.savefig(Path(directory)/"guide.pdf", bbox_inches="tight")
        plt.close(fig)
        build(SLIDES, Path(directory), "Repository guide", before="Thanks for listening!")
