# ARCOPY – Seismic Assessment and Retrofit Optimization of RC Frames with OpenSeesPy

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](requirements.txt)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22812753.svg)](https://doi.org/10.5281/zenodo.22812753)

OpenSeesPy-based framework for the earthquake assessment of existing reinforced concrete (RC) frames and the optimization of their retrofit: Eurocode checks, drift and member performance, RC shear-wall placement, concrete jacketing, cost evaluation and automated reporting.

The framework integrates structural modelling, Eurocode-based assessment procedures, global and local retrofit strategies, comparative cost estimation, and automated reporting within a single workflow.

The current retrofit strategies include:

- **RC shear walls** as a global intervention for controlling lateral deformation and improving the lateral-force-resisting system.
- **Concrete jacketing** as a local intervention for strengthening deficient beams and columns.

The software is intended primarily for **research, preliminary retrofit screening, comparative design, and decision support**.

**ARCOPY Studio** (version 2.0.0) is the web page with ARCOPY behind it: you build the project in steps, see the frame drawn live,
run ARCOPY and read the results in the same page. The console program of the earlier versions is still there.

User manual of the console version (1.2 and 1.3): [Manual_Polito_Work_Station_beta_03_EN.pdf](Manual_Polito_Work_Station_beta_03_EN.pdf)

Version 2.0.0 · MIT licence · [How to cite](#citation) · [Changes](CHANGELOG.md) · [Checked against SAP2000](#verification)

**Documentation: [docs/index.md](docs/index.md)** · [Getting started](docs/getting-started.md) ·
[Web page](docs/web-page.md) · [Project file](docs/project-file.md) · [Batch mode](docs/batch-and-results.md) ·
[Output files](docs/outputs.md) · [Troubleshooting](docs/troubleshooting.md) · [Smart search](docs/smart_search.md)

---

## What's new in v2.0.0

- **ARCOPY Studio**, the web page: ten steps from the design data to the results, the frame drawn live, 11 result pages, no internet needed.
- **Three ways to give the project, with the same result**: the web page (ARCOPY Studio), **Excel sheets** (fill them in; `help/example_frame.xlsx` is a complete example), or a JSON or YAML file / the questions of the console. **Project files** (JSON, YAML, Excel) and a **batch mode** (`python main.py project.json --batch --out FOLDER`) that asks nothing; a local **server** and a Docker image.
- **Load combinations from a code** chosen in the design data (EN 1990, NTC 2018 or ASCE/SEI 7-22); load groups are now optional.
- **Point loads at a position on a beam or a column** (a percentage of the span, from the left end or from the bottom), in the project file, the console and the page.
- **The variable load Q of two or more live cases is a Range Add** (pattern loading), a combination of its own, as in SAP2000; the seismic mass takes all the live cases with ψ2.
- **Roof snow as a load case of its own** (`SNOW`), with the snow category of the chosen code and its ψ0, ψ1, ψ2.
- One interstorey height per storey; materials and sections by name; checks of the existing RC wall panels; a second Word report that explains the selected retrofit.
- **Comparison with SAP2000 of a 4-storey, 4-bay frame** ([examples/F4-4B](examples/F4-4B)): static, modal, response spectrum and linear time history, before and after the retrofit.
- The examples, the tests and the SAP2000 comparison of version 1.3.0 are kept ([examples](examples), [tests](tests), [verification/sap2000](verification/sap2000)).

**From 1.3.0 to 2.0.0:** the console now asks the design data (seismic code, knowledge level, code of the load combinations) first, so
answer files written for 1.3.0 do not fit; the input files of the examples were written again. The results of 1.3.0 are reproduced
(see [Verification](#verification)). Version 1.3.0 stays available as the tag `v1.3.0`. Full list: [CHANGELOG.md](CHANGELOG.md).

---

## What is in this folder

| File or folder | What it is |
|---|---|
| `Start ARCOPY Studio.bat` | Windows: double-click it to start **ARCOPY Studio**: you build the project, run it and read the results in the same page. |
| `ARCOPY Studio.html` | The web page. Open it in Chrome or Edge. By itself it builds and checks the project and shows a quick elastic analysis; with ARCOPY behind it (`Start ARCOPY Studio.bat`) it also runs ARCOPY. |
| `main.py` | The ARCOPY program: the console with questions, a project file, the batch mode (`--batch`) and the server (`--server`). |
| `frame_app/` | The engine of ARCOPY (`framekit`) and the logos used in the reports. `framekit/project_schema.json` lists every input once (type, unit, limits, default, help, Eurocode clause). |
| `help/example_frame.json` | The example project of Studio (3 storeys × 2 bays, one wall), from the first analysis to the retrofit report. The same project is in `help/example_frame.yaml` and `help/example_frame.xlsx` (Excel sheets to fill in). |
| `examples/` | `F4-4B` (4 × 4 frame compared with SAP2000, version 2.0.0), `loads_snow_pattern` (point load at a position, live loads as pattern loading and roof snow), `test_rc_portal` (the verified portal), `six_frames` (the six frames of the paper), `four_storey_frame` (the example of 1.2.0), each with its input file and reference results. |
| `tests/` | `run_verification.py` (33 checks against hand calculations), `verify_test_rc_portal.py` (56 checks of the portal against an independent calculation), `verify_load_features.py` (43 checks of point loads, Q as pattern loading and the roof snow) and `verify_project_formats.py` (the JSON, YAML and Excel forms of a project give the same run). |
| `verification/sap2000/` | The comparison with SAP2000 of version 1.3.0 (portal and six frames): scripts, models, result tables, statistics. |
| `records/` | Acceleration records for the time history (`elcentro.txt`, and the records of the earlier versions); `records.json` gives the time step and unit of each. |
| `docs/` | The documentation (Studio, project file, batch mode, outputs, deployment, release, verification, smart search). |
| `requirements.txt`, `environment.yml` | The Python packages (pip) and the conda environment. |
| `Dockerfile`, `docker-compose.yml` | The Docker image of the server ([Deployment](docs/deployment.md)). |
| `redraw_nvm.py` | Redraws the N/V/M diagrams of a saved run. |
| `LICENSE`, `THIRD_PARTY_NOTICES.md`, `Disclaimer`, `Scope and Limitations` | The licence of ARCOPY, the notices of the parts that come with the page, the disclaimer and the scope of the software. |
| `CITATION.cff`, `.zenodo.json`, `Citation`, `CHANGELOG.md`, `CONTRIBUTING.md` | How to cite ARCOPY, the record for Zenodo, the list of changes, how to report a problem or propose a change. |

## Install (once)

Python 3.12. On Windows it must be 3.12: OpenSeesPy for Windows does not load in Python 3.13 or 3.14 ("DLL load
failed while importing opensees"). With Anaconda, in the Anaconda Prompt, in this folder:

    conda create -n arcopy python=3.12
    conda activate arcopy
    pip install -r requirements.txt

Then type `conda activate arcopy` first each time. For Spyder, install it in the same environment
(`conda install spyder`, then `spyder`). Details and a pip-only install: [Getting started](docs/getting-started.md).

## Start ARCOPY Studio

On Windows, double-click **`Start ARCOPY Studio.bat`** in this folder (after the install above). A window opens and
the page opens in the browser at http://127.0.0.1:8765 . Keep the window open while you work; close it to stop
ARCOPY. On other systems, or from the Anaconda Prompt: `conda activate arcopy`, then `python main.py --server` in this
folder.

Then everything happens in the page:

1. Build the project in the steps Design data, Geometry, Materials, Sections, Walls, Loads, Analysis and Retrofit. The
   page opens on **All steps**, the ring of the ten steps, with a new empty project (1 storey, 1 bay, no wall, no load; the materials to start
   with and the built-in sections B1–B10 and C1–C10 are in it). Build your frame with **New frame…** (any number of storeys
   and bays), or **Open…** a `.json` or `.yaml` project file. The two examples are not loaded by themselves: **New frame… →
   Load the 3×2 example** and **Load the 4×4 frame checked with SAP2000** open them when you ask. Every start from
   `Start ARCOPY Studio.bat` opens a new empty project again; your last project is kept (**Restore it** in the note at the bottom, or **New frame… → Restore the last project**), and a
   reload of the page keeps the project you are working on.
2. In the step Run, press **Run ARCOPY**. The page shows the 12 steps of ARCOPY as they run.
3. At the end the results open by themselves: 11 result pages, the figures, the tables, the Word reports and a zip
   of everything.

No file has to be moved: nothing to download, no Spyder, nothing to upload. Every run is kept in the folder `runs`
and listed under **Earlier runs**. More: [The web page with ARCOPY on your computer](#the-web-page-with-arcopy-on-your-computer-server).

## Three ways to give the project

The inputs of a run can be given in three ways, and all of them give the same run:

1. **ARCOPY Studio**: build the project in the web page, step by step, with the frame drawn live, and run it there.
2. **Excel sheets**: open `help/example_frame.xlsx` (or `examples/loads_snow_pattern/project.xlsx`) in Excel, change the cells
   (one sheet per part, drop-down lists and a note for every input) and run it: `python main.py help/example_frame.xlsx`.
   A cell with a mistake is named in the message.
3. **The code**: a JSON or YAML file (`help/example_frame.json`, `.yaml`) written by hand or by Studio, or the questions of
   the console (`python main.py`).

Every run writes its project again as `project_<run name>.yaml` and `.xlsx` in its folder, so that any run can be repeated
or edited in Excel. `tests/verify_project_formats.py` checks that the three forms of an example give equal results.

## Run the example in the console

From this folder:

    python main.py help/example_frame.json

or open `main.py` in Spyder, press Run and type `help/example_frame.json` at the first question.
Nothing else is asked. The run takes about a minute. From a prompt the figures open in windows and the run waits
until you close them; to run without windows, add `--batch --out example_run` (batch mode, figures saved as files).

The results go to the folder `example_frame` next to `main.py` (`example_frame_2` if it exists already): the Word
reports in `report/`, the Excel and CSV tables of every step, the figures in `figures/`, the project as it was run
(`project_example_frame.yaml` and `.xlsx`) and the saved steps in `_checkpoints/` (run `python main.py` and type
`example_frame` to continue or restart from a step). Every file is described in [Output files](docs/outputs.md).

## The web page alone

`ARCOPY Studio.html` also works when you open it directly (double-click on it), without ARCOPY behind it: you build
and check the project, see a quick elastic analysis, and download the project file, but it cannot run ARCOPY. Its
step Run says how to start ARCOPY Studio, and **Continue in ARCOPY Studio** takes your project (and the record
files you chose in it) there, where you press Run ARCOPY.

It opens on a new empty project (a first start, and every start with `Start ARCOPY Studio.bat`, which keeps your last
project: **Restore it**); a reload of the page keeps the project you are working on. The examples: **New frame… → Load
the 3×2 example** or **Load the 4×4 frame checked with SAP2000**, or **Open…** a file of `help/` or `examples/`. The page
needs no internet (its fonts and the YAML reader are inside it). Go through the steps Design data, Geometry, Materials, Sections, Walls, Loads, Analysis, Retrofit, Run
and Results. Every input of ARCOPY has a field, with its unit, limits, help and Eurocode clause. The page checks
the project file with the same rules and messages as ARCOPY, and **Download** writes the `.json` file to run
with `python main.py`.

The quick results of the page (deformed shape, N, V, M, reactions, modes) use the same elastic model as ARCOPY.
The Eurocode checks, the seismic analyses and the retrofit search run in ARCOPY. See [The web page](docs/web-page.md).

## The web page with ARCOPY on your computer (server)

`Start ARCOPY Studio.bat` (Windows) does this; by hand, in this folder, in the Anaconda Prompt (not the Spyder console):

    python main.py --server

The page opens at http://127.0.0.1:8765 . In its step Run, **Run ARCOPY** sends the project to ARCOPY on this
computer and shows the 12 steps as they run, then the key numbers, the figures, the tables, the Word reports and a
zip of everything, and opens the result pages. Started a second time (a second double-click), it opens the page of the
one that runs, on a new empty project (the project you had is kept: Restore it). A wrong or incomplete project is answered at once with ARCOPY's own messages. Runs are made one
at a time and kept in the folder `runs` (one folder per run). The server answers only this computer (127.0.0.1).
Stop it with Ctrl+C. Options: `--port 8800`, `--runs FOLDER`, `--no-browser`. (FastAPI and Uvicorn, which the
server needs, are in `requirements.txt`.)

**Online use, for a group.** First create a user: `python main.py --add-user anna --access-keys keys.txt` prints
Anna's key once (the file keeps only a salted hash). Then start the server with the keys:
`python main.py --server --host 0.0.0.0 --access-keys keys.txt --no-browser`. Each user logs in once with their key
and sees only their own runs; options set the limits (runs per user and in total, time per run, upload size, how
long finished runs are kept). Without access keys the server refuses any address other than 127.0.0.1, so local use
does not change. With Docker: `docker compose up -d --build` in this folder (http://127.0.0.1:8765). For HTTPS
(Docker and Caddy), users, limits and backups, see [Deployment](docs/deployment.md).

The step **Results** has one page for each group of results, made from `results.json` of the run (earlier runs can
be chosen at the top):

| Page | What it shows |
|---|---|
| Overview | the key numbers, each with the file and the cell it comes from |
| Static | the storey drift ratio of every static combination (one in colour), the table of the combination |
| EC2 checks | the utilisation η of every member on the frame, before the retrofit (static, seismic) and after it; ARCOPY's verdict; the table |
| Walls | the existing walls: the rules of their bars not met, the largest shear utilisation of the panels, the tables of `wall_checks.xlsx` |
| Modal | periods, effective modal masses, the shape of each mode on the frame |
| Response spectrum | the elastic and design spectrum with the modes on it, the base shear of each mode and combined, the drifts ds = q·de |
| EC8 checks | damage limitation and θ of each storey, the drift check, strong columns and weak beams on the frame |
| Time history | roof displacement and base shear in time for each record, the peak storey drifts |
| Performance | ARCOPY's performance summary, the members on the frame |
| Retrofit | the chosen strategy on the frame (walls, jackets, final η), the best strategies with their costs, cost against drift utilisation of every strategy checked, the smart search, the jackets and walls |
| Report and files | the Word reports, the zip, the project as run, every table of the run |

Every number of these pages is a cell of a file of the run. Without the server, the same pages open from the
`results.json` of a run made in batch mode: **Open…**, or the button in the step Results (the figures stay in the
run folder).

## Run without questions (batch mode)

For a script or a server, nobody at the keyboard:

    python main.py help/example_frame.json --batch --out my_run

Options: `--out FOLDER` (the run folder; a folder that holds a saved run is refused, `--resume` continues it) and
`--name NAME` (the name in the files and reports). Nothing is asked: the values that are missing and have no
default are listed all together before any calculation; a missing value with a default takes the default of
`project_schema.json`. Exit code: 0 done, 1 error during the calculation, 2 file refused, 3 values missing,
4 a person is needed. The run folder also holds `results.json` (the run and all its results as data) and
`progress.jsonl` (one line per event). From Python, `run_project` does the same in its own process:

    import sys
    sys.path.insert(0, "frame_app")
    from framekit.run import run_project
    result = run_project("help/example_frame.json", "my_run", on_progress=print)
    result["run"]["status"], result["results"]["summary"]

Details: [Batch mode and results.json](docs/batch-and-results.md).

## When the project file has a mistake

At the start of the run ARCOPY checks every value of the file against `frame_app/framekit/project_schema.json`
and lists all the problems at once, with the place in the file (the cell, for an Excel file). A name that ARCOPY
does not know (for example a misspelled key) is shown as a warning and the run goes on. The web page makes the same
check, with the same messages, before it writes the file. Every input is listed in the
[project file reference](docs/project-file-reference.md).

## The example

`help/example_frame.json`: a frame with 3 storeys (4.5, 3.2, 3.2 m) and 2 bays (6.0, 4.5 m), existing building (EN 1998-3, knowledge level KL2, CF = 1.20):

- materials by name: three existing concretes (frame, roof beams, wall), two existing steels, a new concrete and a new steel for the retrofit;
- five sections (B4, C3, C4, C5 and the roof beam) and one existing wall panel (ground storey, bay 2) with its bars (Ø10/250 vertical, Ø8/250 horizontal, two curtains), checked by EN 1992-1-1 and EN 1998-1;
- load cases G, Q, wind W+ and W−, and the self-weight;
- static analysis and Eurocode 2 checks, modal analysis, response spectrum (ag = 0.25 g, soil B, q = 1.5), drift and seismic checks;
- retrofit: new RC walls and concrete jackets, Bayesian search of 30 strategies, costs, report.

## Console with questions

`python main.py` asks the design data (seismic code and knowledge level, code of the load combinations), then the model, the loads and
the analyses, step by step; or open `main.py` in Spyder and press Run. Instead of a run name you can type the name of a project file
(`.json`, `.yaml` or `.xlsx`): then nothing else is asked.

- Every run has a name; its results go to a folder with that name next to `main.py`.
- After each of the 12 steps the state is saved in `<run>/_checkpoints`. Starting `main.py` again with the same run name lets you continue, or restart from any earlier step without re-entering the model.

---

## Main Features

### Structural modelling

The program interactively generates the structural model and allows the user to define:

- number of storeys and bays;
- structural geometry;
- RC beam and column sections;
- material properties;
- existing shear walls;
- section stiffness: transformed section (concrete plus bars) or gross concrete section;
- permanent, variable, wind, and self-weight load cases;
- live load cases on chosen beams, and optional load groups (Linear Add, Range Add, Envelope);
- wind as one distributed load per storey (or triangular), with an optional leeward part.

The finite-element model is assembled and analysed using **OpenSeesPy**.

### Static analysis

The program generates the load combinations of the code chosen in the design data (EN 1990, NTC 2018 or ASCE/SEI 7-22; version 1.3.0 used its own set) and performs linear static analysis for each combination.

Available outputs include:

- nodal displacements;
- inter-storey drifts;
- deformed shapes;
- axial-force diagrams (N);
- shear-force diagrams (V);
- bending-moment diagrams (M).

Static drift results and member-response data can also be exported for subsequent processing.

### RC member verification

Reinforced-concrete member verification is performed for the implemented ULS combinations using the EC2 assessment modules included in the project.

The workflow evaluates member utilization and identifies critical beams and columns based on quantities such as:

- axial force;
- shear force;
- bending moment;
- axial-flexural utilization;
- shear utilization;
- governing member utilization.

Critical-member results can be visualized directly on the structural model.

---

## Dynamic Analysis

The framework also provides optional linear dynamic analysis capabilities.

These include:

- eigenvalue analysis;
- modal periods and mode shapes;
- modal participation assessment;
- response-spectrum analysis with the EN 1998-1 or the NTC 2008 design spectrum;
- directional response-spectrum combination;
- EC8 drift checks;
- linear time-history analysis using multiple records.

Dynamic analyses are optional and can be activated interactively during execution.

---

## Performance Assessment

Static and dynamic results can be assembled into a common performance summary.

The framework distinguishes between:

### Global deficiencies

Primarily represented by excessive storey-drift demand.

### Local deficiencies

Represented by inadequate member capacity or utilization ratios exceeding the prescribed limit.

This separation is used to determine whether a global intervention, a local intervention, or a combination of both is required.

---

# Retrofit Optimization

The retrofit module evaluates complete retrofit strategies rather than optimizing shear walls and concrete jacketing independently. A candidate strategy is a shear-wall layout (bays, storeys, thickness) together with the concrete jacketing that its remaining deficient members need, and it is judged by its total cost.

The optimization procedure follows the general sequence:

1. assess the original structure;
2. identify storey- and member-level deficiencies;
3. generate candidate shear-wall layouts;
4. analyse the structural response of each candidate;
5. identify remaining member deficiencies;
6. design concrete jacketing where required;
7. reanalyse the complete retrofitted structure;
8. evaluate constructability and detailing constraints;
9. estimate the total retrofit cost;
10. rank the complete retrofit alternatives.

## Shear-wall search methods

At the retrofit step the user chooses how wall layouts are proposed:

1. **Screening**: all layouts are ranked with a quick drift check, then the best N go through the complete evaluation (steps 4–9).
2. **Smart (Bayesian optimization)**: a Tree-structured Parzen Estimator (Optuna) proposes each new layout from the costs and feasibility of all complete strategies analysed so far. The budget is the number of complete analyses. Details in [docs/smart_search.md](docs/smart_search.md).

## RC Shear-Wall Optimization

Candidate shear-wall configurations can vary according to:

- wall location;
- number of wall segments;
- vertical extent;
- wall thickness;
- layout configuration.

The current framework supports a hybrid wall-layout search and evaluates alternative wall thicknesses.

The user sets the largest number of wall segments per layout (1 to 3, default 2). With three segments the number of layouts grows quickly (for an 8-storey, 5-bay frame from about 10,000 to about 206,000), so the smart search is then the practical choice.

To control computational cost, the user can specify the maximum number of screened shear-wall candidates (screening) or the number of complete analyses (smart search).

This allows both relatively fast engineering studies and larger research-oriented optimization runs.

## Concrete Jacketing

Concrete jacketing is applied to members that remain deficient after the selected shear-wall configuration is introduced.

The jacketing procedure considers variables including:

- jacket thickness;
- final section dimensions;
- longitudinal reinforcement;
- transverse reinforcement;
- stirrup spacing;
- reinforcement clear-spacing requirements;
- geometric limits on section enlargement.

The objective is to avoid mathematically feasible but physically impractical retrofit solutions.

If a member cannot satisfy the required verification and detailing constraints within the allowed jacketing limits, the solution is flagged rather than silently accepted.

## Global Retrofit Optimization

The optimization evaluates the **complete intervention cost** with possible shear walls and concrete jacketing candidates.

Feasible strategies must satisfy the prescribed structural and detailing constraints.

Among feasible alternatives, the framework prioritizes lower total retrofit cost.

When no fully feasible solution exists within the investigated design space, penalty terms are used to distinguish alternatives according to factors such as:

- drift exceedance;
- remaining member failures;
- constructability;
- jacketing/detailing limitations.

The optimization therefore acts as a **decision-support procedure**, rather than relying on a single unconstrained scalar performance score.

---

# Cost Model

The retrofit cost model is intended for **comparative preliminary assessment** rather than contractor-level cost estimation.

Cost components can include:

### Shear walls

- concrete;
- reinforcement;
- formwork;
- labour;
- indirect costs;
- foundation/connection allowances;
- constructability allowances;
- duration-related site overhead.

### Concrete jacketing

- additional concrete;
- reinforcement;
- formwork;
- labour;
- indirect costs;
- duration-related site overhead.

The user may use the default cost assumptions or provide project-specific unit costs before optimization.

This allows the same structural alternatives to be investigated under different regional or project-specific economic conditions.

---

---

# Examples

Each console example has the answers to all questions in a text file, so it runs without typing, and its reference results.

| Folder | Content |
|---|---|
| [help/example_frame.json](help/example_frame.json) | the example of ARCOPY Studio: 3 storeys × 2 bays, one existing wall, all analyses and the retrofit (project file) |
| [examples/F4-4B](examples/F4-4B) | four-storey, four-bay frame compared with SAP2000 before and after the retrofit (version 2.0.0) |
| [examples/loads_snow_pattern](examples/loads_snow_pattern) | four-storey, four-bay frame with a point load at a position, two live cases as pattern loading (Range Add) and roof snow (project file, version 2.0.0) |
| [examples/test_rc_portal](examples/test_rc_portal) | two-storey, two-bay portal with live load cases and load groups; the verification example (paper, Section 3) |
| [examples/six_frames](examples/six_frames) | the six frames of the paper (Section 4): existing frame, screening and Bayesian search |
| [examples/four_storey_frame](examples/four_storey_frame) | four-storey, five-bay frame of v1.2.0 |

```bash
python main.py help/example_frame.json
python main.py < examples/test_rc_portal/inputs.txt
python main.py < examples/six_frames/inputs/F4-5B_bayes.txt
python examples/six_frames/run_all.py
```

In Windows PowerShell use `Get-Content <file> | python main.py`. To run without figure windows set the Matplotlib backend first (`set MPLBACKEND=Agg` in cmd); `run_all.py` does it by itself.

# Verification

```bash
python tests/run_verification.py
```

compares framekit results with closed-form hand calculations (self-weight and seismic masses, N/V/M diagrams, wind loads, EN 1998-1 and NTC 2008 spectra, CQC, behaviour factor and confidence factor, lateral force method, cracked stiffness, gross-section option; 33 checks).

```bash
python tests/verify_test_rc_portal.py
```

runs the portal example and checks it against an independent direct-stiffness calculation written with NumPy (56 checks, about one minute).

```bash
python tests/verify_load_features.py
```

checks the point loads at a position (closed-form values, equilibrium, mass), the variable load Q as a Range Add against the enumeration of every load pattern, the snow with the ψ of the three codes, and the project file (43 checks). With ARCOPY 2.0.0 the three pass (33 of 33, 56 of 56 and 43 of 43).

```bash
python tests/verify_project_formats.py
```

runs the example `examples/loads_snow_pattern` from its JSON, YAML and Excel files and compares every CSV table of the three runs (10 checks, about one minute). They are equal, so the three ways to give a project (Studio, Excel sheets, a file written in code) give the same run.

**Comparison with SAP2000.** SAP2000 is commercial software of Computers and Structures, Inc.; it is not part of this repository. Two comparisons are here.

**Version 2.0.0, frame F4-4B** ([examples/F4-4B](examples/F4-4B), [docs/verification.md](docs/verification.md)): a 4-storey, 4-bay frame in SAP2000 v24.2.0 with the same geometry, member properties, loads, masses, spectrum and El Centro record, before and after the retrofit that ARCOPY Studio found (3 wall panels, 22 jacketed members). The static analyses, the modal analysis, the response spectrum and the linear time history agree to the rounding of SAP2000's exported tables (6 significant digits):

| | ARCOPY Studio | SAP2000 |
|---|---|---|
| T1 / T2 / T3, existing frame | 0.97144 / 0.35434 / 0.22400 s | the same, relative difference 6e-7 |
| Base shear, response spectrum (CQC, 5 %) | 558.766 kN | 558.766 kN |
| Roof peak, El Centro | 0.153019 m | 0.153019 m |
| T1 / T2 / T3, retrofitted frame | 0.21697 / 0.11433 / 0.05016 s | the same, relative difference 4e-6 |

This checks the analysis engine and the translation of the project into the model; it does not check the Eurocode formulas (those are checked by hand in the report). For F4-4B only the CSV tables exported by the authors' licensed copy are published, no SAP2000 model file.

**Version 1.3.0, portal and six frames** ([verification/sap2000](verification/sap2000)): the SAP2000 models are built by script from the ARCOPY data; about 238,000 static results are equal to the last digit printed by SAP2000, periods agree within 0.001 % and response-spectrum results within 0.01 %. This comparison was made with ARCOPY 1.3.0 and has not been repeated with 2.0.0; the examples that it uses give the same periods, masses and drifts with 2.0.0 (see the [CHANGELOG](CHANGELOG.md)). The models of this comparison (`.sdb`) are in the folder, published with version 1.3.0.

To repeat the SAP2000 side of either comparison you need your own SAP2000 licence.

---

# Outputs

Depending on the selected analyses, the program writes to the run folder the tables of every step (CSV and Excel), the figures, the Word reports (`report/retrofit_report.docx`, `report/retrofit_selection_explained.docx`) and, in batch mode and in Studio, `results.json`. Every file is described in [Output files](docs/outputs.md).

# Repository structure

```text
main.py                       the program: console, project file, batch mode, server
ARCOPY Studio.html            the web page
frame_app/framekit/           modelling, analysis, Eurocode checks, retrofit search, reporting, server
records/                      ground-motion records for time-history analysis
help/                         the example project of Studio
examples/                     F4-4B, test_rc_portal, six_frames, four_storey_frame: inputs and reference results
tests/                        verification against hand calculations and of the portal example
verification/sap2000/         comparison with SAP2000 of version 1.3.0: scripts, models, result tables, statistics
docs/                         documentation
```

---

# License

ARCOPY is released under the **MIT License** (see [LICENSE](LICENSE)).

The user manual and the documentation are released under the Creative Commons Attribution 4.0 International licence (CC BY 4.0).

The logos of Politecnico di Torino and of the ARTISTE Research Group are trademarks of their owners and are not covered by these licences.

ARCOPY uses [OpenSeesPy](https://openseespydoc.readthedocs.io/), which is not included in this repository: it is installed separately with `pip` and has its own licence. OpenSees and OpenSeesPy are free for education, research and non-profit use (OpenSeesPy: "research, education, and internal use"); commercial redistribution, including a service that runs `import openseespy`, needs a licence from their authors. See [Licences](docs/release.md#licences).

See also [Disclaimer](Disclaimer) and [Scope and Limitations](Scope%20and%20Limitations).

# Citation

If you use ARCOPY in research or professional work, please cite the software release (see [CITATION.cff](CITATION.cff) and [Citation](Citation)):

> Hajiha, A., Marano, G. C., Bertagnoli, G., Sardone, L., Datta, G. (2026). ARCOPY: seismic assessment and cost-based retrofit optimization of RC frames with OpenSeesPy. ARTISTE Research Group, Politecnico di Torino. Zenodo. https://doi.org/10.5281/zenodo.22812753

This DOI covers all versions and resolves to the latest release. Each release also has its own DOI on Zenodo (v2.0.0: the DOI that Zenodo gives when it is published; v1.3.0: https://doi.org/10.5281/zenodo.24494048; v1.2.0: https://doi.org/10.5281/zenodo.23686655; v1.0.0: https://doi.org/10.5281/zenodo.22812754). To make a result reproducible, cite the DOI of the version you used.

# Authors

Arman Hajiha and Giuseppe Carlo Marano, with Gabriele Bertagnoli (supervision), Laura Sardone and Gaurav Datta (research group) – ARTISTE Research Group, Department of Structural, Building and Geotechnical Engineering (DISEG), Politecnico di Torino.

Questions and bug reports: please open an issue on GitHub ([CONTRIBUTING.md](CONTRIBUTING.md)).
