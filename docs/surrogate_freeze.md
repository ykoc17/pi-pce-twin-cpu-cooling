# Final surrogate freeze M1-A-cubic-v1

**Subsequent approval.** The independent test gate was approved and [completed](independent.md) after this freeze.

STOP was approved at Stage A. The [release manifest](../models/M1-A-cubic-v1/manifest.json) records the final decision. Its SHA-256 is `4d0693f6fa2f19d38190f6b694ef876edb84bf8b85d4540d90d4dceb189a9038`.

## Selection history

1. The [standard](standard_pce.md) and [physics-informed](pi_pce.md) studies provisionally selected total degree three. The [joint review](sequential_review.md) compared degrees one through three on the same splits. Only the cubics passed all criteria. The archived prior_review.json records the recommendation before approval.
2. Fifty is the first investigated training budget satisfying the approved criteria. A mathematical minimum remains unknown. Stopping avoids 100 training solves relative to 150. No extension was run.
3. The final decision supersedes the initial preference for simplicity. **PI-PCE is primary** for methodological consistency with the project. Standard PCE is the controlled comparison. All 20 coefficients are identical, so both models have identical predictions and predictive performance. PI-PCE has demonstrated no accuracy or training sample-efficiency advantage.

Across 20 repetitions of five-fold training CV, both achieved RMSE 0.160 K, MAE 0.112 K and worst underprediction 0.652 K. Each fold fit 40 observations. Both final fits use all 50 observations, with rank 20 and condition number 2.46. No independent synthetic performance has been assessed.

The unconstrained cubic already satisfies every imposed derivative constraint. The PI solver accepted OLS without adjustment. The signs for power, inlet and setpoint are respectively nonnegative, nonnegative and nonpositive on the 5³ constraint grid and 31³ diagnostic grid within tolerance 1e-8. Cubic derivatives are quadratic. Sampled monotonicity provides no mathematical guarantee between grid points.

## Frozen contract

The bundle includes the exact training CSV with ordered IDs tr001 through tr050, run provenance, frozen M1 configuration, splits, candidate results, regression and constraint settings and [unchanged approved criteria](../models/M1-A-cubic-v1/criteria.json). Both model files specify input bounds, ordered multi-indices and coefficients. The inputs are total power across 18 CPUs in W, inlet temperature in °C and actuator fraction S. The output is the hotter of the two representative CFD CPU peaks in °C.

Each independent uniform reference interval [a,b] maps to ξ = 2(x−a)/(b−a)−1. The basis multiplies the three Legendre factors √(2k+1) Lₖ(ξ), with total order at most three. Evaluation rejects out-of-domain inputs. The reference distribution describes the design domain. Operational frequencies remain unspecified.

From the repository root in the project environment, load either fit with integrity checks.

```python
from thermal_twin.surrogate_freeze import load_frozen
primary = load_frozen()
comparison = load_frozen("comparison")
```

Run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pytest -q tests/test_surrogate_freeze.py` to rebuild in a temporary directory and verify every digest. Publication refuses to overwrite a release. Preserve this version for future comparisons.

## Next gate

Separate manual approval is required before running the 50 independent synthetic cases, accessing targets or assessing moment preservation. Keep criteria unchanged and the thermal boundary unassessed. Compare paired surrogate and CFD moments on identical test inputs, keeping finite-design effects distinct from analytical reference moments. Never tune, switch models or select samples using test results. Report any primary failure and require a new development iteration with independent evidence.
