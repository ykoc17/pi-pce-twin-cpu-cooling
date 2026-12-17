"""Insert the Stage A training-only baseline before the closing slide."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11al", "Standard PCE  |  Choosing the degree on training data", "accuracy", [
        ("Paired comparisons", "20 repeats of five folds. Fit 40", "rows and predict 10 each time.", "Reuse the splits for PI-PCE."),
        ("Provisional cubic", "20 terms and 40 fitting rows.", "RMSE falls from 1.962 to 0.501", "to 0.160 K as degree rises."),
        ("Learning curve", "Cubic fits need at least 40 rows.", "A paired check using 45 rows", "gives 0.147 K RMSE.")],
     "The 50-row fit has no unused training rows. Both curves use logarithmic error axes. Test labels remain unavailable."),
    ("11am", "Stage A  |  Regression stability and complexity", "conditioning", [
        ("Uniform reference", "Use fixed bounds for P, inlet", "and S. Map each to [-1, 1] for", "orthonormal Legendre products."),
        ("Ordinary least squares", "Every fitted matrix has full rank.", "The cubic condition number is", "2.46 on all 50 rows."),
        ("Split sensitivity", "Cubic condition numbers reach", "6.61 on 40 rows. No penalty or", "matrix inverse is needed.")],
     "Use at least two rows per coefficient as a screening rule. Recheck rank and singular values for every fit."),
    ("11an", "Provisional cubic  |  Errors and coefficients", "coefficients", [
        ("Training-only errors", "Largest underprediction across", "the repeated folds is 0.652 K.", "Full-fit RMSE is 0.058 K."),
        ("Dominant terms", "The linear power term is largest.", "The power and fan interaction", "also contributes to the response."),
        ("Reference moments", "Mean 76.40 °C and variance", "289.70 K² under the independent", "uniform reference.")],
     "Each range spans 20 predictions for one training point. This comparison measures agreement with CFD."),
    ("11ao", "Fan derivative  |  A diagnostic for comparing models", "fan_sign", [
        ("Quadratic reversal", "At low power and high S the", "quadratic can predict warming", "when cooling increases."),
        ("Cubic diagnostic", "The cubic has the expected signs", "on a 31 × 31 × 31 grid. This is a", "sampled check only."),
        ("Review remains open", "Compare PI-PCE on the same", "splits before deciding whether", "to add CFD training points.")],
     "Only analytical PCE derivatives are shown. No physical constraints were imposed on this standard baseline."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/standard_pce/A","Standard PCE",before="Thanks for listening!")
