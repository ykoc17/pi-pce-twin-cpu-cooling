"""Section 11.3. Exact Sobol decomposition for the frozen uniform reference law."""
from pathlib import Path
import numpy as np
import pandas as pd

from thermal_twin import standard_pce, surrogate_freeze


def main():
    model = surrogate_freeze.load_frozen()
    np.testing.assert_array_equal(model.coefficients, surrogate_freeze.load_frozen("comparison").coefficients)
    active = standard_pce.indices(model.degree)[1:] > 0
    var = model.coefficients[1:]**2
    np.testing.assert_allclose(var.sum(), model.variance())
    shares = var / var.sum()
    terms = [" × ".join(np.array(standard_pce.INPUTS)[mask]) for mask in active]
    components = pd.DataFrame(dict(term=terms, variance_K2=var, index=shares)).groupby("term").sum()
    np.testing.assert_allclose(components["index"].sum(), 1)
    first = shares @ (active & (active.sum(axis=1) == 1)[:, None])
    total = shares @ active
    indices = pd.DataFrame(dict(input=standard_pce.INPUTS, first_order=first, total_effect=total))
    out = Path("results/28_reference_sensitivity")
    out.mkdir(exist_ok=True)
    components.to_csv(out/"components.csv")
    indices.to_csv(out/"indices.csv", index=False)


if __name__ == "__main__":
    main()
