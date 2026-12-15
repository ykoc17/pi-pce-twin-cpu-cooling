import json
from shutil import which

import pytest

from thermal_twin.mesh import CONFIG, REGIONS, block_dict, generate, layout, region
from thermal_twin.mesh_checks import inspect_cad, verify

CFG = json.loads(CONFIG.read_text())
AREAS = {"Air": 19240, "CPU1": 180, "CPU2": 180, "SinkBase1": 360,
         "SinkBase2": 360, "FinZone1": 2160, "FinZone2": 2160}


def test_partition():
    assert sum(AREAS[r] for r in REGIONS) == 508*40
    for i in range(9):
        assert region(i, 2) == region(i, 3) == "Air"
    for level in CFG["levels"].values():
        mesh = block_dict(CFG, level)
        assert mesh.count(" 1) simpleGrading") == 36
        assert "type empty" in mesh
    for change in ({"units": "m"}, {"depth": 0}, {"nx": [0]*9}):
        with pytest.raises(ValueError):
            layout({**CFG, **change})


@pytest.mark.skipif(not which("gmsh"), reason="Gmsh CLI unavailable")
def test_cad():
    assert inspect_cad(CFG) == AREAS
    with pytest.raises(ValueError, match="CAD"):
        inspect_cad({**CFG, "x": CFG["x"][:-1]+[509]})


@pytest.mark.skipif(not all(map(which, ("blockMesh", "splitMeshRegions", "topoSet", "checkMesh"))),
                    reason="Source OpenCFD v2512 to run the integration test")
def test_export(tmp_path):
    case = tmp_path/"coarse"
    generate(case, CFG, 1)
    result = verify(case, CFG, 1, AREAS)
    assert result["total_cells"] == 24232
    assert result["openings_m2"]["inlet"] == pytest.approx(0.006604)
    for k in (1, 2):
        assert result["regions"][f"CPU{k}"]["volume_m3"] == pytest.approx(2.9718e-5)
        assert result["air_zones"][f"FinZone{k}"]["cells"] == 2880
        assert result["interfaces"][f"CPU{k}_to_SinkBase{k}"]["faces"] == 60
    boundary = case/"constant/Air/polyMesh/boundary"
    boundary.write_text(boundary.read_text().replace("CPU1_to_Air", "CPU2_to_Air"))
    with pytest.raises(ValueError, match="reciprocal"):
        verify(case, CFG, 1, AREAS)
