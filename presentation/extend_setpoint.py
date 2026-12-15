"""One-time insert after the historical relationship study."""
from extend_relationships import ROOT, build

SLIDES = [
    ("5h", "Revised twin  |  The measured setpoint replaces raw fan signal F", "inputs", [
        ("Three inputs", "Use total CPU power P, inlet air", "temperature and measured fan", "setpoint S to predict peak CPU", "temperature at steady conditions."),
        ("19 unchanged windows", "All 421 samples contain S.", "Case 4 stays reserved. Two of its", "four windows lie inside the joint", "development hull."),
        ("How to read this deck", "F-based slides document the", "earlier formulation. Use S for", "future CFD and surrogate studies.")],
     "Crosses mark case 4. Setpoint and inlet temperature are correlated in the development design (r = 0.886)."),
    ("5i", "Airflow  |  Compare both inputs on the same measurements", "airflow", [
        ("999 development samples", "Cases 1, 2, 3 and 5 provide the", "same time records for both fits.", "Diamonds mark case means."),
        ("Selected power law", "Q = 412.623 times S raised to", "1.06332, in m³/h. The curve rises", "over S = 0.434 to 0.916."),
        ("A direct measurement", "Use S as a fraction. The model", "requires no estimate of F and", "no conversion from F to S.")],
     "The four measured bands leave gaps. The fitted curve does not establish a command-response law."),
    ("5j", "Airflow  |  Predicting each omitted development case", "validation", [
        ("Pooled RMSE in m³/h", "2.80   Power law in S", "3.35   Linear model in S", "3.69   Cube root with offset in F"),
        ("Three cases improve", "Case 5 slightly favors F. Only", "four groups are available and", "case 4 remains unscored."),
        ("Residual pattern", "Power dependence varies by", "case. Retain the single-input", "flow map pending new data.")],
     "The bars show RMSE for whole omitted cases. Both selected curves have two fitted parameters."),
    ("5k", "Pressure  |  Separate the sensor reading from the control setting", "pressure", [
        ("Measured differential", "SA3 averages near 2, 4, 6 and", "10 Pa across development cases.", "The tunnel controlled pressure."),
        ("Unit conflict", "Table 2 reports kPa. Table 1 lists", "a 0 to 100 Pa control range.", "Confirm units with the authors."),
        ("Secondary CFD output", "Check tap locations and bypass", "before comparing rack pressure", "with one server. Keep three inputs.")],
     "The fitted resistance has a negative linear term. Treat the curve as descriptive over these observations only."),
    ("5l", "Next stage  |  Separate control choices from inlet uncertainty", "residuals", [
        ("Proposed simulation", "Assume direct control of S.", "Split Q(S) equally across nine", "servers only as a first scenario."),
        ("Uncertainty", "Study three global sensitivities.", "For fixed P and S propagate only", "inlet temperature uncertainty."),
        ("Decision objective", "Maximize P minus lambda times S.", "Lambda is in watts and prices", "actuator effort, not energy use.")],
     "Airflow errors are omitted-case predictions minus measurements. Upper row uses S and lower row uses F."),
]

if __name__ == "__main__":
    build(SLIDES, ROOT / "results/setpoint", "Setpoint migration")
