"""Insert the numerical verification results after the pipeline review."""
import csv
from extend_relationships import ROOT, build

OUT = ROOT/"results/verification"


def slides():
    with (OUT/"refinement.csv").open() as stream:
        changes = [r for r in csv.DictReader(stream) if r["pair"]=="medium-fine"]
    a,b = [float(r["peak_change_K"]) for r in changes]
    return [
        ("11h","Numerical verification  |  Refinement changes the peak","mesh",[
            ("Two development windows","Three grids span 24,232 to","387,712 cells. Both in-plane","spacings halve at each level."),
            ("Medium to fine",f"The peak shifts by {a:.2f} K and",f"{b:.2f} K. We require both 1 K","and 1% of the rise above inlet."),
            ("Peak still grid sensitive","The temperature trends reverse.","Extrapolating the peaks would","give an unreliable error bound.")],
         "We compare M0 with itself across grids. No experimental temperature or held-out case enters the verification."),
        ("11i","Numerical verification  |  Solver and input sensitivity","sensitivity",[
            ("Stopping at 400 steps","Peak change is only 0.034 K,","yet pressure still drifts and","residuals exceed the threshold."),
            ("Discretization matters","Momentum linear upwind lowers","the medium peak by 4.66 K.","Keep upwind for development."),
            ("Six local checks","Power and inlet increases raise","the peak. More cooling lowers it.","Global signs remain unproven.")],
         "C and M denote coarse and medium. Failed checks exclude a trial from accuracy comparisons. Only one input changes per test."),
        ("11j","Computational cost  |  Throughput on the WSL laptop","benchmark",[
            ("Measured scaling","Two workers deliver 1.58 times","serial throughput. Four achieve","2.26 times at 57% efficiency."),
            ("Local recommendation","Use two for routine coarse jobs","and one for fine grids. Each","coarse solver peaks near 115 MiB."),
            ("Provisional settings","Use medium M0 as a reference.","Repeat verification after physics","changes and before production.")],
         "One staged coarse batch per width with mesh reuse. Cost projections exclude setup of new meshes, retries and final audits."),
    ]


if __name__=="__main__":
    build(slides(),OUT,"Stage II numerical verification",before="Thanks for listening!")
