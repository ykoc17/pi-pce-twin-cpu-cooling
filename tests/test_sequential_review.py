"""Reproduce the Stage A decision without reading any test inputs or labels."""
import numpy as np
import pandas as pd
import pytest
from thermal_twin import sequential_review as review


def test_threshold_edges():
    r = review.read(review.RULES)
    row = dict(r["limits"],min_ratio=2,min_rank=20,n_basis=20,violations=0)
    assert not review.failures(row,r)
    for k in r["limits"]:
        assert review.failures({**row,k:row[k]+.0001},r)==[k]
    assert set(review.failures(dict(row,min_ratio=1.99,min_rank=19,violations=1),r))=={"rank","ratio","signs"}


def test_paired_gain():
    rules = review.read(review.RULES)
    v = pd.Series([.6,.6,.6])
    assert not review.gain(v,v-.08,rules)["meaningful"]
    assert not review.gain(v,pd.Series([.7,.6,.1]),rules)["meaningful"]
    assert review.gain(v,v-.2,rules)["meaningful"]
    with pytest.raises(ValueError):
        review.gain(v,v[::-1],rules)


def test_stage_a_evidence():
    out = review.OUT
    status = review.read(out/"recommendation.json")
    assert status["criteria_sha256"]==review.digest(review.RULES.read_bytes())
    assert status["recommendation"]=="STOP" and status["status"]=="awaiting manual decision"
    d = pd.read_csv(out/"candidates.csv")
    assert len(d)==6
    assert (d.degree.eq(3)==d.failed.eq("none")).all()
    for family in status["passing_degrees"]:
        raw = pd.read_csv("results/"+family+"/A/oof.csv")
        folds = raw[(raw.kind=="cv")&(raw.degree==3)]
        assert folds.groupby("sample_id").size().eq(20).all()
        candidate = d[(d.family==family)&(d.degree==3)].iloc[0]
        np.testing.assert_allclose(candidate.rmse_K,np.sqrt(np.mean(folds.error_K**2)))
        assert candidate.under_K==pytest.approx(-folds.error_K.min())
        assert not review.failures(candidate,review.read(review.RULES))
    signs = pd.read_csv(out/"signs.csv")
    assert len(pd.read_csv(out/"locations.csv"))==signs["count"].sum()
