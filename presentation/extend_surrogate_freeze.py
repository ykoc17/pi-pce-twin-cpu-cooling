"""Insert the approved decision immediately after the training recommendation."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11aw", "Final freeze  |  PI-PCE is the primary surrogate", "surfaces", [
        ("Approved STOP at 50", "First passing budget studied.", "No minimum sample count", "has been established."),
        ("Two cubic models", "PI-PCE leads for methodology.", "Standard PCE is the control.", "All 20 coefficients match."),
        ("Sampled constraints", "OLS already passes every check.", "No global sign guarantee or", "demonstrated sample savings.")],
     "Both models give the same predictions. Independent validation and moment checks await approval."),
]

if __name__ == "__main__":
    build(SLIDES, ROOT/"results/standard_pce/A", "Surrogate freeze", before="Thanks for listening!")
