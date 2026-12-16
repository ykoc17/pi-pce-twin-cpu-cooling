"""Audit the two-grid comparison and regenerate paired field plots."""
import sys
import uuid

import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd

from thermal_twin import cfd, m1, m0_report as audit, mesh, setpoint, verification as v
from thermal_twin.m0_plots import save
from thermal_twin.m1_study import cases, OUT
from thermal_twin.verification_report import refinement

ROOT = cfd.ROOT/"development"


def paths(rec):
    folder = ROOT/rec["config_hash"]/rec["run_id"]
    return folder/"case",ROOT/"flows"/v.load(folder/"flow.json")["id"]


def checkpoint(name):
    """Repeat the energy solution one write earlier on the same flow trajectory."""
    data = v.load(OUT/(name+".json"))
    rec,m = data["run"],data["summary"]
    cfg = rec["job"]["configuration"]
    case,source = paths(rec)
    dest = OUT/(name+"_checkpoint.json")
    if dest.exists() and v.load(dest)["run_id"]==rec["run_id"]:
        return
    prev = case.parent/("checkpoint_"+uuid.uuid4().hex)
    n = cfg["iterations"]
    for field in ("U","p","phi"):
        original = audit.read_value(source/str(n)/"Air"/field,vector=field=="U")
        final = audit.read_value(case/str(m["config"]["iterations"])/"Air"/field,vector=field=="U")
        np.testing.assert_allclose(original,final,atol=1e-11,rtol=1e-9)
    earlier = dict(cfg,iterations=n-cfg["write_interval"])
    m1.energy(prev,source,earlier,cfd.solve)
    prior = audit.report(prev,prev,batch=True)
    m1.audit_exchange(prev,source,prior)
    delta = {k:prior["temperatures"][k]-m["temperatures"][k] for k in ("CPU1_max_C","CPU2_max_C")}
    ok = (max(map(abs,delta.values()))<.1 and max(prior["last_100_span_K"].values())<.01
          and abs(prior["results"]["energy_error_fraction"])<.001
          and max(map(abs,prior["regional_imbalance_W"].values()))<.02)
    cfd.save(dest,dict(run_id=rec["run_id"],checkpoint=prev.name,step=earlier["iterations"],
                        delta_K=delta,accepted=bool(ok),summary=prior))
    print(name,delta,ok,flush=True)


def tables():
    old = pd.read_csv(v.OUT/"mesh.csv").set_index("run")
    observed = setpoint.load_development().set_index("observation_id")
    rows = []
    zones = []
    for name,sid,level,changes in cases():
        data = v.load(OUT/(name+".json"))
        rec,m = data["run"],data["summary"]
        base = old.loc[sid+"_"+level]
        x = m["inputs"]
        cfg = rec["job"]["configuration"]
        if rec["status"]!="success" or cfg!=cfd.configuration("M1",level,dict(fin=changes)):
            raise ValueError(f"Unmatched configuration {name}")
        np.testing.assert_allclose([x["P_W"],x["T_inlet_C"],x["S"],x["Q_m3_h"]],
                                   base[["P_W","T_inlet_C","S_fraction","Q_m3_h"]].astype(float),rtol=1e-9)
        common = dict(window=sid,mesh=level,case_id=int(observed.loc[sid,"case_id"]),
                      diagnostic_18_CPU_C=observed.loc[sid,setpoint.TARGET_COLUMN],
                      P_W=x["P_W"],T_inlet_C=x["T_inlet_C"],S_fraction=x["S"],Q_m3_h=x["Q_m3_h"])
        keys = ["CPU1_max_C","CPU2_max_C","CPU1_volAverage_C","CPU2_volAverage_C","T_max_C",
                "rise_K","outlet_C","dp_Pa","inlet_kg_s","mass_error_fraction","energy_error_fraction",
                "source_W","net_out_W","worst_region_W","worst_contact_W","max_jump_K","max_y_plus",
                "last100_residual","span_K","dp_drift_Pa","outlet_drift_K","solver_s","accepted"]
        if not changes:
            rows.append(dict(common,variant="M0",run=name,fin_W=0,
                             **{k:base[k] for k in keys}))
        fins = m["fin_exchange"]
        for key,f in fins.items():
            zones.append(dict(run=name,zone=key,**f,wall_check_W=f["inferred_from_base_walls_W"]-f["air_W"]))
        q = sum(f["air_W"] for f in fins.values())
        r = dict(common,run=name,variant="M1",**m["temperatures"],**m["results"],
                 **cfg["fin"],rise_K=m["temperatures"]["T_max_C"]-x["T_inlet_C"],
                 fin_W=q,fin_share_pct=100*q/x["P_server_W"],source_W=sum(m["integrated_sources_W"].values()),
                 wall_into_air_W=sum(m["heat_into_region_W"]["Air"].values()),
                 worst_region_W=max(map(abs,m["regional_imbalance_W"].values())),
                 worst_contact_W=max(map(abs,m["interface_error_W"].values())),
                 max_jump_K=max(m["max_interface_jump_K"].values()),
                 max_y_plus=max(y[1] for y in m["yPlus_min_max_mean"].values()),
                 span_K=max(m["last_100_span_K"].values()),last100_residual=m["last100_residual"],
                 dp_drift_Pa=m["dp_drift_Pa"],outlet_drift_K=m["outlet_drift_K"],
                 solver_s=m["solver_wall_s"],accepted=all(rec["quality"].values()))
        if not changes:
            check = v.load(OUT/(name+"_checkpoint.json"))
            assert check["run_id"]==rec["run_id"]
            r.update(socket_drift_K=max(map(abs,check["delta_K"].values())),
                     accepted=r["accepted"] and check["accepted"])
        rows.append(r)
    df = pd.DataFrame(rows)
    pd.DataFrame(zones).to_csv(OUT/"exchange.csv",index=False,float_format="%.11g")
    nominal = df[df.run.str.startswith("ss_")]
    nominal.to_csv(OUT/"comparison.csv",index=False,float_format="%.11g")
    idx = df[df.variant=="M1"].set_index("run",drop=False)
    grid = pd.DataFrame([refinement(idx.loc[s+"_coarse"],idx.loc[s+"_medium"]) for s in v.WINDOWS])
    grid.to_csv(OUT/"refinement.csv",index=False)
    sens = idx.loc[["ss_0012_coarse",*idx[~idx.run.str.startswith("ss_")].index]].copy()
    for col in ("T_max_C","dp_Pa","fin_W"):
        sens["delta_"+col] = sens[col]-sens[col].iloc[0]
    sens.to_csv(OUT/"sensitivity.csv",index=False,float_format="%.11g")
    return nominal,sens,grid


def fields(sid):
    v.check_freeze(sid)
    name = sid+"_medium"
    rec = v.load(OUT/(name+".json"))["run"]
    cases_pair = [v.ROOT/name,paths(rec)[0]]
    spec = v.load(mesh.CONFIG)
    geo = {r:audit.geometry(cases_pair[0],r)[0]*1000 for r in mesh.REGIONS}
    fig,axes = plt.subplots(3,2,figsize=(11,6),layout="constrained")
    stats = []
    for j,case in enumerate(cases_pair):
        final = case/str(v.load(case/"inputs.json")["config"]["iterations"])
        vel = audit.read_value(final/"Air/U",vector=True)
        mag = np.linalg.norm(vel,axis=1)
        fields = [{r:audit.read_value(final/r/"T")-273.15 for r in geo},
                  {"Air":mag},{"Air":audit.read_value(final/"Air/p")}]
        area = np.ptp(geo["Air"],axis=1).prod(axis=1)
        row = dict(window=sid,model=f"M{j}",max_speed_m_s=max(mag))
        for zone in ("FinZone1","FinZone2"):
            ix = m1.zone_cells(case,zone)
            row[zone+"_Ux_m_s"] = np.average(vel[ix,0],weights=area[ix])
        stats.append(row)
        for i,(data,label,cmap) in enumerate(zip(fields,("Temperature (°C)","Speed (m/s)","Pressure (Pa)"),
                                                   ("inferno","viridis","coolwarm"))):
            ax = axes[i,j]
            values = np.concatenate(list(data.values()))
            scale = Normalize(values.min(),values.max())
            for region,z in data.items():
                poly = PolyCollection(geo[region],array=z,norm=scale,cmap=cmap,edgecolors="none",rasterized=True)
                ax.add_collection(poly)
            for zone in ("FinZone1","FinZone2"):
                a,b,c,d = mesh.layout(spec)[zone]
                ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor="white",lw=.8,ls="--"))
            ax.set(xlim=(0,508),ylim=(0,40),yticks=[0,20,40],facecolor="#c1cbd2")
            ax.set_title(f"M{j}   /   {label}",loc="left",weight="bold",fontsize=12,color="#123652")
            fig.colorbar(poly,ax=ax,pad=.02,aspect=13)
            if not j:
                ax.set_ylabel("y (mm)")
            if i==2:
                ax.set_xlabel("x (mm)")
    fig.suptitle(f"{sid}   •   Medium grid    /    Individual colour scales    /    Flow →",fontsize=13)
    save(fig,OUT,"fields_"+sid)
    return stats


def convergence():
    fig,axes = plt.subplots(1,3,figsize=(12,4),layout="constrained")
    for sid,color in zip(v.WINDOWS,("#47627c","#00837c")):
        rec = v.load(OUT/(sid+"_medium.json"))["run"]
        case,_ = paths(rec)
        flow = pd.read_csv(case.parent/"flow_history.csv")
        heat = pd.read_csv(case/"history.csv")
        residual = flow[["Ux_initial","Uy_initial","p_rgh_initial","k_initial","omega_initial"]].max(axis=1)
        axes[0].semilogy(flow.iteration,residual,color=color,label=sid)
        axes[1].semilogy(heat.iteration,heat.h_initial,color=color)
        axes[2].plot(heat.iteration,heat.T_max_C,color=color)
    for ax,title in zip(axes,("Worst flow residual","Coupled energy residual","Peak CPU temperature (°C)")):
        ax.set_title(title,loc="left",weight="bold")
        ax.set_xlabel("Flow iteration" if ax==axes[0] else "Heat iteration")
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",alpha=.22)
        if ax!=axes[2]:
            ax.axhline(1e-5,color="#b95029",ls="--",lw=1)
        ax.axvspan(ax.get_lines()[0].get_xdata()[-100],ax.get_lines()[0].get_xdata()[-1],
                   color="#47627c",alpha=.08)
    axes[0].legend(frameon=False)
    fig.supxlabel("Medium M1    /    Initial residuals per iteration    /    Shading marks final 100 steps")
    save(fig,OUT,"convergence")


def plots(df,sens,grid):
    colors = ["#47627c","#00837c","#b95029"]
    def panels():
        fig,axes = plt.subplots(1,2,figsize=(10,5.1),layout="constrained")
        for ax in axes:
            ax.spines[["top","right","left"]].set_visible(False)
            ax.tick_params(length=0,labelsize=12)
            ax.grid(axis="y",color="#dbe4e9",lw=.8)
            ax.set_axisbelow(True)
        return fig,axes

    fig,axes = panels()
    idx = df[df.mesh=="medium"].sort_values("window")
    x = np.arange(2)
    for j,(key,label) in enumerate([("T_max_C","Peak temperature (°C)"),("dp_Pa","Pressure drop (Pa)")]):
        ax = axes[j]
        for i,k in enumerate(("M0","M1")):
            sub = idx[idx.variant==k]
            bars = ax.bar(x+.28*(i-.5),sub[key],.25,color=colors[i],label=k)
            ax.bar_label(bars,fmt="%.1f" if not j else "%.2f",padding=4,fontsize=12)
        if not j:
            ax.scatter(x,sub.diagnostic_18_CPU_C,marker="D",s=58,color=colors[2],label="18-CPU reading",zorder=4)
        ax.set_xticks(x,["385 W","1,045 W"])
        ax.set_xlabel("Total CPU power",fontsize=12)
        ax.set_title(label,fontsize=15,weight="bold",loc="left",pad=16)
        ax.set_ylim(0,idx[key].max()*1.25)
        ax.legend(loc="upper left",frameon=False,fontsize=11)
    save(fig,OUT,"comparison")

    fig,axes = panels()
    labels = ["H × 0.5","H × 1.5","D × 1.5","Fᵈ × 2"]
    for ax,col,title in zip(axes,("delta_T_max_C","delta_dp_Pa"),("Change in peak (K)","Change in pressure drop (Pa)")):
        vals = sens[col].iloc[1:]
        bars = ax.bar(labels,vals,color=[colors[1]]*2+[colors[0]]*2,width=.65)
        ax.bar_label(bars,fmt="%+.2f",fontsize=12,padding=5)
        ax.axhline(0,color="#123652",lw=1)
        ax.margins(y=.22)
        ax.set_title(title,fontsize=15,weight="bold",loc="left",pad=12)
    fig.supxlabel("H   thermal exchange      /      D   viscous drag      /      Fᵈ   inertial drag",fontsize=12)
    save(fig,OUT,"sensitivity")

    fig,axes = panels()
    for ax,col,title in zip(axes,("peak_change_pct","dp_change_pct"),("Peak rise change (%)","Pressure drop change (%)")):
        bars = ax.bar(["385 W","1,045 W"],grid[col],width=.48,color=colors[:2])
        ax.bar_label(bars,fmt="%.3f",padding=4,fontsize=12)
        ax.axhline(1,color=colors[2],ls="--",label="1% target")
        ax.set_ylim(0,max(1.25,1.3*grid[col].max()))
        ax.set_title(title,fontsize=15,weight="bold",loc="left",pad=12)
        ax.set_xlabel("Total CPU power",fontsize=12)
    save(fig,OUT,"refinement")


if __name__=="__main__":
    if "--checkpoints" in sys.argv:
        for name,_,_,changes in cases():
            if not changes:
                checkpoint(name)
    plots(*tables())
    convergence()
    stats = [row for sid in v.WINDOWS for row in fields(sid)]
    pd.DataFrame(stats).to_csv(OUT/"velocities.csv",index=False)
