# Frozen predictors

[M1-A-cubic-v1](M1-A-cubic-v1/) is one release with two predictors. M1 identifies the calibrated CFD generator, A the 50-sample training release, cubic the polynomial degree and v1 the release version.

* pi_pce.json is the primary surrogate. standard_pce.json is the comparison. Their coefficients coincide because the unconstrained fit already met the sampled inequalities.
* cfd.json records the physical configuration. The manifest ties both predictors to their training rows, basis, constraints, split plan, review and file hashes.
* Earlier physical variants live in [configuration and code](../configs/README.md). Their comparisons are in [results](../results/README.md). Provisional regression fits remain in stages 18 and 19.

Use thermal_twin.surrogate_freeze.load_frozen from the root. Preserve this bundle when creating a new version.
