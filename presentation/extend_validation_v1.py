"""Append the independent experimental gate to the cumulative deck."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11aa", "Frozen M1  |  Case 4 experimental validation", "parity", [
        ("One independent case", "Four steady windows near 45 °C.", "P, inlet and S drive M1. The fin", "coefficient stays at 6.28 kW/(m³ K)."),
        ("Three normal windows", "Peak RMSE is 1.20 K. Largest", "absolute error is 2.01 K. No", "apparent throttling was detected."),
        ("All prescribed powers", "RMSE rises to 5.50 K. Window 14", "is 10.81 K high at the largest load", "with suspected throttling.")],
     "Compare the hotter solid peak with the maximum of 18 sensor means. Window 14 is also outside the joint input hull."),
    ("11ab", "Case 4  |  What the peak error can hide", "distribution", [
        ("CPU positions", "Both solid peaks exceed their", "position means in every window.", "CPU2 is consistently hotter."),
        ("Partial cancellation", "Normal CPU2 RMSE is 3.24 K.", "The observed rack peak exceeds", "the CPU2 mean by over 2 K."),
        ("Limited coverage", "Four windows share one case.", "The smallest signed peak error", "is about -0.01 K.")],
     "The CPU position reference averages nine sensors. The observed underprediction cannot define a safety margin."),
    ("11ac", "Case 4  |  Isolating the airflow mapping", "flow", [
        ("Frozen fan law", "Map measured S to tunnel flow.", "Divide by nine for one passage.", "Keep all thermal inputs fixed."),
        ("Diagnostic substitution", "Repeat the four solves with", "measured tunnel airflow. Only", "the imposed flow changes."),
        ("Remaining discrepancy", "At the highest load the peak", "changes by just 0.085 K. The", "remaining error is +10.89 K.")],
     "The two signed contributions sum to the primary error. Tunnel airflow cannot resolve server-to-server variation."),
    ("11ad", "Physical validation gate  |  Conditional GO", "case4", [
        ("Research use", "Generate frozen M1 labels for", "surrogate studies, educational", "UQ and control demonstrations."),
        ("Limits", "Outlet RMSE is 13.68 K. Check", "sensor placement and heat paths.", "No safety or throttling claims."),
        ("Surrogate review", "Review 1 K RMSE on synthetic", "tests and check constraint errors.", "Keep Case 4 out of PCE tuning.")],
     "Coarse to medium shifted the peak by up to 0.20 K at two development points. No global numerical bound follows."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/validation_v1","Stage II validation",before="Thanks for listening!")
