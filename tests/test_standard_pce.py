"""Standard surrogate math, split integrity and Stage A training evidence."""
import json
import numpy as np
import pandas as pd
import pytest
from numpy.polynomial.legendre import leggauss

from thermal_twin import standard_pce as p, pce_study as study

OUT = study.OUT/"A"
MODEL = OUT/"provisional.json"


def test_terms_and_oversampling():
    for degree,n in enumerate([1,4,10,20,35,56,84]):
        idx = p.indices(degree)
        assert len(idx)==n==len(np.unique(idx,axis=0))
        assert np.all(idx.sum(axis=1)<=degree)
        assert p.admissible(2*n,degree) and not p.admissible(2*n-1,degree)
    with pytest.raises(ValueError):
        p.solve(np.ones((9,10)),np.ones(9),2,min_ratio=1)
    with pytest.raises(ValueError,match="Rank"):
        p.solve(np.ones((20,10)),np.ones(20),2)
    with pytest.raises(ValueError):
        p.admissible(9,2,.8)


def test_reference_moments_and_orthonormality():
    m = p.StandardPCE.load(MODEL)
    b = m.bounds
    np.testing.assert_allclose(p.standardize(b.T,b),[[-1]*3,[1]*3])
    with pytest.raises(ValueError,match="Outside"):
        m.predict(b[:,1]+1)
    z,w = leggauss(7)
    nodes = np.stack(np.meshgrid(z,z,z),axis=-1).reshape(-1,3)
    weights = np.prod(np.meshgrid(w,w,w),axis=0).ravel()/8
    x = b.mean(axis=1)+nodes*np.ptp(b,axis=1)/2
    a = p.basis(x,b,6)
    np.testing.assert_allclose(a.T@(a*weights[:,None]),np.eye(84),atol=5e-14)
    y = m.predict(x)
    np.testing.assert_allclose([weights@y,weights@((y-m.mean())**2)],[m.mean(),m.variance()],rtol=1e-12)


def test_recovery_scaling_and_serialization(tmp_path):
    b = np.array([[380,1800],[25,45],[.43,.91]])
    x = np.random.default_rng(16).uniform(*b.T,(50,3))
    y = 12+.03*x[:,0]+x[:,1]-2*x[:,2]**2+.002*x[:,0]*x[:,2]
    m,diag = p.fit(x,y,b,2)
    assert diag["rank"]==10
    np.testing.assert_allclose(y,m.predict(x),atol=1e-10)
    np.testing.assert_allclose(m.gradient(x),np.column_stack([.03+.002*x[:,2],np.ones(50),
                                                          -4*x[:,2]+.002*x[:,0]]),atol=1e-10)
    path = tmp_path/"p.json"
    m.save(path,{})
    np.testing.assert_array_equal(m.predict(x),p.StandardPCE.load(path).predict(x))
    raw = json.loads(path.read_text())
    raw["inputs"].reverse()
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError):
        p.StandardPCE.load(path)


def test_stage_a_derivatives_and_training():
    m = p.StandardPCE.load(MODEL)
    d,b = study.load_stage("A")
    x = d[list(p.INPUTS)].values
    for j in range(3):
        h = np.eye(3)[j]*np.ptp(b,axis=1)*1e-5
        centered = (m.predict(x+h)-m.predict(x-h))/(2*h[j])
        np.testing.assert_allclose(m.gradient(x)[:,j],centered,rtol=1e-7,atol=1e-8)
    refitted,_ = p.fit(x,d[p.TARGET],b,m.degree)
    np.testing.assert_allclose(m.coefficients,refitted.coefficients,atol=1e-12)
    with pytest.raises(ValueError):
        study.load_stage("test")


def test_paired_folds_and_scores():
    d,b = study.load_stage("A")
    plan = json.loads((study.SPLITS/"A.json").read_text())
    cfg = json.loads(study.SPEC.read_text())
    assert plan["splits"]==study.make_splits(d.sample_id.tolist(),cfg)
    ids = set(d.sample_id)
    for split in plan["splits"]:
        pool,val = set(split["fit_order"]),set(split["validation"])
        assert pool.isdisjoint(val) and pool|val==ids
        assert len(pool)==40 and len(val)==10
    models,ratios,fits,oof,_ = study.evaluate(d,b,plan,cfg)
    assert set(models)=={1,2,3}
    assert (fits.ratio>=2).all() and (fits["rank"]==fits.n_basis).all()
    assert (ratios.eligible==(ratios.ratio>=2)).all()
    assert not ratios.loc[(ratios.degree==3)&(ratios.n_fit<40),"eligible"].any()
    assert oof.groupby(["degree","n_fit","repeat","sample_id"]).size().eq(1).all()
    assert oof.groupby(["degree","n_fit","repeat"]).size().eq(50).all()
    scores,_ = study.summarize(fits,oof,plan)
    pd.testing.assert_frame_equal(pd.read_csv(OUT/"scores.csv"),scores)
    eligible = scores[scores.kind=="cv"]
    assert eligible.loc[eligible.rmse_K.idxmin(),"degree"]==p.StandardPCE.load(MODEL).degree
    selected = oof[(oof.kind=="cv")&(oof.degree==3)]
    split = plan["splits"][0]
    train = d.set_index("sample_id").loc[split["fit_order"]]
    model,_ = p.fit(train[list(p.INPUTS)],train[p.TARGET],b,3)
    part = selected[(selected.repeat==1)&(selected.fold==1)]
    assert list(part.sample_id)==split["validation"]
    np.testing.assert_allclose(model.predict(d.set_index("sample_id").loc[part.sample_id,list(p.INPUTS)]),
                               part.predicted_C)
