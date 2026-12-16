"""Append the sampling decision and pilot evidence after physical validation."""
import pandas as pd
from extend_relationships import ROOT, build

OUT = ROOT/"results/sampling_v1"


def slides():
    data = pd.read_csv(OUT/"pilot.csv")
    budget = pd.read_csv(OUT/"budget.csv")
    if len(data)!=10 or not data.numerically_valid.all():
        raise ValueError("Check pilot evidence")
    return [
        ("11ae", "Synthetic inputs  |  Reference and experimental support", "support", [
            ("Independent uniforms", "Use P from 385 to 1,786 W,", "inlet from 25 to 45.06 °C and", "S from 0.435 to 0.902 (rounded)."),
            ("Joint coverage", "Only 5 of the first 50 lie inside", "the 3D development hull. Shading", "shows two projections only."),
            ("Prescribed power", "Keep hot scenarios for Legendre", "PCE and Sobol analysis. Actual", "throttling remains outside M1.")],
         "Orange points are the ten pilot inputs. The reference distribution describes simulation scenarios only."),
        ("11af", "Sequential design  |  Reuse every completed point", "quality", [
            ("Exact nested LHS", "Each axis uses all N strata at", "N = 50, 75, 100 and 150. Swaps", "only move new points."),
            ("Input-only comparison", "Lower discrepancy and larger", "spacing at every prefix than this", "scrambled Sobol realization."),
            ("Training decisions", "Start with 50. Add 25, 25 and", "50 only as needed. Use training", "evidence for both PCE methods.")],
         "Distances use the unit cube. The separately seeded 50-point synthetic test design has no CFD outputs."),
        ("11ag", "Candidate stage D  |  150 is a ceiling", "stage_D", [
            ("Cumulative sequence", "First 100 retained in blue.", "The final 50 in green would be", "added only after review."),
            ("Pairwise coverage", "All three projections fill every", "cell in a 5 by 5 grid from the", "75-point stage onward."),
            ("Independent test", "Freeze both surrogate models", "and the training database before", "running the test simulations.")],
         "The figure shows candidate input coordinates. No simulation is implied by a point on this plot."),
        ("11ah", "Frozen M1  |  Ten reusable Stage A pilot solves", "pilot", [
            ("Numerical checks", "All ten runs passed. Keep the", "temperature flag separate from", "numerical validity."),
            ("Thermal response", f"Peaks span {data.T_max_C.min():.1f} to {data.T_max_C.max():.1f} °C.", "Hot points describe fixed power.", "No safety threshold was set."),
            ("Two local workers", f"About {budget.iloc[0].remaining_h*60:.0f} more minutes for the", "remaining 40 Stage A points.", "Await manual approval.")],
         "Numbers identify training rows. Inputs vary jointly. The pilot assesses the pipeline, not surrogate accuracy."),
    ]


if __name__=="__main__":
    build(slides(),OUT,"Synthetic design",before="Thanks for listening!")
