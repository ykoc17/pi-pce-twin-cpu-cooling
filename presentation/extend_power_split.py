"""Insert the CPU allocation review after the cumulative M1 section."""
from extend_relationships import ROOT, build

OUT = ROOT/"results/power_split"
SLIDES = [
    ("11o","CPU power sharing  |  The throttling screen changes the estimate","shares",[
        ("Development evidence","15 windows in four cases.","CPU1 share uses summed socket","watts across nine servers."),
        ("Ten screen-negative windows","CPU1 averages 50.96% of P.","Individual server shares range","from 45.0% to 57.1%."),
        ("Three strong windows","CPU1 averages 60.87% as CPU2","runs near 94 °C at a lower clock.","The mechanism is unconfirmed.")],
     "The line uses screened windows only. A negative screen gives no guarantee of safe operation."),
    ("11p","CPU power sharing  |  A linear split predicts socket watts better","folds",[
        ("Three candidates","M1 splits power equally. M2 uses","50.96% for CPU1. M3 decreases","that share as total P increases."),
        ("Leave one case out","Refit the sharing rule each time.","M3 beats M1 in all four folds.","Case 5 has one retained window."),
        ("Limited support","Three power bands span about","385 to 1,327 W. No extrapolation","in the simulation interface.")],
     "M3 uses total CPU power alone. Inlet temperature and power remain disturbances. Only the fan setpoint is a control."),
    ("11q","CPU power sharing  |  Small changes in peak temperature","shifts",[
        ("Matched CFD runs","Hold P, inlet and S fixed. Only","the allocation of P/9 changes.","CPU2 stays hotter throughout."),
        ("Measured shares","The peak moves by at most","0.18 K on the coarse grid.","Socket readings stay diagnostic."),
        ("Medium mesh check","At 1,045 W the M3 peak shift is","-0.102 K on medium and","-0.101 K on coarse.")],
     "Gap equals CPU2 minus CPU1. The measured allocation uses information unavailable to the three-input twin."),
    ("11r","CPU power sharing  |  Retain equal sharing for development","errors",[
        ("Temperature discrepancy","M1 falls 5.3 to 21.4 K below","the rack maximum. Changing","the split leaves most of this gap."),
        ("Different observations","Compare each solid peak with","nine position readings averaged.","The rack peak covers 18 sensors."),
        ("Decision for review","Retain M1. Keep M3 for power","sensitivity. M2 narrows the gap","but worsens socket watt error.")],
     "Three development windows on the coarse grid. No thermal calibration or final validation was performed."),
]

if __name__=="__main__":
    build(SLIDES,OUT,"Stage II CPU power sharing",before="Thanks for listening!")
