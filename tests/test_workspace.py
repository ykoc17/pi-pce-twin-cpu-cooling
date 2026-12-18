"""Filesystem isolation and compatibility checks without launching OpenFOAM."""
import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("workspace", Path("scripts/workspace.py"))
workspace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workspace)


def test_prepare(tmp_path):
    workspace.prepare(tmp_path)
    workspace.prepare(tmp_path)
    for name, dest in workspace.destinations():
        assert (tmp_path/"results"/name).samefile(tmp_path/"results"/dest)
    old = tmp_path/"results/M1"
    old.unlink()
    old.write_text("11_M1")
    workspace.prepare(tmp_path)
    assert old.is_symlink()
    old.unlink()
    old.write_text("user data")
    with pytest.raises(FileExistsError):
        workspace.prepare(tmp_path)
    assert old.read_text()=="user data"


def test_reject_unsafe_names(tmp_path):
    for name in ("..","/outside","bad/path"):
        with pytest.raises(ValueError):
            workspace.new_study(tmp_path,name,"raw")


def test_calibrated_profile():
    import json
    from thermal_twin import cfd, surrogate_freeze
    cfg=json.loads(Path("configs/cfd/M1_calibrated.json").read_text())
    actual=cfd.configuration(**{key:cfg[key] for key in ("variant","mesh_level","physical","solver")})
    expected=json.loads((surrogate_freeze.BUNDLE/"cfd.json").read_text())
    assert actual==expected["snapshot"]["model"]["configuration"]


@pytest.mark.parametrize("start", ["raw", "training"])
def test_study_isolation(tmp_path, start, monkeypatch):
    for name in ("src", "configs", "geometry", "scripts", "data", "results"):
        (tmp_path / name).symlink_to(workspace.ROOT / name)
    workspace.new_study(tmp_path, "sample", start)
    study = tmp_path / "runs/studies/sample"
    assert not (study / "configs/twin.json").samefile(workspace.ROOT / "configs/twin.json")
    assert (study / "configs/cfd/validation_v1.json").exists() == (start == "training")
    assert (study / "data/raw").exists() == (start == "raw")
    assert not list(study.rglob("test.csv"))
    with pytest.raises(FileExistsError):
        workspace.new_study(tmp_path, "sample", start)
    if start == "training":
        from thermal_twin.pce_study import load_stage
        assert (study / "results/verification/perturbations.csv").is_file()
        monkeypatch.chdir(study)
        assert len(load_stage("A")[0]) == 50
