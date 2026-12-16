"""Insert verified Stage A results before the closing slide."""
import json
import pandas as pd
from extend_relationships import ROOT, build

OUT = ROOT/"results/production_v1/A"


def slides():
    stats = json.loads((OUT/"summary.json").read_text())
    ranges = pd.read_csv(OUT/"ranges.csv",index_col=0)
    if stats["valid"]!=50 or stats["invalid"]!=0:
        raise ValueError("Check published evidence")
    def span(field):
        x = ranges.loc[field]
        return f"{x['min']:.1f} to {x['max']:.1f}"
    return [
        ("11ai", "Stage A  |  Fifty prescribed-power simulations", "response", [
            ("Training release", "Reuse 10 pilot runs and add", "40 new points. Every point uses", "the frozen calibrated M1 model."),
            ("Temperature range", f"Peaks span {span('T_max_C')} °C.", "Keep hot responses. No external", "temperature limit has been set."),
            ("Interpretation", "Only five rows lie inside the", "development hull. These are", "hypothetical thermal states.")],
         "Inlet temperature and fan setting vary with power across the design. These points are direct CFD outputs."),
        ("11aj", "Stage A  |  Cooling response across the design", "cooling", [
            ("CPU positions", f"CPU2 runs hotter in {stats['cpu2_hotter']} of 50", "simulations. Divide each rise", "by the prescribed socket watts."),
            ("Airflow", f"Q spans {span('Q_predicted_m3_h')} m³/h.", "Each passage receives one ninth", "of the mapped tunnel flow."),
            ("Pressure", f"Drop spans {span('delta_p_CFD_Pa')} Pa.", "The modeled passage excludes", "the rest of the rack.")],
         "The left panel uses the inlet as temperature reference. Each modeled CPU receives one eighteenth of total CPU power."),
        ("11ak", "Stage A  |  Quality and release status", "quality", [
            ("All 50 passed", "Recheck the source integrals,", "field outputs, residuals, interface", "fluxes and conservation."),
            ("Two workers", f"New batch took {stats['production_s']/60:.1f} minutes.", f"Including the pilot, {stats['total_wall_s']/60:.1f} minutes", "of elapsed batch time."),
            ("Review checkpoint", "No surrogate fit or extension.", "All 50 independent synthetic test", "inputs remain unexecuted.")],
         "Individual job runtimes overlap. Small conservation errors do not establish physical accuracy or safe operation."),
    ]


if __name__=="__main__":
    build(slides(),OUT,"Synthetic database",before="Thanks for listening!")
