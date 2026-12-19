# HEATWISE internal report

Open the [editable Word document](thermal_digital_twin_report.docx) or [PDF](thermal_digital_twin_report.pdf). The 31-page report covers frozen M1-A-cubic-v1. The model accepts prescribed CPU power, inlet air temperature and measured fan fraction.

| Question | Read |
| --- | --- |
| What does the release support? | [Decision summary](thermal_digital_twin_report.pdf#page=3) and [next steps](thermal_digital_twin_report.pdf#page=26) |
| How were measurements and CFD handled? | [Experiments and inputs](thermal_digital_twin_report.pdf#page=4), [model and mesh](thermal_digital_twin_report.pdf#page=8), [calibration](thermal_digital_twin_report.pdf#page=14) |
| Why 50 training solves and a cubic? | [Design](thermal_digital_twin_report.pdf#page=16) and [selection](thermal_digital_twin_report.pdf#page=20) |
| What are the errors against CFD and sensors? | [Independent validation, moments and Case 4](thermal_digital_twin_report.pdf#page=21) |
| What remains conceptual? | [Proposed control and uncertainty](thermal_digital_twin_report.pdf#page=24) |
| Where are the exact inputs and release checks? | [Window ledger](thermal_digital_twin_report.pdf#page=28), [coefficients](thermal_digital_twin_report.pdf#page=29) and [reproduction](thermal_digital_twin_report.pdf#page=30) |

The reported sensor comparison reuses one case. Earlier full-release access is documented in Chapter 6. The model cannot certify safe operation or predict power recovery after throttling. The original paper is in [docs](../docs/paper.pdf). The dataset citation follows the supplied release metadata.

## Rebuild on Linux

Run from the root of a prepared Linux checkout. Use Python 3.12, LibreOffice Writer and Math, Liberation Serif, Sans and Mono, and DejaVu fonts. The reviewed PDF was exported with LibreOffice 24.2.7.2. Microsoft Word pagination can differ with font availability and version.

```bash
python3 scripts/workspace.py prepare
python3.12 -m venv /tmp/heatwise-report
source /tmp/heatwise-report/bin/activate
python -m pip install -r report/requirements.txt
python report/scripts/build.py
libreoffice --headless --convert-to pdf --outdir report report/thermal_digital_twin_report.docx
python report/scripts/check.py
```

The [builder](scripts/build.py) reads existing evidence, regenerates the embedded tables and writes the DOCX and [manifest](report_manifest.json). The [checks](scripts/check.py) verify release file digests, native Office Math structures, caption and contents locations, page bounds and formula numbering. They generate contact sheets in a temporary directory and record both document hashes. No simulation or model fitting occurs. Rebuild after changing source files or the cumulative presentation to refresh the inventory.

## Editing

Edit the [manuscript](source/manuscript.txt), [editorial tables](source/tables.txt) and [references](references/sources.txt). A rebuild replaces the generated documents. Save direct Word edits separately. After structural edits, refresh Word fields and check the contents, pagination and links in the repository guides.

Each source line is a paragraph. A leading `#` starts a chapter, `+` starts a section page, `!` starts front matter and `^` adds a subheading. Use `=` for an editable display equation, `$` for code, `>` for a decision, `@ or %` for figures or tables, `~#` for contents and `&` for references. Figures and tables use a key, short title and caption separated by pipes. Only cited assets appear in this edition. The older illustrative calculations and diagrams remain available separately and are unnecessary for rebuilding the document.
