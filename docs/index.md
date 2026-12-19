# ARCOPY documentation

ARCOPY is a Python program, built on [OpenSeesPy](https://openseespydoc.readthedocs.io/), for the seismic
assessment and the cost-based retrofit of plane reinforced concrete (RC) frames. ARCOPY Studio is the set of tools
around it: a web page to build the project, a batch mode for scripts, and a small server that runs ARCOPY from the
page.

## What ARCOPY does

From one project file, ARCOPY runs these 12 steps, one after the other:

| # | Step | What it does |
|---|---|---|
| 1 | Model | Geometry, existing walls, sections and materials. |
| 2 | Loads | Load cases and the combinations of the code chosen in Design data: EN 1990, NTC 2018 or ASCE 7-22 (and your own combinations). |
| 3 | Static | Static analysis of every combination and the storey drifts. |
| 4 | EC2 | Eurocode 2 checks of every member (bending with axial force, shear); the bars and the shear of the existing walls, by the code of Design data (`wall_checks.xlsx`). |
| 5 | N/V/M | Diagrams of the internal forces along the members. |
| 6 | Modal | Seismic masses and the modes of the frame. |
| 7 | Response spectrum | Modal response spectrum analysis (EN 1998-1 or NTC 2008 spectrum) and the EC8 checks: damage limitation, second-order effects (θ), members in the seismic combination, strong columns and weak beams (new buildings). |
| 8 | Time history | Linear time-history analysis with your accelerograms (optional). |
| 9 | Performance | A summary of the checks before the retrofit. |
| 10 | Retrofit search | New RC walls and concrete jackets: the search of the strategies for the minimum total cost. |
| 11 | Retrofit choice | The chosen strategy, checked again with its walls and jackets. |
| 12 | Report | The Word reports and the Excel tables of the assessment and the retrofit. |

For existing buildings ARCOPY follows EN 1998-3 (knowledge level and confidence factor, q-factor approach).
For new buildings it follows EN 1998-1. Every input, with its unit, limits and Eurocode clause, is listed in the
[project file reference](project-file-reference.md).

ARCOPY gives numbers and checks; it does not replace the judgement of the engineer. Read
[What the checks prove](verification.md) to see what has been verified and what has not.

## How you use it

1. **Build the project.** Use the web page `ARCOPY Studio.html` (no installation), or write or edit a project file
   (`.json`, `.yaml` or Excel). See [The web page](web-page.md) and [The project file](project-file.md).
2. **Run ARCOPY.** There are three ways:
   - in the console or in Spyder: `python main.py my_project.json` (ARCOPY asks what is missing);
   - in batch mode, with nobody at the keyboard: `python main.py my_project.json --batch --out my_run`
     (see [Batch mode and results.json](batch-and-results.md));
   - from the web page, in ARCOPY Studio: double-click `Start ARCOPY Studio.bat` (or `python main.py --server`),
     build the project, press Run ARCOPY, and the results open in the same page
     (see [The web page](web-page.md#run-arcopy-from-the-page)). For a server that others reach over the
     network, see [Deployment](deployment.md).
3. **Read the results.** Every run writes a folder with Excel and CSV tables, figures and Word reports
   (see [Output files](outputs.md)). The step Results of the web page shows them as 10 pages.

## Contents

| Page | What it covers |
|---|---|
| [Getting started](getting-started.md) | Install Python and the packages, run the example, find the results. |
| [The web page](web-page.md) | The 10 steps, the quick check, the check of the project file, the 11 result pages. |
| [The project file](project-file.md) | Format 3: the parts of the file, names, positions, units, record files. |
| [Project file reference](project-file-reference.md) | Every input: meaning, unit, default, limits, allowed values, clause (made from the schema). |
| [Batch mode and results.json](batch-and-results.md) | Options, exit codes, `results.json`, `progress.jsonl`, `run_project` for Python. |
| [Output files](outputs.md) | Every file of a run folder, with its sheets and columns. |
| [What the checks prove](verification.md) | Agreement with OpenSees, reference results, the page against ARCOPY. |
| [Troubleshooting](troubleshooting.md) | Spyder, port in use, missing packages, Windows paths, record files. |
| [Deployment](deployment.md) | ARCOPY on a server for other people. |
| [Smart search](smart_search.md) | The Bayesian search of the shear-wall layouts (Optuna), its questions and outputs. |
| [Making a release](release.md) | Version, checks, GitHub, Zenodo DOI, licences. |

## Licence and citation

ARCOPY is released under the MIT licence (file [`LICENSE`](../LICENSE)). It needs OpenSees through OpenSeesPy,
which has its own terms: free for research, education and internal use; commercial redistribution, including a
service that runs `import openseespy`, needs a licence. See [Licences](release.md#licences).

If you use ARCOPY in your work, please cite it as written in the [README](../README.md#citation) or in
[`CITATION.cff`](../CITATION.cff).
