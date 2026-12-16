"""Recompute the bounded objective, direct checks and case-deletion diagnostics."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from thermal_twin import calibration as cal, cfd, power_split as ps, verification as v
from thermal_twin.calibration import OUT, NODES, BOUNDS, INITIAL, CFG, TARGET, CPU
from thermal_twin.m0_plots import save


def metrics(data,name):
    rows = []
    for phase in ("pre","post"):
        for output in ("CPU1","CPU2","rack","gap","positions"):
            names = ["CPU1","CPU2"] if output=="positions" else [output]
            e = data[[phase+"_"+k+"_error_K" for k in names]]
            case_mse = e.pow(2).mean(axis=1).groupby(data.case_id).mean()
            rows.append(dict(sample=name,phase=phase,output=output,n_windows=len(e),
                             n_cases=len(case_mse),bias_K=e.to_numpy().mean(),mae_K=e.abs().to_numpy().mean(),
                             rmse_K=np.sqrt(e.pow(2).to_numpy().mean()),
                             case_balanced_rmse_K=np.sqrt(case_mse.mean()),
                             mean_case_RMSE_K=np.sqrt(case_mse).mean(),
                             worst_signed_K=e.min().min()))
    return rows


def screening():
    refs = pd.read_csv("results/physical/comparison.csv")
    fin = pd.read_csv("results/M1/sensitivity.csv").set_index("run")
    cols = CPU+["outlet_C","dp_Pa"]
    x = refs[refs.window=="ss_0012"].set_index("model")
    base = x.loc["M1",cols].astype(float)
    rows = []
    for parameter,label,step in [("H","low_H","-50%"),("H","high_H","+50%"),
                                ("D","higher_D","+50%"),("F_d","higher_F","+100%"),
                                ("eta_Q","M5","-15%"),("contact","M6","+0.00005 m2 K/W")]:
        d = (fin if label in fin.index else x).loc[label,cols].astype(float)-base
        rows.append(dict(parameter=parameter,step=step,**d.to_dict()))
    split = pd.read_csv("results/power_split/comparison.csv")
    y = split[(split.observation_id=="ss_0012")&(split.mesh=="coarse")&(split.variant=="M2")]
    rows.append(dict(parameter="alpha",step="+0.00962",**(y[cols].iloc[0]-base).to_dict()))
    pd.DataFrame(rows).to_csv(OUT/"screening.csv",index=False)


def profile(d,values,h):
    y = d[TARGET].to_numpy()
    w = cal.weights(d)
    f = lambda H:cal.interpolate(H,NODES,values)
    J = lambda H:np.sum(((f(H)-y)*w)**2)
    grid = np.unique(np.r_[np.linspace(*BOUNDS,401),h])
    p = pd.DataFrame(dict(H=grid,J=[J(H) for H in grid]))
    p["weighted_rmse_K"] = np.sqrt(p.J)
    p.to_csv(OUT/"profile.csv",index=False)
    if np.any(np.diff(np.array([f(H) for H in grid]),axis=0)>=0):
        raise ValueError("Check interpolation monotonicity")
    # Compare finite directions over the three matched M6 operating points.
    table = pd.read_csv("results/physical/comparison.csv")
    m6 = table[table.model=="M6"].set_index("window")
    idx = d.index.get_indexer(m6.index)
    if min(idx)<0:
        raise ValueError("Missing contact point")
    dh = ((f(h+10)-f(h-10))/20)[idx].ravel()
    dr = m6[["delta_"+k for k in CPU]].to_numpy().ravel()
    norms = np.linalg.norm([dh,dr],axis=1)
    jac = np.stack([dh,dr],axis=1)/norms
    # First-order trade-off only. No simultaneous fit.
    shift = -float(dh@dr/(dh@dh))
    diag = dict(direction_cosine=float(jac[:,0]@jac[:,1]),normalized_condition=float(np.linalg.cond(jac)),
                equivalent_H_change=shift,linearized_max_difference_K=float(abs(dr+shift*dh).max()),
                contact_step_m2K_W=5e-5,windows=list(m6.index))
    cfd.save(OUT/"confounding.json",diag)
    return p


def check_flow_table(d,values):
    # Remove a Q knot and reconstruct it from neighboring solves without measured targets.
    rows = []
    for i,sid in enumerate(d.index):
        q = d[cal.QCOL].to_numpy()
        if q[i] in (min(q),max(q)):
            continue
        ii = np.arange(len(d))!=i
        u = 1/q
        jj = np.argsort(u[ii])
        r = (values-d[ps.T].to_numpy()[:,None])/(d[ps.P].to_numpy()[:,None]/18)
        for k,H in enumerate(NODES):
            for j in (0,1):
                est = np.interp(u[i],u[ii][jj],r[k,ii,j][jj])
                rows.append(dict(window=sid,H=H,cpu=j+1,error_K=(est-r[k,i,j])*d[ps.P].iloc[i]/18))
    pd.DataFrame(rows).to_csv(OUT/"flow_interpolation_check.csv",index=False)


def report():
    d = cal.dataset()
    h = cal.fit()
    values = np.stack([cal.temperatures(d.index,k) for k in NODES])
    approx = cal.interpolate(h,NODES,values)
    initial = values[-1]
    direct = cal.temperatures(d.index,h)
    y = d[TARGET].to_numpy()
    w = cal.weights(d)
    rows = []
    windows = ps.setpoint.load_development().set_index(ps.KEY)
    for i,(sid,obs) in enumerate(d.iterrows()):
        row = dict(window=sid,case_id=obs.case_id,period=obs.operating_period_id,
                   start=windows.at[sid,"start_time"],end=windows.at[sid,"end_time"],
                   P_W=obs[ps.P],T_inlet_C=obs[ps.T],S=obs[ps.S],Q_m3_h=obs[cal.QCOL],
                   CPU1_C=y[i,0],CPU2_C=y[i,1],rack_C=obs[ps.setpoint.TARGET_COLUMN],
                   pre1=initial[i,0],pre2=initial[i,1],post1=direct[i,0],post2=direct[i,1],
                   max_interp_error_K=abs(approx[i]-direct[i]).max(),weight_per_position=w[i,0]**2,
                   **cal.errors(obs,initial[i],"pre"),**cal.errors(obs,direct[i],"post"))
        rows.append(row)
    data = pd.DataFrame(rows)
    data.to_csv(OUT/"direct.csv",index=False)
    grouped = cal.grouped(d,values)
    grouped.to_csv(OUT/"grouped.csv",index=False)
    summaries = metrics(data,"direct")+metrics(grouped,"omitted_case")
    for flag,g in grouped.groupby("outside_S"):
        summaries.extend(metrics(g,"outside_S" if flag else "within_S"))
    pd.DataFrame(summaries).to_csv(OUT/"metrics.csv",index=False)
    check_flow_table(d,values)
    screening()
    curve = profile(d,values,h)
    mesh = []
    for level in ("coarse","medium"):
        for k in (INITIAL,h):
            for sid in CFG["mesh_checks"]:
                mesh.append(cal.read_run(sid,k,level))
    table = pd.DataFrame(mesh)
    table.to_csv(OUT/"mesh.csv",index=False)
    recs = [cal.read_run(s,k) for s in d.index for k in [*NODES,h]]
    recs += [r for r in mesh if r["level"]=="medium"]
    records = pd.DataFrame(recs).drop_duplicates("run_id")
    records.to_csv(OUT/"simulations.csv",index=False)
    J0,J1 = [float(np.sum(((a-y)*w)**2)) for a in (initial,direct)]
    colder = d.max_hot_fraction.to_numpy()==0.
    alt,_ = cal.estimate(d.loc[colder],NODES,values[:,colder],"no_intermittent")
    refined,_ = cal.estimate(d,[*NODES,h],np.concatenate([values,direct[None]]),"refit_with_check")
    info = dict(initial_J=J0,verified_J=J1,reduction_pct=100*(1-J1/J0),H=h,
                max_interpolation_K=float(abs(approx-direct).max()),no_intermittent=alt,
                refit_with_check=refined,unique_runs=len(records),
                energy_s=records.energy_s.sum(),flow_s_once=records.drop_duplicates(["window","level"]).flow_s.sum())
    paired = table[table.H==h].set_index(["level","window"])[CPU]
    medium = paired.loc["medium"]
    delta = (medium-paired.loc["coarse"]).abs()
    rise = medium.sub(d.loc[medium.index,ps.T],axis=0)
    info["mesh_max_K"] = float(delta.max().max())
    info["mesh_max_fraction"] = float((delta/rise).max().max())
    alt_run = v.load(OUT/"alternative_contact.json")
    sid = "ss_0012"
    other = round(h+v.load(OUT/"confounding.json")["equivalent_H_change"])
    if (alt_run["status"]!="success" or not all(alt_run["quality"].values())
        or alt_run["job"]["inputs"]!=v.operating(sid)
        or alt_run["job"]["configuration"]!=cfd.configuration("M6","coarse",{"fin":{"H_W_m3K":other}})):
        raise ValueError("Check alternative contact run")
    base = cal.read_run(sid,h)
    info["contact_H"] = other
    info["contact_delta_K"] = {k:alt_run["outputs"][k]-base[k] for k in CPU}
    info["contact_energy_s"] = alt_run["outputs"]["solver_wall_s"]-base["flow_s"]
    cfd.save(OUT/"summary.json",info)
    if info["mesh_max_K"]>1 or info["mesh_max_fraction"]>.01:
        raise ValueError("Review mesh dependence before accepting")
    if info["max_interpolation_K"]>CFG["direct_check_K"] or abs(refined["H"]-h)>CFG["resolution_W_m3K"]:
        raise ValueError("Refine response grid before accepting")
    cfd.save(OUT/"candidate.json",dict(variant="M1",physical=dict(fin=dict(H_W_m3K=h)),
             status="provisional_development_only",windows=list(d.index),mapping=cfd.digest(cfd.MAPPING.read_bytes()),
             spec=cfd.digest(cal.SPEC.read_bytes())))
    plots(curve,data,grouped,h)


def plots(curve,data,grouped,h):
    blue,teal,orange = "#405c78","#00837c","#bd5528"
    def panels():
        fig,axes = plt.subplots(1,2,figsize=(10.5,5.25),layout="constrained")
        for ax in axes:
            ax.spines[["top","right"]].set_visible(False)
            ax.grid(axis="y",color="#dce4ea",lw=.8)
            ax.tick_params(length=3,labelsize=11)
            ax.set_axisbelow(True)
        return fig,axes
    fig,(ax,bx) = panels()
    sensitivity = pd.read_csv(OUT/"screening.csv")
    labels = ["H × 0.5","H × 1.5","D × 1.5","Inertial × 2","Flow × 0.85","Contact","Power split"]
    for i,k in enumerate(CPU):
        ax.barh(np.arange(len(labels))+.34*(i-.5),sensitivity[k],height=.33,color=[blue,teal][i],label=k[:4])
    ax.axvline(0,color=blue,lw=.8)
    ax.set_yticks(range(len(labels)),labels)
    ax.invert_yaxis()
    ax.set_xlabel("Peak change at 1,045 W (K)")
    ax.legend(frameon=False,loc="lower right")
    ax.set_title("One change at a time",loc="left",weight="bold",fontsize=14)
    bx.plot(curve.H/1000,curve.weighted_rmse_K,color=teal,lw=2)
    for k,color,label in ((INITIAL,blue,"Initial"),(h,orange,"Calibrated")):
        bx.scatter(k/1000,curve.loc[curve.H==k,"weighted_rmse_K"].iloc[0],s=65,color=color,label=label,zorder=3)
    bx.set_xlabel("H  (kW / m³ K)")
    bx.set_ylabel("Case-balanced position RMSE (K)")
    bx.legend(frameon=False)
    bx.set_title("Bounded M1 fit",loc="left",weight="bold",fontsize=14)
    save(fig,OUT,"objective")
    fig,axes = panels()
    for ax,k in zip(axes,("CPU1","CPU2")):
        for phase,label,color,m in (("pre","Initial",blue,"o"),("post","Calibrated",teal,"D")):
            ax.scatter(data.P_W,data[f"{phase}_{k}_error_K"],color=color,marker=m,label=label,s=52,alpha=.85)
        ax.axhline(0,color=blue,lw=1)
        ax.set_title(k+" position",loc="left",weight="bold",fontsize=14)
        ax.set_xlabel("Total CPU power (W)")
        ax.set_ylabel("Prediction minus position mean (K)")
        ax.legend(frameon=False,loc="lower left")
    low = min(a.get_ylim()[0] for a in axes)
    high = max(a.get_ylim()[1] for a in axes)
    for ax in axes:
        ax.set_ylim(low,high)
    save(fig,OUT,"residuals")
    fig,(ax,bx) = panels()
    for phase,color,i in (("pre",blue,-1),("post",teal,1)):
        rmse = np.sqrt(grouped[[phase+"_CPU1_error_K",phase+"_CPU2_error_K"]].pow(2).mean(axis=1)
                       .groupby(grouped.case_id).mean())
        ax.bar(np.arange(4)+i*.18,rmse,.35,color=color,label="Initial" if i<0 else "Refitted")
    ax.set_xticks(range(4),["Case 1*","Case 2","Case 3","Case 5*"])
    ax.set_ylabel("Position RMSE (K)")
    ax.legend(frameon=False)
    ax.set_title("Omitted development case",loc="left",weight="bold",fontsize=14)
    bx.axhline(0,color=blue,lw=1)
    for case,g in grouped.groupby("case_id"):
        bx.scatter(g.S,g.post_rack_error_K,s=60,color=orange if g.outside_S.any() else teal)
    bx.set_title("Rack maximum diagnostic",loc="left",weight="bold",fontsize=14)
    bx.set_xlabel("Measured fan setpoint S")
    bx.set_ylabel("Prediction minus rack peak (K)")
    fig.supxlabel("* Orange points and starred cases fall outside the fold’s training range of S.",fontsize=11)
    save(fig,OUT,"grouped")


if __name__=="__main__":
    report()
