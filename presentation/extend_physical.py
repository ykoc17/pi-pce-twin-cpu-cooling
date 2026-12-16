"""Insert the physical assumptions study in the cumulative Stage II deck."""
from extend_relationships import ROOT, build

OUT = ROOT/"results/physical"
SLIDES = [
    ("11s","Auxiliary heat  |  How much electrical demand reaches the air?","electrical",[
        ("Meter minus CPU power","Ten screen-negative windows.","A quadratic gives 23 W mean","case RMSE for nine servers."),
        ("Different energy boundaries","Extra air-side heat ranges from","3% to 69% of the residual.","The heat fraction is unknown."),
        ("Sensitivity assumption","Release half the estimated","residual in the air. Divide by","nine for one modeled server.")],
     "Component powers are unknown. The electrical fit covers three power bands from about 385 to 1,327 W."),
    ("11t","Heat placement  |  Equal watts produce different hot spots","placement",[
        ("M4 uniform heating","A slow wake behind the second","sink reaches 81.9 °C. Local air","exceeds the modeled CPU peak."),
        ("M4b distributed heating","Weight heat by forward speed.","Maximum air temperature falls","to 73.5 °C at equal added heat."),
        ("What this tests","Both add 50.36 W per server.","The peak CPU temperatures","differ by less than 0.5 K.")],
     "1,045 W operating point. The heat distribution represents unresolved air heating. No component positions were inferred."),
    ("11u","Physical assumptions  |  Which changes affect temperatures?","effects",[
        ("M5 effective flow","Reducing passage flow by 15%","raises both peaks and outlet","temperatures. Bypass is unknown."),
        ("M6 contact resistance","A finite temperature jump adds","under 0.5 K to the peak. The","air still receives the same watts."),
        ("M7 combined scenario","Add contact resistance to M4b.","Keep the nominal air allocation","and the original fin coefficients.")],
     "Changes from M1 across three matched development windows. The chosen values are sensitivity assumptions."),
    ("11v","Model review  |  Pressure and thermal evidence have limits","flow",[
        ("Pressure scope","The paper and data disagree","on pressure units. Rack and","passage pressure taps differ."),
        ("Parameter uncertainty","Two socket temperatures cannot","separate flow, both drag terms","and fin conductance at one point."),
        ("Recommendation","Keep M1 as the reference. Test","M4b further. Measure heat and","flow before adding fit parameters.")],
     "CPU gap compares two solid peaks with the difference of position means. No pressure calibration or held-out scoring."),
]

if __name__=="__main__":
    build(SLIDES,OUT,"Stage II physical assumptions",before="Thanks for listening!")
