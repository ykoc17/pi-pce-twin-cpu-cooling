# Why a cubic fits frozen M1

Run `PYTHONPATH=src .venv-linux/bin/python scripts/cubic_structure.py` from the repository root. This is a retrospective interpretation of the existing frozen fit. No fitting or model selection uses test results.

In terms.csv, P, T and S are Legendre orders. Each product basis function has unit second moment under the independent uniform reference distribution. The constant term is excluded from the chart. The coefficients are signed in the CSV and shown in absolute value in the figure.

For uniform power, P = μ_P + σ_P Ψ₁(P), where σ_P is the range divided by √12. If temperature is T_inlet + P R_eff(S), expanding R_eff in the fan basis with coefficients r_j gives fan coefficients μ_P r_j and mixed coefficients σ_P r_j. Thus the expected signed ratio is σ_P/μ_P for any nonzero r_j whose two terms are retained. The cubic contains both terms for j = 1 and 2. At j = 3 the mixed term would require degree four. These are structural checks on an approximate fit, not identities imposed in regression. A unit inlet shift predicts an inlet coefficient equal to the inlet standard deviation.

checks.json records the two ratios, CPU2 minus CPU1 minimum peak gaps in the frozen training and test samples, and physical derivative extrema on the 5³ collocation and 31³ diagnostic grids. The derivative order is P (K/W), inlet (K/K), S (K per unit fraction). Finite sampling cannot certify global monotonicity. Effective resistance here uses total rack CPU power and includes the prescribed split. It is not a measured heat sink resistance.
