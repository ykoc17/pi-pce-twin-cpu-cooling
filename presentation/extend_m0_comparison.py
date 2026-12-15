"""Descriptive comparison of the existing baseline and its development window."""
import json
import matplotlib.pyplot as plt
from extend_relationships import ROOT, build
from thermal_twin.setpoint import load_development, TARGET_COLUMN

if __name__ == "__main__":
    path = ROOT/"results/M0"
    run = json.loads((path/"summary.json").read_text())
    row = load_development().set_index("observation_id").loc[run["config"]["observation_id"]]
    measured = row.filter(regex=r"^cpu_temp_C__srv\d+_cpu[12]$")
    assert len(measured)==18 and max(measured)==row[TARGET_COLUMN]
    peak = run["temperatures"]["T_max_C"]
    inlet = run["inputs"]["T_inlet_C"]
    fig,ax = plt.subplots(figsize=(8,4.4),layout="constrained")
    values = [max(measured)-inlet,peak-inlet]
    bars = ax.barh(["Experiment","M0"],values,color=["#057c82","#c54f22"],height=.48)
    ax.bar_label(bars,fmt="%.2f K",padding=5,fontsize=13)
    ax.set(xlim=(0,130),xlabel="Maximum temperature rise above inlet (K)")
    ax.set_title("Case 2   •   Window ss_0008",loc="left",weight="bold")
    ax.invert_yaxis()
    ax.spines[["right","top"]].set_visible(False)
    fig.savefig(path/"comparison.pdf")
    plt.close(fig)
    build([("11f","M0  |  How hot was the measured server?", "comparison", [
        ("Same operating point",f"The hottest of 18 CPU means",f"was {max(measured):.2f} °C. M0 predicts",f"{peak:.2f} °C across two solids."),
        ("Tunnel airflow",f"Measured flow was {row.tunnel_airflow_m3_h:.1f} m³/h.",f"The mapping gave {run['inputs']['Q_m3_h']:.1f} m³/h.","Local flow remains uncertain."),
        ("Missing cooling", "Inactive fins omit heat transfer", "area. This is a likely contributor", "to the large temperature gap.")],
        f"M0 exceeds the experimental maximum by {peak-max(measured):.2f} K. This development comparison involves no calibration.")],
        path,"Stage II model M0",before="Thanks for listening!")
