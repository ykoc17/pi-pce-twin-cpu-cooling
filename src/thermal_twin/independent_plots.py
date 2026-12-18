"""Independent validation figures. Both frozen cubics coincide."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from thermal_twin.independent_report import OUT, COLS, frozen, pi
from thermal_twin.sampling_report import BLUE, TEAL, ORANGE, INK, panels, save


def main():
    d = pd.read_csv(OUT/"predictions.csv")
    np.testing.assert_array_equal(d.pi_pce_C,d.standard_pce_C)
    y, p, e = d.T_max_C, d.pi_pce_C, d.pi_pce_error_K
    fig,(a,b) = panels()
    a.plot([y.min(),y.max()],[y.min(),y.max()],color=INK,lw=1)
    a.scatter(y,p,c=TEAL,s=28)
    a.set(xlabel="Independent M1 peak (°C)",ylabel="Surrogate peak (°C)",title="PI-PCE and standard PCE coincide")
    b.hist(e,bins=np.linspace(-max(abs(e)),max(abs(e)),14),color=BLUE,edgecolor="white")
    b.axvline(0,color=INK,lw=1)
    b.axvline(e.mean(),color=ORANGE,ls="--",label=f"Bias {e.mean():+.3f} K")
    b.set(xlabel="Surrogate − M1 (K)",ylabel="Test cases",title="Signed errors on 50 independent inputs")
    b.legend(frameon=False)
    save(fig,OUT,"parity")
    model = frozen.load_frozen()
    names = ["CPU power (W)","Inlet (°C)","Fan fraction"]
    grid = pi.grid(model.bounds,31)
    margin = model.gradient(grid)*pi.SIGNS
    for mode in ("residuals","derivatives"):
        fig,axes = plt.subplots(1,3,figsize=(10.5,4.6),layout="constrained",sharey=mode=="residuals")
        for j,ax in enumerate(axes):
            ax.spines[["top","right"]].set_visible(False)
            ax.axhline(0,color=INK,lw=1)
            ax.set_xlabel(names[j])
            if mode=="residuals":
                ax.scatter(d[COLS[j]],e,c=np.where(e<0,ORANGE,TEAL),s=22)
                cut = model.bounds[j] @ ([.8,.2] if j==2 else [.2,.8])
                ax.axvspan(cut,model.bounds[j,int(j!=2)],alpha=.08,color=BLUE)
                if j==0:
                    ax.set_ylabel("Surrogate − M1 (K)")
            else:
                levels = np.unique(grid[:,j])
                vals = np.array([margin[grid[:,j]==l,j] for l in levels])
                ax.fill_between(levels,vals.min(1),vals.max(1),color=TEAL,alpha=.18)
                ax.plot(levels,vals.min(1),color=TEAL)
                ax.set_title(["∂T/∂P (K/W)","∂T/∂Tᵢₙ (K/K)","−∂T/∂S (K/fraction)"][j])
        fig.suptitle("Shared residuals   |   Shading marks the reviewed fifth of each input range"
                     if mode=="residuals" else "Signed derivatives   |   Minimum and range over each grid slice",color=INK)
        save(fig,OUT,mode)
    t = pd.read_csv(OUT/"runtime.csv").set_index("family")
    fig,(a,b) = panels()
    for ax,col,ref,title in [(a,"single_s",t.mean_CFD_run_s.iloc[0],"One prediction"),
                             (b,"batch_s",t.batch_s.iloc[0]*t.batch_speedup.iloc[0],"All 50 predictions")]:
        values = [ref,t.loc["standard_pce",col],t.loc["pi_pce",col]]
        ax.barh(["M1 CFD","Standard PCE","PI-PCE"],values,color=[ORANGE,BLUE,TEAL],height=.5)
        ax.set(xscale="log",xlabel="Elapsed seconds (log scale)",title=title,xlim=(min(values)/4,ref*150))
        for i,v in enumerate(values):
            ax.text(v*1.3,i,f"{v:.2g}",va="center")
    save(fig,OUT,"runtime")
    m = pd.read_csv(OUT/"moments.csv").query("family == 'pi_pce'")
    fig,(a,b) = panels()
    for ax,(_,row),title in zip((a,b),m.iterrows(),["Mean (K difference)","Variance (K² difference)"]):
        values = [row.paired,row.design,row.total]
        ax.bar(["Paired","Design","Total"],values,color=[TEAL,BLUE,INK])
        ax.axhline(0,color=INK,lw=.8)
        ax.set_title(title)
        ax.margins(y=.25)
        ax.bar_label(ax.containers[0],fmt="%+.3g",padding=4)
    save(fig,OUT,"moments")


if __name__=="__main__":
    main()
