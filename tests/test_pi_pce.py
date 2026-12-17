"""Constrained surrogate tests. No CFD submission or independent test data."""
import json
import numpy as np
import pandas as pd
import pytest
from thermal_twin import pi_pce as pi, pi_study as study, standard_pce as pce

OUT = study.OUT/"A"
BASE = study.base.OUT/"A"


def test_signed_physical_matrix():
    b = np.array([[380,1800],[25,45],[.43,.91]])
    x = np.random.default_rng(42).uniform(*b.T,(18,3))
    c = np.arange(20,dtype=float)
    m = pce.StandardPCE(b,3,c)
    margins = (pi.constraints(x,b,3)@c).reshape(3,-1).T
    for j in range(3):
        h = np.eye(3)[j]*np.ptp(b,axis=1)*1e-6
        fd = (m.predict(x+h)-m.predict(x-h))/(2*h[j])
        np.testing.assert_allclose(margins[:,j],pi.SIGNS[j]*fd,rtol=1e-6,atol=1e-6)


def test_quadratic_corners_and_objective():
    d,b = study.base.load_stage("A")
    x,y = d[list(pce.INPUTS)],d[pce.TARGET].to_numpy()
    ols,_ = pce.fit(x,y,b,2)
    model,log = pi.fit(x,y,b,2)
    corners = pi.constraints(pi.grid(b,2),b,2)
    assert corners.shape==(24,10)
    assert (corners@ols.coefficients).min()<-10
    assert (corners@model.coefficients).min()>=-1e-8
    interior = np.random.default_rng(63).uniform(*b.T,(300,3))
    assert (model.gradient(interior)*pi.SIGNS).min()>=-1e-8
    assert log["converged"] and log["qp_calls"]==1 and log["stationarity"]<1e-6
    sse = np.sum((model.predict(x)-y)**2)
    assert sse==pytest.approx(np.sum((ols.predict(x)-y)**2)+log["training_sse_increase"])
    assert sse<np.sum((y-y.mean())**2)
    with pytest.raises(ValueError):
        pi.fit(x[:39],y[:39],b,3)


def test_interior_violation_requires_refinement():
    b = np.array([[0,1.]]*3)
    x = np.random.default_rng(42).uniform(size=(100,3))
    s = x[:,2]
    # Fan derivative 0.006 - (s-0.375)^2 evades corners and the initial five levels.
    y = x[:,0]+x[:,1]+.006*s-(s-.375)**3/3
    ols,_ = pce.fit(x,y,b,3)
    solver = pi.ConstrainedSolver(b)
    initial,dense = solver.matrices(3)
    assert (initial@ols.coefficients).min()>0 and (dense@ols.coefficients).min()<-.005
    with pytest.raises(RuntimeError,match="screening"):
        pi.fit(x,y,b,3,max_refinements=0)
    model,log = pi.fit(x,y,b,3)
    assert log["refinements"]>0 and log["sign_scope"]=="sampled"
    assert (dense@model.coefficients).min()>=-solver.tol


def test_feasible_ols_and_serialization(tmp_path):
    d,b = study.base.load_stage("A")
    x,y = d[list(pce.INPUTS)],d[pce.TARGET]
    model,info = pi.fit(x,y,b,3)
    assert info["method"]=="feasible OLS"
    model.save(tmp_path/"pi.json",info)
    for f in [tmp_path/"pi.json",OUT/"provisional.json",BASE/"provisional.json"]:
        stored = pce.StandardPCE.load(f)
        np.testing.assert_allclose(stored.predict(x),model.predict(x),atol=1e-10)
    assert json.loads((OUT/"provisional.json").read_text())["status"]=="provisional"


def test_paired_evidence():
    std = pd.read_csv(BASE/"oof.csv")
    con = pd.read_csv(OUT/"oof.csv")
    pd.testing.assert_frame_equal(std.drop(columns=["error_K","predicted_C"]),
                                  con.drop(columns=["error_K","predicted_C"]))
    fits = pd.read_csv(OUT/"fits.csv")
    assert fits.converged.all() and fits.ratio.min()>=2
    assert fits["rank"].eq(fits.n_basis).all()
    assert fits.min_constraint_margin.min()>=-1e-8
    for k in "PTS":
        assert fits["pi_"+k+"_violations"].sum()==0
    for (kind,p,n),g in con.groupby(["kind","degree","n_fit"]):
        scores = pd.read_csv(OUT/"scores.csv")
        row = scores.query("kind==@kind and degree==@p and n_fit==@n").iloc[0]
        assert row.rmse_K==pytest.approx(np.sqrt(np.mean(g.error_K**2)))
        assert row.under_K==pytest.approx(max(0.,-g.error_K.min()))


def test_incompatible_labels_rejected():
    d,_ = study.base.load_stage("A")
    assert study.compatibility(d)["wrong_order"]==0
    d[pce.TARGET] = -d[pce.TARGET]
    with pytest.raises(ValueError,match="conflicting"):
        study.compatibility(d)
