"""Insert the paired signal audit between the setpoint decision and airflow study."""
from extend_relationships import ROOT, build

SLIDES = [
    ("5h.1", "Fan signals  |  Same order, different spacing", "fan_signals", [
        ("Four development cases", "Across 999 paired readings,", "Spearman correlation is 0.993.", "Within Case 5 it is 0.673."),
        ("15 steady windows", "Averaging measured S over the", "original windows preserves", "the exact ranking by F."),
        ("Coverage changes", "The 3D hull fills 22.7% of the", "input box with F and 17.4%", "with S. Both remain sparse.")],
     "Each signal is scaled separately in panel B. Use measured S for control and recompute numerical summaries for S.")
]

if __name__ == "__main__":
    build(SLIDES, ROOT/"results/01_audit/f-s-relationship", "Experimental audit",
          before="Airflow  |  Compare both inputs on the same measurements")
