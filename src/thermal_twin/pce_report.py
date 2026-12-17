"""Descriptive diagnostics of Stage A or later training-only standard PCE fits."""
import sys
import ast

import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np
import pandas as pd
from scipy.linalg import lstsq

from thermal_twin import pce_study as study, standard_pce as pce
from thermal_twin.m0_plots import save

COLORS = ["#395674","#b45127","#008678","#754886","#496724","#934873"]
LABELS = ["Total CPU power (W)","Inlet (°C)","Setpoint fraction"]


def pair():
    fig,axes = plt.subplots(1,2,figsize=(10.5,4.9),layout="constrained")
    for ax in axes:
        ax.spines[["top","right"]].set_visible(False)
        ax.tick_params(labelsize=11)
        ax.set_axisbelow(True)
        ax.grid(axis="y",color="#dce4ea")
    return fig,axes


def checks(data,models,out):
    x = data[list(pce.INPUTS)].to_numpy()
    y = data[pce.TARGET].to_numpy()
    grid = np.stack(np.meshgrid(*[np.linspace(*b,31) for b in models[1].bounds]),axis=-1).reshape(-1,3)
    rows = []
    for p,m in models.items():
        a = pce.basis(x,m.bounds,p)
        qr = lstsq(a,y,lapack_driver="gelsy")[0]
        g = m.gradient(grid)
        for j,k in enumerate(pce.INPUTS):
            rows.append(dict(degree=p,input=k,min_derivative=g[:,j].min(),max_derivative=g[:,j].max(),
                             grid_points=len(grid),wrong_sign=np.count_nonzero(g[:,j]*[1,1,-1][j]<0),
                             max_coefficient_change_QR_K=np.max(abs(qr-m.coefficients)),
                             max_prediction_change_QR_K=np.max(abs(a@(qr-m.coefficients)))))
    pd.DataFrame(rows).to_csv(out/"checks.csv",index=False)


def accuracy(out,p):
    scores = pd.read_csv(out/"scores.csv")
    full = pd.read_csv(out/"full.csv")
    fits = pd.read_csv(out/"fits.csv")
    cv = scores[scores.kind=="cv"].sort_values("degree")
    fig,(ax,bx) = pair()
    ax.plot(full.degree,full.train_rmse_K,"o--",color=COLORS[0],label="Full training fit")
    ax.plot(cv.degree,cv.rmse_K,"o-",color=COLORS[2],label="Out of fold")
    ax.vlines(cv.degree,cv.repeat_min_K,cv.repeat_max_K,color=COLORS[2],lw=2)
    ax.set(xticks=cv.degree,xlabel="Total degree",ylabel="RMSE (K)",yscale="log",title="Accuracy by degree")
    ax.legend(frameon=False)
    for degree,block in scores.groupby("degree"):
        d = block.sort_values("n_fit")
        color = COLORS[(degree-1)%len(COLORS)]
        bx.plot(d.n_fit,d.rmse_K,"o-",color=color,label=f"Degree {degree}")
        bx.vlines(d.n_fit,d.repeat_min_K,d.repeat_max_K,color=color,lw=2)
    bx.set(xticks=sorted(scores.n_fit.unique()),xlabel="Rows used for regression",ylabel="Out-of-fold RMSE (K)",
           yscale="log",title="Nested fits on common validation rows")
    bx.legend(frameon=False,loc="lower left",fontsize=9)
    from matplotlib.ticker import FixedLocator, NullLocator, StrMethodFormatter
    for panel in (ax,bx):
        panel.yaxis.set_major_locator(FixedLocator([.05,.1,.2,.5,1,2]))
        panel.yaxis.set_minor_locator(NullLocator())
        panel.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
    fig.supxlabel("Vertical lines show the range of RMSE over complete repetitions.",fontsize=11)
    save(fig,out,"accuracy")
    fig,(ax,bx) = pair()
    for row in full.itertuples(index=False):
        singular = ast.literal_eval(row.singular_values)
        color = COLORS[(row.degree-1)%len(COLORS)]
        ax.plot(np.arange(1,len(singular)+1),singular,"o-",ms=4,color=color,label=f"Degree {row.degree}")
        d = fits[(fits.kind=="cv")&(fits.degree==row.degree)]
        bx.scatter(row.degree+np.linspace(-.14,.14,len(d)),d.condition,color=color,s=12,alpha=.6)
    ax.set(xlabel="Singular value index",ylabel="Singular value",title="Full design matrix")
    ax.legend(frameon=False)
    bx.scatter(full.degree,full.condition,color="black",s=55,marker="D",label="Full fit")
    bx.set(xticks=full.degree,xlabel="Total degree",ylabel="Condition number (2-norm)",title="Split variation and full fit")
    bx.legend(frameon=False)
    save(fig,out,"conditioning")
    fig,(ax,bx) = pair()
    d = pd.read_csv(out/"oof.csv")
    d = d[(d.kind=="cv")&(d.degree==p)]
    g = d.groupby("sample_id").agg(observed=("observed_C","first"),low=("error_K","min"),
                                    high=("error_K","max"),avg=("error_K","mean"))
    ax.vlines(g.observed,g.low,g.high,color=COLORS[0],alpha=.5)
    ax.scatter(g.observed,g.avg,s=18,color=COLORS[2])
    ax.axhline(0,color="black",lw=.8)
    ax.set(xlabel="CFD peak (°C)",ylabel="Prediction minus CFD (K)",title="Out-of-fold mean and range by point")
    d = pd.read_csv(out/"coefficients.csv")
    d = d[(d.degree==p)&(d.P+d["T"]+d.S>0)].copy()
    d["index"] = [f"({a},{b},{c})" for a,b,c in d[["P","T","S"]].values]
    d = d.loc[d.coefficient_C.abs().nlargest(12).index].iloc[::-1]
    bx.barh(d["index"],abs(d.coefficient_C),color=np.where(d.coefficient_C>0,COLORS[2],COLORS[1]))
    bx.set(xscale="log",xlabel="Absolute coefficient (K)",ylabel="Orders (P, inlet, S)",title="Largest nonconstant terms")
    fig.supxlabel("Coefficient signs are positive in green and negative in orange.",fontsize=11)
    save(fig,out,"coefficients")


def surfaces(out,models,p):
    m = models[p]
    b = m.bounds
    power,fan = np.meshgrid(np.linspace(*b[0],101),np.linspace(*b[2],101))
    def plane(t):
        return np.column_stack((power.ravel(),np.full(power.size,t),fan.ravel()))
    fig,axes = plt.subplots(1,2,figsize=(10.5,4.9),layout="constrained")
    temp = [m.predict(plane(t)).reshape(power.shape) for t in (25,45)]
    for ax,t,field in zip(axes,(25,45),temp):
        image = ax.pcolormesh(power,fan,field,cmap="inferno",vmin=np.min(temp),vmax=np.max(temp),shading="auto",rasterized=True)
        lines = ax.contour(power,fan,field,colors="white",linewidths=.65)
        ax.clabel(lines,fmt="%.0f",fontsize=9)
        ax.set(xlabel=LABELS[0],ylabel=LABELS[2],title=f"Inlet at {t} °C")
    fig.colorbar(image,ax=axes,label="PCE maximum CPU temperature (°C)")
    save(fig,out,"surfaces")
    grid = plane(35.)
    grad = m.gradient(grid)
    fig,axes = plt.subplots(1,3,figsize=(12,4.8),layout="constrained",sharey=True)
    for j,(ax,title) in enumerate(zip(axes,["Power (K/W)","Inlet (K/K)","Setpoint (K/fraction)"])):
        field = grad[:,j].reshape(power.shape)
        image = ax.pcolormesh(power,fan,field,cmap="viridis",shading="auto",rasterized=True)
        fig.colorbar(image,ax=ax,orientation="horizontal",pad=.16)
        ax.set(xlabel=LABELS[0],title=title)
    axes[0].set_ylabel(LABELS[2])
    fig.suptitle("Physical derivatives at 35 °C inlet",weight="bold")
    save(fig,out,"derivatives")
    if len(models)>=3:
        fig,axes = plt.subplots(1,2,figsize=(10.5,4.9),layout="constrained")
        d = [models[i].gradient(grid)[:,2].reshape(power.shape) for i in [2,3]]
        norm = TwoSlopeNorm(0,vmin=min(np.min(d),-1),vmax=max(np.max(d),1))
        for ax,i,field in zip(axes,[2,3],d):
            img = ax.pcolormesh(power,fan,field,norm=norm,cmap="RdBu_r",shading="auto",rasterized=True)
            if field.min()<0<field.max():
                ax.contour(power,fan,field,levels=[0],colors="black",linewidths=1.1)
            ax.set(title=f"Degree {i}",xlabel=LABELS[0],ylabel=LABELS[2])
        fig.colorbar(img,ax=axes,label="Setpoint derivative (K/fraction)")
        fig.supxlabel("35 °C inlet. Red denotes predicted heating as the setpoint increases.",fontsize=11)
        save(fig,out,"fan_sign")


def build(stage):
    out = study.OUT/stage
    data,bounds = study.load_stage(stage)
    selected = pce.StandardPCE.load(out/"provisional.json")
    coeffs = pd.read_csv(out/"coefficients.csv")
    models = {int(p):pce.StandardPCE(bounds,int(p),g.coefficient_C) for p,g in coeffs.groupby("degree")}
    models[selected.degree] = selected
    checks(data,models,out)
    accuracy(out,selected.degree)
    surfaces(out,models,selected.degree)


if __name__=="__main__":
    build(sys.argv[1])
