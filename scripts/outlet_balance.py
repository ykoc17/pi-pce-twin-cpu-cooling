"""Rack-scale outlet diagnostic. No calibration or new CFD runs."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/24_outlet_temp_discrepancy"
VALIDATION = ROOT / "results/15_cfd_validation"
CHANNELS = {
    "total_cpu_power_W": "cpu_W", "total_server_power_W": "electrical_W",
    "server_inlet_air_temp_tunnel_C": "inlet_C", "tunnel_airflow_m3_h": "flow_m3_h",
    "onewire_temp_after_servers__mean": "hot_aisle_C",
    "server_outlet_temp_C__mean": "server_C",
    "calc_deltaT_servers_K": "dataset_rise_K",
    "calc_mdot_cp_W_per_K": "dataset_capacity_W_K",
    "calc_air_heat_server_side_W": "dataset_heat_W",
}


def calculate():
    air = json.loads((ROOT / "configs/cfd/M1.json").read_text())["air"]
    run = ROOT / "results/22_experimental_validation/M1-A-cubic-v1/all-cases/runs/ss_0001.json"
    assert air == json.loads(run.read_text())["job"]["configuration"]["air"]
    raw = pd.read_csv(ROOT / "data/raw/ocp_air_cooling_5min.csv", parse_dates=["time_local"])
    schedule = pd.read_csv(ROOT / "data/processed/steady_state.csv")
    rows = []
    for r in schedule.itertuples():
        mask = raw.case_id.eq(r.case_id) & raw.time_local.between(r.start_time, r.end_time)
        x = raw.loc[mask, list(CHANNELS)].rename(columns=CHANNELS)
        expected = pd.date_range(r.start_time, r.end_time, freq="5min")
        assert expected.equals(pd.DatetimeIndex(raw.loc[mask, "time_local"]))
        assert len(x) == r.sample_count and np.isfinite(x).all().all() and (x.flow_m3_h > 0).all()
        capacity = air["rho"] * air["Cp"] * x.flow_m3_h / 3600
        rise = x.hot_aisle_C - x.inlet_C
        np.testing.assert_allclose(rise, x.dataset_rise_K, atol=1e-6)
        np.testing.assert_allclose(x.dataset_rise_K * x.dataset_capacity_W_K,
                                   x.dataset_heat_W, atol=1e-5)
        m = x.mean()
        np.testing.assert_allclose([m.cpu_W, m.inlet_C], [r.total_cpu_power_W, r.server_inlet_air_temp_tunnel_C])
        c = capacity.mean()
        heat = (capacity * rise).mean()
        server_heat = (capacity * (x.server_C - x.inlet_C)).mean()
        rows.append(dict(observation_id=r.observation_id, case_id=r.case_id,
                         start_time=r.start_time, end_time=r.end_time, sample_count=r.sample_count,
                         **m.to_dict(), capacity_W_K=c, air_W=heat,
                         air_minus_cpu_W=heat-m.cpu_W, electrical_minus_air_W=m.electrical_W-heat,
                         non_cpu_W=m.electrical_W-m.cpu_W, server_implied_W=server_heat,
                         server_minus_electrical_W=server_heat-m.electrical_W,
                         cpu_rise_K=m.cpu_W/c, full_electrical_rise_K=m.electrical_W/c,
                         hot_aisle_rise_K=rise.mean(), server_rise_K=m.server_C-m.inlet_C,
                         server_minus_full_K=m.server_C-m.inlet_C-m.electrical_W/c,
                         server_minus_aisle_K=m.server_C-m.hot_aisle_C))
    d = pd.DataFrame(rows).set_index("observation_id")
    assert len(d) == d.index.nunique() == 19
    np.testing.assert_allclose(d.air_minus_cpu_W + d.electrical_minus_air_W, d.non_cpu_W)
    case = d[d.case_id.eq(4)].copy()
    for mode in ["primary", "measured_flow"]:
        cf = pd.read_csv(VALIDATION / (mode+".csv"), index_col="observation_id")
        assert cf.index.equals(case.index)
        np.testing.assert_allclose(cf.server_outlet_C, case.server_C)
        if mode == "measured_flow":
            np.testing.assert_allclose(cf.Q_m3_h, case.flow_m3_h)
        case[mode+"_outlet_C"] = cf.outlet_C
        case[mode+"_server_gap_K"] = case.server_C - cf.outlet_C
        case[mode+"_aisle_gap_K"] = case.hot_aisle_C - cf.outlet_C
        np.testing.assert_allclose(case[mode+"_server_gap_K"], -cf.outlet_error_K, atol=1e-7)
    return d, case, air


def main():
    d, case, air = calculate()
    OUT.mkdir(exist_ok=True)
    d.to_csv(OUT / "all_windows.csv")
    case.to_csv(OUT / "case4.csv")
    (OUT / "inputs.json").write_text(json.dumps(dict(air=air, channels=CHANNELS), indent=2)+"\n")
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for ax, columns, label in zip(axes, [
        ["cpu_W", "electrical_W", "air_W", "server_implied_W"],
        ["cpu_rise_K", "full_electrical_rise_K", "hot_aisle_rise_K", "server_rise_K"]],
        ["Power (W)", "Temperature rise (K)"]):
        ax.axvspan(13.5, 17.5, color="#e5edf8")
        for j, (col, color, marker, name) in enumerate(zip(columns,
                ["#38547b", "#181818", "#008578", "#b54323"], ["s", "_", "o", "^"],
                ["CPU only", "All server electricity", "Hot-aisle probes", "Server sensors"])):
            ax.scatter(np.arange(1, 20)+(j-1.5)*.16, d[col], c=color, marker=marker,
                       s=100 if j == 1 else 32, label=name)
        ax.set(ylabel=label, ylim=(0, None), xlim=(.5, 19.5))
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=.2)
    axes[1].set_xticks(range(1, 20))
    axes[1].set_xlabel("Steady window ID    ·    Case 4 shaded")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncols=4, frameon=False)
    fig.subplots_adjust(top=.91, hspace=.1)
    for ext in ["pdf", "png"]:
        fig.savefig(OUT / ("balance."+ext), dpi=300)


if __name__ == "__main__":
    main()
