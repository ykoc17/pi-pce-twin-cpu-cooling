"""Record the post-review model choice after the physical studies."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11w", "Model decision  |  Continue development with M1", "comparison", [
        ("Selected physics", "Effective fins, equal CPU powers", "and equal passage flow. Keep", "ideal thermal contact."),
        ("Why retain M1?", "M4b reduced peak error but", "worsened the CPU gap. Its heat", "fraction remains uncertain."),
        ("Remaining checks", "M1 underpredicts both readings.", "Recheck grid sensitivity and", "validate before production.")],
     "Medium grid. The diamonds show the maximum across 18 sensor averages. CFD represents two CPU solids."),
]

if __name__=="__main__":
    build(SLIDES,ROOT/"results/M1","Stage II model selection",before="Thanks for listening!")
