"""Append M1 to the cumulative Stage II deck, preserving the existing pages."""
import csv

from extend_relationships import ROOT, build

OUT = ROOT/"results/M1"


def rows(stem):
    with (OUT/(stem+".csv")).open() as stream:
        return list(csv.DictReader(stream))


def slides():
    medium = sorted([r for r in rows("comparison") if r["mesh"]=="medium" and r["variant"]=="M1"],
                    key=lambda r:r["window"])
    low,high = [float(r["T_max_C"]) for r in medium]
    share = float(medium[1]["fin_share_pct"])
    grid = rows("refinement")
    t = [float(r["peak_change_K"]) for r in grid]
    p = max(float(r["dp_change_pct"]) for r in grid)
    return [
        ("11k","M1  |  Effective fins slow the air and transfer heat","fields_ss_0012",[
            ("Two open fin envelopes","Air flows through the dashed","regions and above them. Drag","redistributes the fixed flow."),
            ("One transfer per sink","The base loses the heat gained","by the air. The resolved wall","still conducts heat directly."),
            ("Higher load, medium grid",f"Fins carry {share:.1f}% of the heat.","The remaining heat enters","through exposed walls.")],
         "Total CPU power 1,045 W. Colour scales differ by panel. Fin geometry and effective conductance remain uncertain."),
        ("11l","M1  |  Lower CPU peaks come with higher pressure losses","comparison",[
            ("Two development windows",f"M1 peaks at {low:.1f} and {high:.1f} °C.","The downstream CPU runs","hotter in both cases."),
            ("Different observations","CFD represents two CPU solids.","The measured maximum covers","18 on-die sensor averages."),
            ("For diagnostic use only","M1 underpredicts both readings.","Neither window was used to","fit the fin coefficients.")],
         "Each M0 and M1 pair shares its medium grid, prescribed power, inlet temperature and measured-setpoint airflow."),
        ("11m","M1  |  Which assumptions drive the predictions?","sensitivity",[
            ("Extra thermal conductance","Halving H raises the peak by","9.80 K. Increasing it by 50%","lowers the peak by 3.33 K."),
            ("Viscous and inertial drag","At fixed flow, each drag change","affects pressure more clearly","than CPU temperature."),
            ("Evidence still needed","Independent pressure and flow","measurements could constrain","drag before a thermal fit.")],
         "One parameter changes at a time around the 1,045 W coarse case. The inertial coefficient is unrelated to the legacy fan signal."),
        ("11n","M1  |  Numerical checks after adding fins","refinement",[
            ("Coarse to medium",f"Peak changes are {t[0]:.3f} K",f"and {t[1]:.3f} K. We scale each","by its medium temperature rise."),
            ("Pressure and conservation",f"Pressure changes by up to {p:.2f}%.","Both meshes pass mass and","energy balance checks."),
            ("Manual review","Two levels cannot establish","a convergence order. Keep","production on hold.")],
         "Dashed lines mark 1%. Both nominal points also passed the previous-flow thermal restart check. No fine M1 grid was tested."),
    ]


if __name__=="__main__":
    build(slides(),OUT,"Stage II effective fins",before="Thanks for listening!")
