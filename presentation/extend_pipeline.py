"""Append the development automation checks after M0 physical limitations."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11g","CFD automation  |  Three development runs pass the numerical checks",
     "comparison",[
         ("Traceable runs", "Each run records the inputs,", "mesh, mapping, solver build,", "logs and balance checks."),
         ("One rejected window", "Air reversed at one outlet face", "in ss_0004. Its failed record", "stays outside the sample table."),
         ("Staged execution", "Reuse successful training runs", "at 50, 75, 100 or 150 points.", "Reserve 50 independent tests.")],
     "M0 holds power fixed with inactive fins. The high peaks have no experimental validation. No training or test runs were launched."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/cfd_pipeline","Stage II automation",before="Thanks for listening!")
