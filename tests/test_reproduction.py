"""Portable grading checks that do not require a solver."""
from pathlib import Path

import pytest

from scripts import checkpoints
from thermal_twin import surrogate_freeze as frozen


def test_relocated_manifest():
    key = "/other/home/repository/src/thermal_twin/validation_flow.py"
    assert checkpoints.archived_path(key) == Path("src/thermal_twin/validation_flow.py")
    with pytest.raises(ValueError):
        checkpoints.archived_path("/unrelated/file.py")
    assert checkpoints.snapshot()["case"] == 4


def test_rebuild_freeze(tmp_path):
    copy = tmp_path / "copy"
    frozen.publish(copy, reproduce_against=frozen.BUNDLE)
    assert frozen.verify(copy) == frozen.verify()
    with pytest.raises(ValueError):
        frozen.verify(copy, expected="wrong")
