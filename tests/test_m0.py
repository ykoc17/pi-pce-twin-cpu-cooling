import json
from pathlib import Path
from shutil import which

import pytest

from thermal_twin import m0, m0_report


def config():
    return json.loads(m0.CONFIG.read_text())


def test_inputs_and_scaling():
    grid = json.loads(Path("results/mesh/summary.json").read_text())["levels"]["coarse"]
    values = m0.inputs(config(),grid)
    assert values["case_id"] == 2
    assert values["T_K"] == pytest.approx(308.1588235294)
    assert values["Q_m3_h"] == pytest.approx(242.8368894)
    assert values["velocity_m_s"] == pytest.approx(1.134913)
    assert values["P_server_W"] == pytest.approx(42.748366)
    grid["regions"]["CPU1"]["volume_m3"] *= 2
    grid["openings_m2"]["inlet"] *= 3
    changed = m0.inputs(config(),grid)
    assert changed["velocity_m_s"] == pytest.approx(values["velocity_m_s"]/3)
    assert changed["source_W_m3"]["CPU1"] == pytest.approx(values["source_W_m3"]["CPU1"]/2)
    assert changed["source_W_m3"]["CPU2"] == values["source_W_m3"]["CPU2"]
    with pytest.raises(KeyError):
        m0.inputs(dict(config(),observation_id="ss_0015"),grid)


def test_conservative_configuration():
    cfg = config()
    m0.validate(cfg)
    cfg["CPU"]["Cp"] = 700
    with pytest.raises(ValueError,match="common Cp"):
        m0.validate(cfg)


@pytest.mark.skipif(not all(map(which, ("gmsh","blockMesh","splitMeshRegions","topoSet","checkMesh"))),
                    reason="Requires Gmsh and OpenCFD v2512")
def test_m0_case(tmp_path):
    case = tmp_path/"case"
    m0.prepare(case,config())
    for r in m0.mesh.REGIONS:
        text = (case/"0"/r/"T").read_text()
        assert "frontBack { type empty;" in text
        assert text.count("useImplicit true") == (4 if r=="Air" else 2)
        assert (case/"system"/r/"fvOptions").exists() == r.startswith("CPU")
    assert "volumeMode specific" in (case/"system/CPU1/fvOptions").read_text()
    assert "outlet { type fixedValue" in (case/"0/Air/p_rgh").read_text()


def test_regional_energy_guard():
    meta = dict(results=dict(mass_error_fraction=0,energy_error_fraction=0),
                regional_imbalance_W={"CPU1":1.865},interface_error_W={"pair":0},
                max_interface_jump_K={"pair":0},last_100_span_K={"peak":0},
                final_initial_residuals={"h":1e-9})
    with pytest.raises(ValueError,match="balance"):
        m0_report.check_balance(meta)


def test_mixed_temperature_and_area_pressure(tmp_path):
    import numpy as np

    # Different area and mass weights expose accidental arithmetic averaging.
    (tmp_path/"phi").write_text("inlet { value uniform -2; } outlet { value nonuniform List<scalar> 2 (1 3); }")
    (tmp_path/"p").write_text("inlet { value nonuniform List<scalar> 2 (4 8); } outlet { value uniform 0; }")
    (tmp_path/"T").write_text("internalField nonuniform List<scalar> 2 (310 330); inlet { value uniform 300; }")
    (tmp_path/"U").write_text("internalField nonuniform List<vector> 2 ((1 0 0) (1 0 0)); inlet { value uniform (1 0 0); }")
    patches = dict.fromkeys(("inlet","outlet"), (np.arange(2),np.array([3.,1.]),None))
    result = m0_report.transport(tmp_path,patches,dict(T_K=300,velocity_m_s=1),dict(Cp=1006))
    assert result["outlet_C"] == pytest.approx(325-273.15)
    assert result["dp_Pa"] == 5
    assert result["sensible_W"] == 4*1006*25
    assert result["mass_error_fraction"] == result["kinetic_W"] == 0
