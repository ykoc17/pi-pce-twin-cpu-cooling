"""Insert the workload study after the setpoint migration."""
from extend_relationships import ROOT, build

SLIDES = [
    ("5m", "Workload  |  What does the experiment measure?", "levels", [
        ("Five protocol levels", "The paper describes stress-ng", "from idle to full load. There is", "no timestamped command log."),
        ("A scaling discrepancy", "Reported average utilization is", "twice the available server mean.", "Full load reads about 103%."),
        ("Provisional bands", "Use the nearest protocol level", "for comparisons. Neither demand", "nor throughput is verified.")],
     "Development cases only. Horizontal offsets separate overlapping observations within each band."),
    ("5n", "Thermal evidence  |  Socket behavior at full proxy load", "sockets", [
        ("Compare paired CPUs", "Many CPU 2 readings plateau", "near 94 °C while power and", "frequency fall together."),
        ("Case 1 versus case 5", "CPU 2 averages 1.77 vs 2.21 GHz", "and 64 vs 95 W. Some sockets", "stay hot even in case 5."),
        ("An unresolved onset", "Five-minute records can miss", "short events. A plateau cannot", "establish a safe temperature.")],
     "Rows identify server and CPU position. The per-socket frequency labels are inferred in the dataset."),
    ("5o", "Screening  |  Which windows support a power model?", "classification", [
        ("Persistent high readings", "Screen each socket for at least", "half its samples at 94 °C or above."),
        ("Stronger evidence", "Also require frequency and power", "at least 10% below the other CPU", "on the same server under load."),
        ("Coverage loss", "Ten windows remain. None covers", "75% or full load. Case 4 stays", "reserved and unscored.")],
     "No apparent means no qualifying evidence under this rule. Dashes indicate missing steady windows."),
    ("5p", "Power prediction  |  Accurate at tested levels, weak between them", "power_split", [
        ("Leave one case out", "Three curves reproduce the same", "three level means. Their pooled", "RMSE is 11.2 W."),
        ("Leave out the middle level", "Interpolating at 25% from idle", "and 50% misses by 174 W RMSE.", "Continuous demand is unverified."),
        ("Keep allocation simple", "CPU 1 averages 51% of power.", "Compare equal sharing against", "modest skew in later studies.")],
     "The curves are development diagnostics. Vertical lines show the spread of CPU 1 shares across servers."),
    ("5q", "Decision  |  Keep external power and control cooling only", "residuals", [
        ("NO-GO for workload input", "Keep P and inlet temperature", "external. The twin controls only", "the simulated fan setpoint S."),
        ("Minimum cooling effort", "Minimize S subject to a thermal", "risk limit. Verify the full risk", "curve before using bisection."),
        ("If no setting is feasible", "Warn the operator. Refer demand", "changes to the external scheduler.", "Never assume full cooling is safe.")],
     "This decision supersedes the earlier power trade-off. Errors use the omitted-case mean at each proxy level."),
]

if __name__ == "__main__":
    build(SLIDES, ROOT / "results/workload", "Cooling control")
