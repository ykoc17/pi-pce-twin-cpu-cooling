# Thermal digital twin research report

The editable deliverable is [thermal_digital_twin_report.docx](thermal_digital_twin_report.docx). The [PDF preview](thermal_digital_twin_report.pdf) preserves the reviewed pagination produced by LibreOffice 24.2.7.2. The report is standalone. Regeneration requires the repository and its archived evidence.

## Rebuild on Linux

Run from the repository root under Python 3.12. Use a separate reporting environment. The preview needs LibreOffice Writer and Math, Liberation Serif, Liberation Sans and DejaVu fonts. The requirements record versions seen in the reporting environment. If using the existing Linux project environment with its plotting and PDF packages, only python-docx, lxml, latex2mathml and mathml2omml are additional dependencies.

```bash
python3 -m venv /tmp/heatwise-report
source /tmp/heatwise-report/bin/activate
python -m pip install -r report/requirements.txt
export MPLBACKEND=Agg
python report/scripts/illustrate.py
python report/scripts/build.py
libreoffice --headless --convert-to pdf --outdir report report/thermal_digital_twin_report.docx
python report/scripts/check.py
```

The first two scripts replace report outputs. Keep manual edits in the source files or save a separate Word copy. The renderer must have its Math component installed or equations may be omitted. Word pagination depends on installed fonts and version. In Microsoft Word select the document with Ctrl+A and refresh fields with F9 after edits. Update the entire contents and both caption lists when prompted. Captions use SEQ fields. The lists have cached short entries and page numbers for the delivered edition. Updating in Word can expand captions and reflow pages. Equation labels and prose references are set by the build. Rebuild for structural edits. No macros or externally linked figures are required.

## Source and evidence

- [Manuscript](source/manuscript.txt) is UTF-8. Each line is a paragraph. A leading # denotes a chapter, + a new page with a section heading, ! a front page and ^ an internal heading. A leading $ formats a shell command. A leading = introduces equation source converted to editable Office Math. @ and % introduce figures and tables using a key, short index title and caption separated by pipes. Braced @, % and = in text refer to the most recent item of the respective type. A leading > is a highlighted line. The tilde selects a field index and & inserts the bibliography.
- [Editorial tables](source/tables.txt) use tilde-separated rows and pipe-separated cells. [References](references/sources.txt) are ordered by citation number. Figures drawn for this report are in figures/. Other plots come directly from archived results and all are embedded in Word. The cover repeats the conceptual fin drawing and is excluded from figure numbering.
- [Builder](scripts/build.py) converts release tables and draws on the frozen identifiers, conditional performance tables, calibration and numerical reports. [Manifest](report_manifest.json) records the source inventory, contextual files and release digests. The inventory includes supporting evidence beyond the directly embedded items. No production model module is run.
- [Illustrations](scripts/illustrate.py) evaluates only the explicitly invented example and verifies its four fixed steps by projection. [Illustrative arithmetic](tables/illustration.csv) records the values. It cannot issue commands, fit a model or execute a production optimizer.
- [Checks](scripts/check.py) reopens the package, checks document counts and digests, indexes, equation numbering, obvious formula conversion errors, text bounds and empty pages. It prints a temporary directory of page contact sheets and records preview checksums on success. Inspect layout again after any changes. This is a content and pagination check, not a byte-identical build guarantee.

## Scope of review

The primary result is emulation of a calibrated steady calculation. The physical comparison uses the same four windows in Case 4 and records the earlier full-release test access. Chapter 5 distinguishes the regular mapped-flow run from the separate measured-flow adapter. Chapters 9–14 are proposals. The toy 80 °C limit, 1 K inlet half-width and multiplier 2 are arithmetic choices only. No global sensitivity study or operational control system was added.

Confirm the cover placeholders and dataset citation before submission. The local release README names Zenodo record 23237930. The original paper supplied in the repository confirms the article DOI. The Zenodo landing record could not be independently retrieved for author and version metadata. Unresolved physical points include the pressure units and tap locations, board identity and extrusion width, sensor-to-socket alignment and actual control authority over the external fan. Specifying an engineering limit, margins, settling intervals or protection thresholds requires additional evidence.

This edition was visually reviewed in the PDF rendering. Microsoft Word itself was unavailable on the Linux host. The presentation was deliberately left unchanged under the explicit reporting instructions.
