"""Append the manual training-size decision checkpoint to the current deck."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11at","Stage A review  |  What does more data buy?", "learning",[
        ("Same 50 CFD rows", "Vary the number of fitting rows", "within paired validation splits.", "Both methods use the same IDs."),
        ("Largest improvement", "At 40 fitting rows the cubic", "becomes eligible. The gain also", "reflects the higher degree."),
        ("40 to 45 rows", "Mean cubic gain 0.012 K, paired", "SD 0.012 K. Below the approved", "0.10 K improvement threshold.")],
     "The left panel selects by CV error among eligible degrees. No independent synthetic test data enter these curves."),
    ("11au","Approved criteria  |  Both cubic models pass", "checks",[
        ("Accuracy", "RMSE 0.160 K and MAE 0.112 K.", "Worst underprediction 0.652 K.", "Repeat RMSE SD 0.015 K."),
        ("Regression checks", "Full rank in all main folds.", "Two fitting rows per coefficient.", "Worst condition number 6.61."),
        ("Physical checks", "Only the ordinary quadratic has", "fan reversals. Neither cubic has", "a violation on the sampled grid.")],
     "The full refit and all 100 main folds were checked. No operating threshold was assigned or assessed."),
    ("11av","Recommendation  |  Stop training at 50 CFD points", "cost",[
        ("First eligible stage", "Both cubic fits agree. Favor the", "standard cubic for simplicity.", "No sample saving from PI-PCE."),
        ("Conditional saving", "Stopping here would avoid 100", "of 150 planned training solves.", "One CFD stage has been run."),
        ("Manual review", "No extension or model freeze.", "Keep the separate 50 test points", "untouched until approval.")],
     "Training-only decision. The independent physical accuracy and thermal safety of the surrogate are not established."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/sequential_review/A","Training size review",before="Thanks for listening!")
