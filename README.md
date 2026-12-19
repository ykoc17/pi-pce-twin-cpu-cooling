# HEATWISE thermal twin

Given total CPU power across 18 CPUs (W), inlet air temperature (°C) and measured tunnel fan setpoint (fraction), predict steady maximum CPU temperature (°C). Only the setpoint is a routine control. The model assumes prescribed power and supports educational studies. It has no throttling feedback or certified safety margin.

## Use the frozen twin

From the repository root on Ubuntu or WSL2, create the environment once. Keep the checkout on the Linux filesystem for symbolic links.

```bash
python3.12 -m venv .venv-linux
source .venv-linux/bin/activate
python -m pip install -r requirements-linux-lock.txt -e '.[dev]'
python scripts/workspace.py prepare
python scripts/workspace.py verify
```

On later visits activate the environment and run from the root. Prediction requires no OpenFOAM installation.

```python
from thermal_twin.surrogate_freeze import load_frozen

inputs = [[1000, 35, 0.65]]  # P_W, T_inlet_C, S_fraction
temperature_C = load_frozen().predict(inputs)
comparison_C = load_frozen("comparison").predict(inputs)
```

## Navigate the project

| Location | Purpose |
| --- | --- |
| [Workflow in Appendix C](report/thermal_digital_twin_report.pdf#page=30) | Reproduce the release or vary parameters in a separate study |
| [data](data/README.md) | Original measurements, steady windows, study partitions and synthetic releases |
| [configs](configs/README.md) | Input definitions, CFD settings, study controls and frozen records |
| [geometry](geometry/) | CAD, STEP exports and geometry notes. The optional [FreeCAD macro](geometry/source/Build_HEATWISE_2D.FCMacro) retains the construction recipe. Meshing reads mesh.json and checks the geometry exports. |
| [src/thermal_twin](src/thermal_twin/) | Importable Python implementation, including executable study modules and OpenFOAM dictionary generators |
| [scripts](scripts/) | Command wrappers, review utilities and workspace management. Keep reusable scientific logic in src. |
| [runs](runs/README.md) | Local solver cases and model index |
| [results](results/README.md) | Numbered study outputs in workflow order |
| [models](models/README.md) | Versioned surrogate release and provenance |
| [tests](tests/) | Automated checks. Run `python -m pytest -q tests/test_workspace.py tests/test_surrogate_freeze.py` for layout and release integrity. |
| [Presentation](presentation/pdf/heatwise-thermal-twin-shortened.pdf) | Cumulative project slides |

See Chapters 2–3, 6 and 10 of the [editable report](report/thermal_digital_twin_report.docx) for input mapping, validation and control assumptions.
