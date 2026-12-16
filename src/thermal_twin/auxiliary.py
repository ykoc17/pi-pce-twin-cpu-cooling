"""Electrical scenarios and grouped estimates from the existing development release."""
from pathlib import Path
import numpy as np
import pandas as pd

from thermal_twin import cfd, power_split as ps

OUT = Path("results/physical")
FIT = Path("configs/cfd/auxiliary.json")
A = "auxiliary_electrical_power_W"
MODELS = ("constant","proportional","linear","quadratic")


def design(p,model):
    return np.column_stack([p**k for k in dict(constant=[0],proportional=[1],linear=[0,1],
                                                quadratic=[0,1,2])[model]])


def estimate():
    OUT.mkdir(exist_ok=True,parents=True)
    windows,_ = ps.observations()
    dev = ps.setpoint.load_development().set_index(ps.KEY)
    d = dev[["case_id",ps.P,"total_server_power_W",A,"tunnel_diff_pressure_WT3_SA3_Pa",
             "dp_setpoint_kPa"]].copy()
    d["screen"] = windows.classification
    linked = pd.read_csv("data/derived/development_relationships.csv").set_index(ps.KEY)
    if set(linked.index)!=set(d.index):
        raise ValueError("Inconsistent development windows")
    np.testing.assert_allclose(d[A],d.total_server_power_W-d[ps.P])
    d["extra_air_W"] = linked.calc_air_heat_server_side_W-d[ps.P]
    d["unclosed_W"] = d[A]-d.extra_air_W
    d["apparent_fraction"] = d.extra_air_W/d[A]
    d.to_csv(OUT/"electrical.csv")
    fits,rows = {},[]
    for population,sample in (("screened",d[d.screen=="no apparent"]),("all_development",d)):
        for name in MODELS:
            for case in [None,*sorted(sample.case_id.unique())]:
                train = sample if case is None else sample[sample.case_id!=case]
                p = train[ps.P]
                coef = np.linalg.lstsq(design(p,name),train[A],rcond=None)[0]
                fit = dict(coefficients=coef.tolist(),windows=train.index.tolist(),
                           range_W=[float(p.min()),float(p.max())])
                fits[f"{population}_{name}_{case}"] = fit
                if case is None:
                    if population=="screened" and name=="quadratic":
                        cfd.save(FIT,fit)
                    continue
                test = sample[sample.case_id==case]
                pred = design(test[ps.P],name)@coef
                for (sid,r),value in zip(test.iterrows(),pred):
                    rows.append(dict(population=population,model=name,case_id=case,window=sid,
                                     predicted_W=value,error_W=value-r[A],
                                     outside_training_P=not p.min()<=r[ps.P]<=p.max()))
    cfd.save(OUT/"fits.json",fits)
    df = pd.DataFrame(rows)
    df.to_csv(OUT/"folds.csv",index=False)
    scores = []
    for (sample,model),g in df.groupby(["population","model"]):
        e = g.error_W
        scores.append(dict(sample=sample,model=model,MAE_W=e.abs().mean(),
                           RMSE_W=np.sqrt((e**2).mean()),
                           mean_case_RMSE_W=np.sqrt((e**2).groupby(g.case_id).mean()).mean()))
    pd.DataFrame(scores).to_csv(OUT/"scores.csv",index=False)


if __name__=="__main__":
    estimate()
