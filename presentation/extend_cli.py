"""Record retirement of the raw-fan commands after the historical workflow slide."""
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib.pyplot as plt
from extend_relationships import build

slides = [("11bg", "Current workflow  |  Four experimental commands", "commands", [
    ("Update to the prior slide", "The CLI no longer imports", "legacy settings. Stage 03", "preserves the earlier results."),
    ("What stays shared", "The measured-S diagnostics", "and frozen cubics still use", "the same Legendre basis."),
    ("Reproduction", "Appendix C lists the separate", "CFD and regression modules", "and the release checks.")],
    "Use measured S for the twin. Keep F in the original steady-window selection to reproduce the experimental dataset.")]

if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.axis("off")
        ax.set_title("python -m thermal_twin <command>", loc="left", color="#17374e",
                     family="monospace", weight="bold", size=14)
        for i, (name, purpose) in enumerate([
            ("inspect", "Check the raw data structure"),
            ("audit", "Summarize measurement quality"),
            ("preprocess", "Recover the 19 steady windows"),
            ("setpoint", "Build the measured-S mapping"),
        ]):
            y = .85 - i * .23
            ax.axhspan(y-.09, y+.09, color="#eaf3f7")
            ax.text(.03, y, name, family="monospace", weight="bold", color="#006b80", va="center", size=13)
            ax.text(.36, y, purpose, color="#17374e", va="center", size=12)
        ax.set_ylim(0, 1)
        fig.savefig(Path(folder)/"commands.pdf", bbox_inches="tight")
        plt.close(fig)
        build(slides, Path(folder), "Repository guide", before="Thanks for listening!")
