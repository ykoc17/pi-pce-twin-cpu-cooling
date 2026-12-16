"""Matched physical effects. Experimental pressure is deliberately excluded from scores."""
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from thermal_twin import cfd, m0_report, m1, power_split as ps, verification as v
from thermal_twin.auxiliary import A, FIT, OUT
from thermal_twin.m0_plots import save
from thermal_twin.split_study import WINDOWS

NAMES = ("M1","M4","M4b","M5","M6","M7")
LABELS = ["M1 equal","M4 uniform","M4b flow-weighted","M5 flow","M6 contact","M7 heat + contact"]
COLORS = ["#47627c","#00837c","#417dc3","#b95029","#8962a2","#ae791a"]


def record(sid,name):
    if name=="M1":
        return v.load(Path("results/power_split/runs")/f"{sid}_coarse_M1.json")
    return v.load(OUT/f"{sid}_{name}.json")


def compare(names=NAMES):
    windows,_ = ps.observations()
    elec = pd.read_csv(OUT/"electrical.csv").set_index(ps.KEY)
    rows = []
    for sid in WINDOWS:
        obs = windows.loc[sid]
        if obs.classification!="no apparent":
            raise ValueError("Outside comparison screen")
        for name in names:
            bundle = record(sid,name)
            r,m = bundle["run"],bundle["summary"]
            job = r["job"]
            cfg = job["configuration"].copy()
            effects = cfg.pop("effects",{})
            cfg.pop("auxiliary",None)
            cfg.pop("aux_distribution",None)
            if (r["status"]!="success" or job["inputs"]!=v.operating(sid) or
                job["variant"]!=name or r["partition"]!="development" or
                cfg!=cfd.configuration("M1") or job["configuration"]!=cfd.configuration(name)):
                raise ValueError("Unmatched CFD settings")
            m0_report.check_balance(m)
            d,res,t = m["inputs"],m["results"],m["temperatures"]
            eta = effects.get("eta_Q",1.)
            np.testing.assert_allclose(d["Q_server_m3_h"],eta*job["inputs"]["Q_m3_h"]/9)
            np.testing.assert_allclose(d["Q_m3_h"],job["inputs"]["Q_m3_h"])
            np.testing.assert_allclose(res["inlet_kg_s"],cfg["air"]["rho"]*d["Q_server_m3_h"]/3600)
            t1,t2 = t["CPU1_max_C"],t["CPU2_max_C"]
            controls = m.get("contact_checks",{}).values()
            case = cfd.ROOT/"development"/r["config_hash"]/r["run_id"]/"case"
            last = case/str(m["config"]["iterations"])/"Air"
            air = m0_report.read_value(last/"T")-273.15
            xy = m0_report.geometry(case,"Air")[0]
            hottest = int(air.argmax())
            location = 1000*xy[hottest].mean(axis=0)
            speed = np.linalg.norm(m0_report.read_value(last/"U",vector=True)[hottest])
            added = res.get("aux_air_W",0.)
            power = sum(m["integrated_sources_W"].values())
            row = dict(window=sid,case=obs.case_id,model=name,run_id=r["run_id"],P_W=obs[ps.P],
                T_inlet_C=obs[ps.T],S_fraction=obs[ps.S],Q_m3_h=d["Q_m3_h"],eta_Q=eta,
                Q_server_m3_h=d["Q_server_m3_h"],u_m_s=d["velocity_m_s"],Re=d["Re"],
                aux_fraction=effects.get("air_heat_fraction",0),R_m2K_W=effects.get("contact_m2K_W",0),
                aux_electrical_W=d.get("aux_electrical_W",np.nan),added_W=added,CPU_W=power,
                net_out_W=res["net_out_W"],outlet_C=res["outlet_C"],dp_Pa=res["dp_Pa"],
                mean_contact_jump_K=np.mean([c["mean_jump_K"] for c in controls]) if controls else 0.,
                law_error_K=max((c["law_error_K"] for c in controls),default=0.),
                flux_mismatch_W_m2=max((c["flux_error_W_m2"] for c in controls),default=0.),
                hotspot_x_mm=location[0],hotspot_y_mm=location[1],hotspot_m_s=speed,
                air_above_peak_pct=100*np.average(air>t["T_max_C"],weights=np.ptp(xy,axis=1).prod(axis=1)),
                max_air_C=air.max(),min_air_C=air.min(),**t,gap_K=t2-t1,
                measured_cpu1_C=obs.cpu1_temp_C,measured_cpu2_C=obs.cpu2_temp_C,
                measured_rack_C=obs[ps.setpoint.TARGET_COLUMN],
                measured_extra_air_W=elec.loc[sid,"extra_air_W"],
                cpu1_error_K=t1-obs.cpu1_temp_C,cpu2_error_K=t2-obs.cpu2_temp_C,
                gap_error_K=t2-t1-obs.gap_C,rack_error_K=max(t1,t2)-obs[ps.setpoint.TARGET_COLUMN],
                residual=m["last100_residual"],span_K=max(m["last_100_span_K"].values()),
                mass_error=res["mass_error_fraction"],energy_error=res["energy_error_fraction"],
                region_error_W=max(map(abs,m["regional_imbalance_W"].values())),
                flow_s=m["flow_s"],energy_s=m["energy_s"],equivalent_solver_s=m["solver_wall_s"],
                attempt_s=r["runtime_s"])
            if name=="M1":
                base = row.copy()
            for k in ("CPU1_max_C","CPU2_max_C","T_max_C","dp_Pa","gap_K","outlet_C"):
                row["delta_"+k] = row[k]-base[k]
            rows.append(row)
    data = pd.DataFrame(rows)
    data.to_csv(OUT/"comparison.csv",index=False,float_format="%.11g")
    stats = []
    for name,g in data.groupby("model"):
        row = dict(model=name)
        for col in ("cpu1","cpu2","rack","gap"):
            err = g[col+"_error_K"]
            row.update({col+"_MAE_K":err.abs().mean(),col+"_bias_K":err.mean(),
                        col+"_mean_case_RMSE_K":np.sqrt((err**2).groupby(g.case).mean()).mean()})
        stats.append(row)
    pd.DataFrame(stats).to_csv(OUT/"errors.csv",index=False)
    return data


def identifiability(data):
    # Finite changes about the same M1 state. Values are secants, not global derivatives.
    ref = pd.read_csv("results/M1/sensitivity.csv").set_index("run")
    cols = ["CPU1_max_C","CPU2_max_C","outlet_C","dp_Pa"]
    base = ref.loc["ss_0012_coarse",cols].astype(float)
    focus = data[data.window=="ss_0012"].set_index("model")
    np.testing.assert_allclose(base,focus.loc["M1",cols].astype(float),rtol=1e-8)
    effects = {"eta_Q":(focus.loc["M5",cols].astype(float)-base)/(-.15)}
    for run,param,step in (("higher_D","D",.5),("higher_F","F_d",1),("low_H","H",-.5)):
        effects[param]=(ref.loc[run,cols].astype(float)-base)/step
    df = pd.DataFrame(effects)
    df.to_csv(OUT/"secants.csv")
    cfd.save(OUT/"identifiability.json",dict(window="ss_0012",parameters=list(df.columns),
        thermal_rank=int(np.linalg.matrix_rank(df.iloc[:2])),
        hypothetical_with_pressure_rank=int(np.linalg.matrix_rank(df.loc[cols[:2]+["dp_Pa"]])),
        interpretation="Observed CPU temperatures alone cannot separate four local responses. Pressure scope unverified."))


def panels():
    fig,axes = plt.subplots(1,2,figsize=(10.5,5.25),layout="constrained")
    for ax in axes:
        ax.spines[["top","right"]].set_visible(False)
        ax.tick_params(length=3,labelsize=11)
        ax.set_axisbelow(True)
        ax.grid(axis="y",color="#dce4ea",lw=.8)
    return fig,axes


def electrical():
    g = pd.read_csv(OUT/"electrical.csv")
    clean = g[g.screen=="no apparent"]
    fit = v.load(FIT)
    p = np.linspace(*fit["range_W"],201)
    fig,(ax,bx) = panels()
    ax.plot(p,np.polynomial.polynomial.polyval(p,fit["coefficients"]),color=COLORS[1],label="Screened fit")
    ax.scatter(clean[ps.P],clean[A],color=COLORS[1],label="Screen negative",s=45)
    flagged = g[g.screen!="no apparent"]
    ax.scatter(flagged[ps.P],flagged[A],marker="x",s=55,color=COLORS[3],label="Flagged")
    ax.set(title="Meter minus CPU power",xlabel="Total CPU power (W)",ylabel="Electrical residual (W)")
    ax.legend(frameon=False,loc="lower right")
    bx.scatter(clean[A],clean.extra_air_W,color=COLORS[0],s=46)
    for k,color in ((1,COLORS[3]),(.5,COLORS[1])):
        bx.plot([0,1200],[0,k*1200],ls="--",color=color,label=f"{k:.0%} release")
    bx.set(title="Screen-negative windows",xlabel="Electrical residual (W)",ylabel="Air-side heat minus CPU power (W)")
    bx.legend(frameon=False)
    save(fig,OUT,"electrical")


def plots(d):
    x = np.arange(len(WINDOWS))
    for stem,items in (
        ("effects",(("delta_T_max_C","Peak change from M1 (K)"),("delta_outlet_C","Outlet change from M1 (K)"))),
        ("sockets",(("cpu1_error_K","CPU1 error (K)"),("cpu2_error_K","CPU2 error (K)"))),
        ("flow",(("dp_Pa","Modeled pressure drop (Pa)"),("gap_K","CPU2 − CPU1 (K)")))):
        fig,axes = panels()
        start = int(stem=="effects")
        for ax,(key,title) in zip(axes,items):
            for i,name in enumerate(NAMES):
                if i<start:
                    continue
                rows = d.loc[d.model==name].set_index("window").loc[list(WINDOWS)]
                ax.bar(x+.14*(i-(len(NAMES)-1+start)/2),rows[key],.13,color=COLORS[i],label=LABELS[i])
            if key=="gap_K":
                ax.scatter(x,rows.measured_cpu2_C-rows.measured_cpu1_C,marker="D",s=38,c="black",
                           label="Measured gap",zorder=4)
            ax.set_title(title,loc="left",weight="bold",fontsize=14)
            ax.set_xticks(x,[f"{p:,.0f} W" for p in rows.P_W])
            ax.set_xlabel("Total CPU power",fontsize=12)
        handles,labels = axes[-1].get_legend_handles_labels()
        fig.legend(handles,labels,ncols=4 if stem=="flow" else 3,loc="outside lower center",frameon=False,fontsize=11)
        save(fig,OUT,stem)


def placement():
    from matplotlib.collections import PolyCollection
    from matplotlib.colors import Normalize
    from matplotlib.patches import Rectangle
    fig,axes = plt.subplots(2,1,figsize=(10,5.2),layout="constrained")
    for ax,name,label in zip(axes,("M4","M4b"),("uniform","weighted by forward velocity")):
        rec = record("ss_0012",name)["run"]
        case = cfd.ROOT/"development"/rec["config_hash"]/rec["run_id"]/"case"
        last = case/str(v.load(case/"inputs.json")["config"]["iterations"])
        for region in cfd.mesh.REGIONS:
            xy = m0_report.geometry(case,region)[0]*1000
            values = m0_report.read_value(last/region/"T")-273.15
            poly = PolyCollection(xy,array=values,norm=Normalize(45,83),cmap="inferno",
                                  edgecolors="none",rasterized=True)
            ax.add_collection(poly)
        for start in (195,335):
            ax.add_patch(Rectangle((start,8),90,24,fill=False,lw=1,ls="--",ec="white"))
        ax.set(xlim=(0,508),ylim=(0,40),yticks=[0,20,40],ylabel="y (mm)")
        ax.set_title(f"{name}   /   {label}",loc="left",weight="bold",fontsize=13)
    axes[-1].set_xlabel("x (mm)     •     Flow to the right     •     Vertical distances exaggerated")
    fig.colorbar(poly,ax=axes,label="Temperature (°C)",pad=.02)
    save(fig,OUT,"placement")


if __name__=="__main__":
    data = compare()
    identifiability(data)
    electrical()
    plots(data)
    placement()
