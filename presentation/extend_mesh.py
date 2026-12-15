"""Insert the Stage II mesh review after the project roadmap."""
from extend_relationships import ROOT, build

SLIDES = [
    ("11a", "Stage II  |  Geometry of one representative server", "geometry", [
        ("Cross-section verified", "STEP and FreeCAD agree on a", "508 × 40 mm passage with two", "CPUs and two heat sink bases."),
        ("Provisional depth", "A 165.1 mm board width gives", "an inlet area of 0.006604 m².", "Clear width remains unknown."),
        ("Effective fins", "Hatching marks air cells. Fin", "drag and heat transfer still", "require a physical model.")],
     "Each modeled CPU occupies 29.718 cm³. Hardware dimensions and the airflow split across nine servers remain open."),
    ("11b", "Stage II  |  Three grids pass the OpenFOAM mesh checks", "refinement", [
        ("15 regional checks", "Each grid has five connected", "regions and a single cell through", "the depth. All checks passed."),
        ("Six interface pairs", "The two sides match face by", "face, with equal areas and", "opposite normals."),
        ("Manual review", "The smallest cells span 0.1875", "by 0.125 mm in plane. Thermal", "convergence remains untested.")],
     "The same location on each grid shows the CPU in orange, the base in dark blue and the air in light blue."),
]

if __name__ == "__main__":
    build(SLIDES, ROOT / "results/mesh", "Stage II mesh review", before="Thanks for listening!")
