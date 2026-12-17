"""Replot paired training-only PI-PCE evidence without executing CFD."""
import sys
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.ticker import FixedLocator, NullLocator, StrMethodFormatter
import numpy as np
import pandas as pd
from thermal_twin.pi_study import OUT,base,pce
from thermal_twin.pce_report import pair,save,COLORS


def build(stage):
    out = OUT/stage
    scores = pd.read_csv(out/"comparison.csv")
    d = scores[scores.kind=="cv"]
    methods = [("ols","Standard",COLORS[0]),("pi","Physics-informed",COLORS[2])]
    fig,axes = pair()
    for ax,key,title in zip(axes,("rmse_K","under_K"),("Out-of-fold RMSE","Largest underprediction")):
        for i,(tag,label,color) in enumerate(methods):
            ax.bar(d.degree+(i-.5)*.36,d[key+"_"+tag],.36,color=color,label=label)
        ax.set(xticks=d.degree,xlabel="Polynomial degree",ylabel=title+" (K)")
        ax.legend(frameon=False)
    save(fig,out,"accuracy")
    fig,axes = pair()
    for ax,(tag,label,_) in zip(axes,methods):
        for degree,g in scores.groupby("degree"):
            g = g.sort_values("n_fit")
            color = COLORS[(degree-1)%len(COLORS)]
            ax.plot(g.n_fit,g["rmse_K_"+tag],"o-",color=color,label=f"Degree {degree}")
            ax.vlines(g.n_fit,g["repeat_min_K_"+tag],g["repeat_max_K_"+tag],color=color,lw=2)
        ax.set(xticks=sorted(scores.n_fit.unique()),xlabel="Rows used for regression",
               ylabel="Out-of-fold RMSE (K)",yscale="log",title=label)
        ax.yaxis.set_major_locator(FixedLocator([.1,.2,.5,1,2]))
        ax.yaxis.set_minor_locator(NullLocator())
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        ax.legend(frameon=False,loc="lower left",fontsize=9)
    axes[1].set_ylim(axes[0].get_ylim())
    fig.supxlabel("Vertical lines span complete repetitions. The 45-row fits use paired half-folds.",fontsize=11)
    save(fig,out,"learning")
    b = pce.StandardPCE.load(out/"provisional.json").bounds
    coeff = pd.read_csv(out/"coefficients.csv")
    coeff = coeff[coeff.degree==2]
    models = [pce.StandardPCE(b,2,coeff[tag+"_C"].values) for tag,_,_ in methods]
    power,fan = np.meshgrid(np.linspace(*b[0],110),np.linspace(*b[2],110))
    grid = np.column_stack((power.ravel(),np.full(power.size,35.),fan.ravel()))
    temp = [m.predict(grid).reshape(fan.shape) for m in models]
    deriv = [m.gradient(grid)[:,2].reshape(fan.shape) for m in models]
    for fields,stem,title in [(temp,"surfaces","Peak temperature (°C)"),(deriv,"sign","Setpoint slope (K/fraction)")]:
        fig,axes = plt.subplots(1,2,figsize=(10.5,4.9),layout="constrained")
        for ax,field,(_,label,_) in zip(axes,fields,methods):
            if stem=="sign":
                norm = TwoSlopeNorm(0,vmin=min(-1,np.min(fields)),vmax=max(1,np.max(fields)))
                img = ax.pcolormesh(power,fan,field,cmap="RdBu_r",norm=norm,rasterized=True)
                if field.min()<0<field.max():
                    ax.contour(power,fan,field,levels=[0],colors="k",linewidths=1)
            else:
                img = ax.pcolormesh(power,fan,field,cmap="inferno",vmin=np.min(fields),vmax=np.max(fields),rasterized=True)
                lines = ax.contour(power,fan,field,colors="white",linewidths=.6)
                ax.clabel(lines,fmt="%.0f",fontsize=9)
            ax.set(title=label+" quadratic",xlabel="Total CPU power (W)",ylabel="Fan setpoint fraction")
        fig.colorbar(img,ax=axes,label=title)
        fig.supxlabel("Inlet fixed at 35 °C. Both models use all 50 training points.",fontsize=11)
        save(fig,out,stem)
    fig,(ax,bx) = pair()
    ax.barh([f"({a},{t},{s})" for a,t,s in coeff[["P","T","S"]].values],
            coeff.change_K,color=COLORS[0])
    ax.axvline(0,color="black",lw=.8)
    ax.set(title="Quadratic coefficients",ylabel="Orders (P, inlet, S)",xlabel="Constrained minus standard (K)")
    diff = temp[1]-temp[0]
    lim = abs(diff).max()
    img = bx.pcolormesh(power,fan,diff,cmap="RdBu_r",vmin=-lim,vmax=lim,rasterized=True)
    bx.set(title="Peak change at 35 °C inlet",xlabel="Total CPU power (W)",ylabel="Fan setpoint")
    fig.colorbar(img,ax=bx,label="Change (K)")
    save(fig,out,"change")


if __name__=="__main__":
    build(sys.argv[1])
