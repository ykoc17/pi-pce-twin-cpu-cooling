import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from thermal_twin import workload as w
from thermal_twin.setpoint import X, airflow_m3_h


def test_workload_contract():
    config = json.loads(Path("configs/twin.json").read_text())
    assert config["inputs"] == X == [w.POWER, w.INLET, w.SETPOINT]
    assert config["decision_variables"] == ["S_fraction"]
    assert config["T_safe_C"] is None and airflow_m3_h(.6) > 0
    levels = json.loads(w.RULES.read_text())["levels"]
    assert [w.proxy(v, levels) for v in [1.8,26.8,52,77.3,103]] == levels
    assert np.isnan(w.proxy(12.5, levels))
    assert np.isnan(w.proxy(np.nan, levels))


def test_preservation_and_eligibility():
    split = json.loads(w.SPLIT.read_text())
    for role, cases in split.items():
        original = pd.read_csv(w.DATA/f"{role}.csv")
        frame = pd.read_csv(w.DEST/f"{role}.csv")
        assert set(frame.case_id) == set(cases)
        pd.testing.assert_frame_equal(original,frame[original.columns])
        assert frame.commanded_fraction.isna().all()
        assert len(frame[w.CLOCK].columns) == 18
        np.testing.assert_allclose(frame.utilisation_ratio,frame[w.WORKLOAD_COLUMN]/100)
        sub = pd.read_csv(w.DEST/f"screened_{role}.csv")
        assert sub.observation_id.tolist() == frame.loc[frame.classification==w.CLEAR,"observation_id"].tolist()
        assert not frame["validation_candidate" if role=="development" else "calibration_candidate"].any()


def test_development_reproduction():
    d=w.load_development()
    r=w.load_dataset()
    history=r.loc[r.case_id.isin(d.case_id)]
    frame,sockets=w.classify(d,history,json.loads(w.RULES.read_text()),"development")
    assert len(frame)==15 and len(sockets)==270
    assert frame.classification.value_counts().to_dict()=={w.CLEAR:10,"strong":3,"suspected":2}
    assert set(sockets.loc[sockets.classification=="strong","position"])=={2}
    np.testing.assert_allclose(frame.server_mean_pct*2,frame[w.WORKLOAD_COLUMN])
    assert frame.utilisation_ratio.max()>1
    clean=frame.loc[frame.calibration_candidate].copy()
    specs,scores,_=w.study(clean)
    archive=json.loads((w.OUT/"models.json").read_text())
    assert clean.observation_id.tolist()==archive["training_ids"]
    assert set(archive["cases"])=={1,2,3,5}
    for kind in w.CANDIDATES:
        assert specs[kind]==archive["models"][kind] or np.allclose(
            w._predict(specs[kind],clean),w._predict(archive["models"][kind],clean))
    for name in ["linear","quadratic","idle_power","piecewise"]:
        spec=archive["models"][name]
        grid=pd.DataFrame({w.LEVEL:np.linspace(0,.5,101)})
        y=w._predict(spec,grid)
        assert y[0]>0 and np.all(np.diff(y)>0)
        for value in [-.1,.75,np.nan]:
            with pytest.raises(ValueError):
                w._predict(spec,pd.DataFrame({w.LEVEL:[value]}))
    changed=clean.copy()
    mask=clean.case_id==2
    changed.loc[mask,w.POWER]+=20
    w.study(changed)
    for kind in w.CANDIDATES:
        col=kind+"_oof_W"
        np.testing.assert_allclose(clean.loc[mask,col],changed.loc[mask,col])
