"""Append independent validation after the approved freeze."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11ax","Independent validation  |  Both cubics pass", "parity",[
        ("50 new M1 runs", "All cases passed numerical QA.", "No refitting or model changes.", "PI-PCE remains primary."),
        ("Prediction errors", "RMSE 0.078 K and MAE 0.057 K.", "Maximum absolute error 0.327 K.", "Both models agree exactly."),
        ("Interpretation", "These errors describe agreement", "with frozen M1. Hardware safety", "requires separate evidence.")],
     "The test design spans the reference domain. CFD peak temperatures ranged from 46.40 to 106.93 °C."),
    ("11ay","Thermal errors  |  High power and low cooling", "residuals",[
        ("Largest shortfall", "Case te027 at 1,709 W and", "S = 0.439 ran 0.327 K hotter", "in M1 than in either surrogate."),
        ("Ten points per band", "RMSE at high power 0.126 K,", "low cooling 0.122 K and", "warm inlet 0.061 K."),
        ("Control limitation", "No thermal limit was supplied.", "Near-limit prediction accuracy", "remains unassessed.")],
     "The shaded bands overlap across inputs. Neither cubic shows a sign reversal on the sampled 31 × 31 × 31 grid."),
    ("11az","Moment preservation  |  Separate two effects", "moments",[
        ("Same 50 inputs", "Mean shift −0.0035 K.", "Variance shift −0.0985 K².", "Both shifts are small here."),
        ("Finite design", "Moving from sampled PCE to", "analytical PCE adds 0.0517 K", "and 1.750 K² respectively."),
        ("Reference domain", "The uniform reference mean", "is 76.401 °C. Actual operating", "frequencies remain unknown.")],
     "Total = analytical surrogate moment minus sampled CFD moment. Only the paired term compares identical inputs."),
    ("11ba","Prediction cost  |  Frozen surrogates versus M1", "runtime",[
        ("CFD wall time", "Training took 46.28 minutes.", "Testing took 38.69 minutes.", "Two workers ran 100 cases."),
        ("Single input", "PI-PCE took 0.96 ms versus", "92.76 s per CFD run on average.", "About 96,500 times faster."),
        ("Batch throughput", "One vectorized call evaluates", "all 50 inputs. Timings exclude", "model loading and file I/O.")],
     "Local timing only. Both cubics share the same prediction code. Small timing differences reflect run variability."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/independent/M1-A-cubic-v1","Independent validation",before="Thanks for listening!")
