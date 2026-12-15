"""Insert verified M0 results after the mesh section."""
import json
from extend_relationships import ROOT, build


def slides(summary):
    temp = summary["temperatures"]
    result = summary["results"]
    power = summary["inputs"]["P_server_W"]
    return [
        ("11c", "M0  |  Steady heat transfer with inactive fins", "fields", [
            ("Development case 2", "Window ss_0008 supplies 384.7 W", "across 18 CPUs, inlet 35.01 °C", "and fan fraction 0.6074."),
            ("One server", "Equal shares give 21.37 W per", "CPU and inlet speed 1.135 m/s.", "SST models the air at Re 4,428."),
            ("Coarse grid", f"Outlet air reaches {result['outlet_C']:.2f} °C.", f"Pressure drops {result['dp_Pa']:.3f} Pa.", "Both are simulation outputs.")],
         "Air flows left to right. Grey marks solids in the flow plots. The vertical scale is enlarged."),
        ("11d", "M0  |  Energy balance and temperature convergence", "convergence", [
            ("Heat balance", f"The CPUs supply {power:.3f} W.", f"Net energy out is {result['net_out_W']:.3f} W.", "All six contacts pass checks."),
            ("Solid peaks", f"CPU 1 reaches {temp['CPU1_max_C']:.1f} °C.", f"CPU 2 reaches {temp['CPU2_max_C']:.1f} °C.", "Power stays fixed throughout."),
            ("Limits of the proxy", "Two modeled peaks cannot", "establish the hottest of 18", "measured on-die readings.")],
         "Numerical baseline only. Fin heat transfer, throttling and server variability are absent. Grid convergence is pending."),
    ]


if __name__ == "__main__":
    path = ROOT / "results/M0"
    build(slides(json.loads((path/"summary.json").read_text())),path,
          "Stage II model M0",before="Thanks for listening!")
