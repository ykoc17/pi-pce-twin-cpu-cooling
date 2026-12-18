"""Append the frozen end-to-end comparison to the cumulative deck."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11bb","Experimental validation  |  One held-out case", "parity",[
        ("Case 4 revisited", "Four windows near 45 °C inlet.", "All inside the surrogate box.", "Two outside the data hull."),
        ("No apparent throttling", "Three windows give 1.18 K", "RMSE for both cubics versus", "1.20 K for the CFD model."),
        ("Suspected throttling", "At a measured 94.0 °C, both", "cubics predict 104.69 °C.", "M1 predicts 104.81 °C.")],
     "The same four windows were used in the M1 assessment. They belong to a single experiment."),
    ("11bc","Error sources  |  The CFD discrepancy dominates", "decomposition",[
        ("All four windows", "CFD versus sensors 5.50 K RMSE.", "Cubics versus CFD 0.062 K.", "Total RMSE 5.44 K."),
        ("Signed errors add", "For window 14 the cubic shifts", "the M1 error by −0.116 K.", "This partly cancels the miss."),
        ("50 training simulations", "Both cubics reproduce M1 well.", "PI-PCE remains primary.", "No constraint benefit observed.")],
     "RMSE and MAE generally do not add. The M1 discrepancy includes airflow mapping and sensor representation."),
    ("11bd","Cooling demonstrations  |  Limits of the evidence", "underprediction",[
        ("Observed shortfall", "Both cubics underpredict by", "0.006 K at window 16 and", "overpredict the hotter windows."),
        ("Limited coverage", "One case cannot establish a", "safe margin. The 94 °C screen", "is no hardware limit."),
        ("Educational use only", "Supply power and inlet externally.", "Control S with a thermal margin.", "Throttling feedback is absent.")],
     "Keep the temperature limit and margin explicit. Engineering evidence is needed before operational use."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/experimental_surrogates/M1-A-cubic-v1","Experimental validation",before="Thanks for listening!")
