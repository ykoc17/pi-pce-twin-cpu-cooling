import numpy as np
import pandas as pd
from thermal_twin import experimental_surrogates as ex


def test_prompt13_replay():
    d,m = ex.evaluate(ex.archived())
    assert d.inside_reference.all() and d.inside_hull.sum()==2
    assert d[ex.ID].tolist()==ex.gate.IDS
    np.testing.assert_array_equal(d.standard_pce_C,d.pi_pce_C)
    old = pd.read_csv(ex.gate.OUT/"primary.csv")
    np.testing.assert_allclose(d.CFD_error_K,old.peak_error_K,atol=1e-8)
    for family in ex.frozen.ROLES.values():
        np.testing.assert_allclose(d[family+"_total_K"],d.CFD_error_K+d[family+"_approx_K"])
        scores = m[(m.prediction==family+"_C")&(m.reference=="experimental_C")]
        assert scores.n.tolist()==[4,3,1,0]
        assert scores.r2.notna().tolist()==[True,False,False,False]
        assert scores.nrmse_pct.notna().tolist()==[True,True,False,False]
        assert np.isclose(scores.iloc[0].under,0.006159763)


def test_outside_box_no_clipping():
    inputs = ex.archived()
    inputs.loc[0,"S_fraction"] = .98
    d,m = ex.evaluate(inputs)
    assert not d.inside_reference.iloc[0] and d.outside_axes.iloc[0]=="S_fraction"
    assert d.loc[0,["standard_pce_C","pi_pce_C"]].isna().all()
    assert m[m.group=="all"].n.tolist()==[4,3,3,3,3]
