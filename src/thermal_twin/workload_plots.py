"""Development only. Socket-window means are descriptive paired measurements."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap


@plt.rc_context({"pdf.fonttype":42,"font.size":9,"axes.spines.top":False,
                 "axes.spines.right":False,"axes.grid":True,"grid.color":"#e4e9ef",
                 "axes.axisbelow":True})
def figures(w,c,raw,clean,out):
    from thermal_twin.workload import LEVEL, POWER, UTIL, TARGET_COLUMN, SETPOINT, INLET
    def save(fig,name):
        for ext in ["pdf","png"]:
            fig.savefig(out/f"{name}.{ext}",dpi=320,bbox_inches="tight")
        plt.close(fig)

    colors=["#00549f","#009688","#c06b00","#82579b","#bf334d"]
    fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
    for ax,y,label in zip(axes,["frequency_GHz","power_W"],["Socket frequency (GHz)","Socket power (W)"]):
        for color,(level,g) in zip(colors,c.groupby("level")):
            ax.scatter(g.temp_C,g[y],s=15,color=color,alpha=.72,label=f"{level:.0%}")
        ax.axvline(94,color="#444",ls=":",lw=1)
        ax.set(xlabel="Socket temperature (°C)",ylabel=label)
    axes[0].legend(title="Proxy",frameon=False,ncol=2,fontsize=8)
    save(fig,"temperature")

    fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
    for ax,y,label in zip(axes,[POWER,"socket_mean_GHz"],["Total CPU power (W)","Mean of socket clocks (GHz)"]):
        for i,(case,g) in enumerate(w.groupby("case_id")):
            ax.scatter(g[LEVEL]*100+(i-1.5)*1.3,g[y],color=colors[i],s=26,label=f"Case {case}")
        ax.set(xlabel="Protocol proxy (%)",ylabel=label,xticks=[0,25,50,75,100])
    axes[0].legend(frameon=False)
    save(fig,"levels")

    fig,axes=plt.subplots(1,3,figsize=(9,4),layout="constrained",sharey=True)
    full=c[c.level==1]
    for ax,y,label in zip(axes,["temp_C","power_W","frequency_GHz"],["Temperature (°C)","Power (W)","Clock (GHz)"]):
        a=full.pivot(index=["server","position"],columns="case_id",values=y)
        ax.grid(False)
        im=ax.imshow(a,cmap="viridis",aspect="auto")
        ax.set(xticks=range(4),xticklabels=a.columns,xlabel="Case",title=label,
               yticks=range(len(a)),yticklabels=[f"{i} / {j}" for i,j in a.index])
        fig.colorbar(im,ax=ax,shrink=.8)
    axes[0].set_ylabel("Server / CPU at full proxy load")
    save(fig,"sockets")

    fig,axes=plt.subplots(3,2,figsize=(8,5),layout="constrained",sharex=True,sharey="row")
    for col,case in enumerate([1,5]):
        obs=w[(w.case_id==case)&(w[LEVEL]==1)].iloc[0]
        g=raw[raw.case_id==case].iloc[:48]
        for j,(prefix,label) in enumerate([("cpu_temp_C","°C"),("cpu_power_W","W"),("cpu_freq_Hz","GHz")]):
            ax=axes[j,col]
            for k in (1,2):
                key=f"{prefix}__srv8_cpu{k}"+("_mean" if j==2 else "")
                ax.plot(np.arange(len(g))*5,g[key]/(1e9 if j==2 else 1),color=colors[k],label=f"CPU {k}")
            idx=np.where(g.time_local.between(obs.start_time,obs.end_time))[0]
            if len(idx):
                ax.axvspan(idx[0]*5,idx[-1]*5,color="#00549f",alpha=.1)
            if col==0:
                ax.set_ylabel(label)
        axes[0,col].set_title(f"Server 8   /   Case {case}")
        axes[2,col].set_xlabel("Minutes since case start")
    axes[1,0].legend(frameon=False,ncol=2,fontsize=8)
    save(fig,"traces")

    fig,ax=plt.subplots(figsize=(7,3.6),layout="constrained")
    keys=["no apparent","suspected","strong","indeterminate"]
    a=w.pivot(index="case_id",columns=LEVEL,values="classification")
    ax.grid(False)
    ax.imshow(a.apply(lambda col: col.map(dict(zip(keys,range(4))))).to_numpy(float),
              cmap=ListedColormap(["#c9e8e4","#ffe0a6","#f5b2ae","#dedede"]),vmin=0,vmax=3,aspect="auto")
    for (i,j),v in np.ndenumerate(a.to_numpy()):
        ax.text(j,i,v if isinstance(v,str) else "—",ha="center",va="center")
    ax.set(xticks=range(5),xticklabels=["Idle","25%","50%","75%","100%"],
           yticks=range(4),yticklabels=a.index,ylabel="Development case",xlabel="Nominal proxy band")
    save(fig,"classification")

    fig,axes=plt.subplots(2,2,figsize=(8,5),layout="constrained",sharey=True)
    for ax,x,label in zip(axes.flat,[TARGET_COLUMN,INLET,SETPOINT,"mean_GHz"],
                          ["Maximum CPU mean (°C)","Inlet (°C)","S (fraction)","Reported clock (GHz)"]):
        for i,(case,g) in enumerate(clean.groupby("case_id")):
            ax.scatter(g[x],g.level_error_W,color=colors[i],label=f"Case {case}")
        ax.axhline(0,color="#444",lw=.8)
        ax.set_xlabel(label)
    axes[0,0].legend(frameon=False,ncol=2,fontsize=7)
    fig.supylabel("Omitted-case estimate − measured power (W)",fontsize=10)
    save(fig,"residuals")

    import json
    import pandas as pd
    from thermal_twin.workload import _predict
    specs = json.loads((out/"models.json").read_text())["models"]
    fig,axes=plt.subplots(1,2,figsize=(8,4),layout="constrained")
    grid=pd.DataFrame({LEVEL:np.linspace(0,.5,301)})
    for name,color in zip(["linear","quadratic","idle_power","piecewise"],colors):
        axes[0].plot(100*grid[LEVEL],_predict(specs[name],grid),color=color,
                     label=name.replace("_"," ").capitalize())
    axes[0].scatter(100*clean[LEVEL],clean[POWER],color="#182634",s=20,zorder=4)
    axes[0].set_ylabel("Total CPU power (W)")
    axes[0].legend(frameon=False,fontsize=8)
    for i,(case,g) in enumerate(clean.groupby("case_id")):
        x=100*g[LEVEL]+(i-1.5)*.8
        selected=c[c.observation_id.isin(g.observation_id)].groupby("observation_id").alpha_server
        axes[1].vlines(x,selected.min().loc[g.observation_id],selected.max().loc[g.observation_id],
                       color=colors[i],alpha=.5)
        axes[1].scatter(x,g.alpha,label=f"Case {case}",color=colors[i],s=22)
    axes[1].axhline(.5,ls="--",color="#444",lw=1)
    axes[1].set_ylabel("CPU 1 share and server range")
    axes[1].legend(frameon=False,fontsize=8,ncol=2)
    for ax in axes:
        ax.set(xlabel="Nominal proxy (%)",xticks=[0,25,50])
    save(fig,"power_split")
