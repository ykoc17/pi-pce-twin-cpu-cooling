"""Append M1 calibration evidence to the cumulative project deck."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11x", "M1 calibration  |  One effective fin coefficient", "objective", [
        ("Development only", "10 windows in four cases pass", "the throttling screen. Give each", "case and CPU position equal say."),
        ("Fin heat exchange", "Fit H between 5 and 15 kW/(m³ K).", "The minimum lies inside this", "range at about 6.28 kW/(m³ K)."),
        ("Why one parameter?", "Contact resistance can offset", "a change in H. Keep ideal contact", "and the original flow and split.")],
     "Left panel shows finite perturbations of different sizes. Right panel uses bounded interpolation in 1/H."),
    ("11y", "M1 calibration  |  Direct CFD checks", "residuals", [
        ("Observation model", "Compare each solid peak with", "the mean of nine sensors at the", "corresponding CPU position."),
        ("Case-balanced error", "Position RMSE falls from 12.76", "to 2.78 K. These ten windows", "also determined the fitted H."),
        ("Remaining discrepancy", "CPU1 tends to run too cool.", "The predicted CPU2 minus CPU1", "gap grows too large.")],
     "Each point represents one original steady window. Positive residuals indicate overprediction."),
    ("11z", "M1 calibration  |  Leaving out whole cases", "grouped", [
        ("Four development folds", "Refit Q(S) and H each time.", "H spans 6.04 to 6.65 kW/(m³ K).", "Case 4 remains reserved."),
        ("Position RMSE", "Case-balanced error falls from", "12.69 to 3.33 K. Two folds test", "setpoints beyond training."),
        ("Rack maximum", "The largest missed peak is", "8.61 K low. Two modeled CPUs", "cannot resolve all 18 sensors.")],
     "Approximate fold predictions use interpolated CFD responses. The rack maximum has no weight in the fit."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/calibration","Stage II calibration",before="Thanks for listening!")
