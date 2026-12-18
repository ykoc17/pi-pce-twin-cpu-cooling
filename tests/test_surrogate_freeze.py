import json

import numpy as np
import pandas as pd
import pytest

from thermal_twin import surrogate_freeze as frozen


def test_frozen_cubics():
    manifest = frozen.verify()
    assert manifest["roles"] == {"primary": "pi_pce", "comparison": "standard_pce"}
    data = pd.read_csv(frozen.BUNDLE/"train.csv")
    assert len(data) == data.sample_id.nunique() == 50
    assert data.sample_id.tolist() == manifest["sample_ids"]
    assert manifest["sha256"]["criteria.json"] == frozen.CRITERIA
    a, b = frozen.load_frozen(), frozen.load_frozen("comparison")
    assert a.degree == b.degree == 3 and len(a.coefficients) == 20
    np.testing.assert_array_equal(a.coefficients, b.coefficients)
    x = data[manifest["inputs"]]
    np.testing.assert_array_equal(a.predict(x), b.predict(x))
    grid = np.array(np.meshgrid(*(np.linspace(l, h, 31) for l,h in a.bounds))).reshape(3,-1).T
    assert (a.gradient(grid)*[1, 1, -1] >= -1e-8).all()


def test_republish_and_integrity(tmp_path):
    root = tmp_path/"release"
    frozen.publish(root)
    assert frozen.verify(root) == frozen.verify()
    with pytest.raises(FileExistsError):
        frozen.publish(root)
    (root/"pi_pce.json").write_text("{}")
    with pytest.raises(ValueError, match="pi_pce"):
        frozen.load_frozen(root=root)
    (root/"manifest.json").write_text(json.dumps({}))
    with pytest.raises(ValueError, match="manifest"):
        frozen.verify(root)
