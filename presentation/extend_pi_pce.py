"""Append the constrained Stage A comparison to the cumulative review deck."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11ap", "PI-PCE  |  Constraining the physical derivatives", "sign", [
        ("Prescribed power", "Temperature should rise with P", "and inlet temperature and fall", "as the fan setpoint increases."),
        ("Quadratic guarantee", "Affine slopes attain their extrema", "at vertices. Check three signs", "at all eight box corners."),
        ("Higher degrees", "Start with 125 points. Check a", "31 × 31 × 31 grid and add any", "worst violations. Sampled only.")],
     "At 35 °C inlet the standard quadratic predicts warming in red. The constrained fit removes the reversal."),
    ("11aq", "PI-PCE  |  What changes in the quadratic fit?", "change", [
        ("Constrained least squares", "Keep feasible ordinary fits.", "Otherwise solve a convex problem", "with linear derivative bounds."),
        ("Fan curvature", "The largest coefficient change", "is the pure second-order fan", "term, from 0.719 to 0.429 K."),
        ("Effect on fit", "Full-data quadratic RMSE rises", "from 0.315 to 0.455 K. The sign", "requirement has a cost.")],
     "The change in peak temperature is the constrained prediction minus the ordinary prediction. No new CFD labels."),
    ("11ar", "Stage A  |  Accuracy versus monotonicity", "accuracy", [
        ("Matched comparison", "Same 20 repeats of five folds.", "Fit 40 rows and score ten. Use", "the same ratio and rank checks."),
        ("Quadratic trade-off", "All 100 fits required correction.", "RMSE rose from 0.501 to 0.618 K", "and underprediction increased."),
        ("Cubic agreement", "No sampled constraint was active", "in the cubic fits. Both score", "0.160 K RMSE.")],
     "Errors measure agreement with the frozen M1 simulator. They provide no independent hardware safety margin."),
    ("11as", "PI-PCE  |  Does the constraint save training samples?", "learning", [
        ("Nested training pools", "20 and 30 rows support up to", "degree two. Cubics first qualify", "with 40 fitting rows."),
        ("No observed saving", "Both cubics reach 0.147 K RMSE", "at 45 rows. Neither improves", "on the other at matched sizes."),
        ("Provisional selection", "Keep the cubic for comparison.", "Leave training size and both", "final models open for review.")],
     "Training-only curves. No additional CFD runs or independent test scores entered this decision."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/pi_pce/A","Physics-informed PCE",before="Thanks for listening!")
