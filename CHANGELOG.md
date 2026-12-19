# Changelog

All notable changes of ARCOPY. Versions 2.0.0 and later follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
the entries of 1.3.0 and earlier keep their original form.

## [Unreleased]

## [2.0.0] - 2026-12-19

This version adds **ARCOPY Studio**, the web page with ARCOPY behind it, and changes the engine: the load combinations
come from the code chosen in the design data, the project can be read from a file, and a run can be made without questions.
Upgrading from 1.3.0: the console asks the design data first, so the answer files written for 1.3.0 must be replaced by those of
this release (see *Changed*).

The number is 2.0.0, not 1.4.0, because the questions of the console and the default load combinations changed: answer files
and projects written for 1.3.0 do not give the same run. A package called 1.4.0 was prepared but never published; all its
changes are in 2.0.0. The project can be given in three ways, and each of them gives the same run: the web page ARCOPY Studio,
a project file (JSON, YAML or Excel sheets) or the questions of the console.

### Added
- **ARCOPY Studio**: the web page (`ARCOPY Studio.html`). Build the project in ten steps (Design data, Geometry, Materials,
  Sections, Walls, Loads, Analysis, Retrofit, Run, Results), see the frame drawn live with a quick elastic analysis,
  run ARCOPY and read the results (11 result pages) in the same page. Every input has a field with its unit, limits,
  help and Eurocode clause, and the page checks the project file with the same rules and messages as ARCOPY.
- **Batch mode** (`python main.py project.json --batch --out FOLDER`): nothing is asked, exit codes, progress messages and
  every result as data in `results.json`.
- The local server (`python main.py --server`, `Start ARCOPY Studio.bat` on Windows) and a Docker image
  (`docker-compose.yml`).
- **Project files** in JSON, YAML and Excel; every input is listed once in `frame_app/framekit/project_schema.json`
  and each file is checked against it at the start of a run. The Excel form has one sheet per part, drop-down lists and a
  note for every input; when a cell is wrong the message gives the sheet and the cell. Every run writes its project in the
  three forms (`project_<run name>.yaml` and `.xlsx`; the JSON is the one of ARCOPY Studio).
- **The same project in the three forms**: `examples/loads_snow_pattern` has `project.json`, `project.yaml` and `project.xlsx`,
  and `help/` has the example frame as `example_frame.json`, `.yaml` and `.xlsx` (fill the sheets in Excel, or write the
  JSON or YAML, or use ARCOPY Studio). `tests/verify_project_formats.py` runs the three forms of the first example and
  compares every CSV table.
- **Load combinations from a code** chosen in the design data: EN 1990, NTC 2018 or ASCE/SEI 7-22
  (`combination_basis.py`, `combination_codes.json`). Each load case is permanent (G1, G2) or variable (Q, with its
  category and the psi factors of the code); ULS and SLS combinations (characteristic, frequent, quasi-permanent, also
  with the favourable permanent load) are made from them. Load groups (Linear Add, Range Add, Envelope) are now optional:
  the console asks *Change the load groups?* when there are two or more live load cases.
- **Point loads on a beam or a column at a position along the span**, given as a percentage of the span from the left end of a
  beam (from the bottom of a column): a new field `position` in the project file (0 to 100), a question in the console
  (*member* or *node*, then the position) and a cell in the step Loads of the page. The load is applied on the member
  (OpenSees `beamPoint`), the N, V and M diagrams get a section and a step at the load, the load enters the seismic mass,
  and the page draws it at its place. Point loads on nodes stay as before. See `frame_app/framekit/point_loads.py`.
- **The variable load Q of two or more live load cases is a Range Add** (pattern loading): with a code and two or more live
  cases, ARCOPY makes the group `Q_LIVE` (Range Add; each case counts only where it makes a result larger) and uses it as Q,
  so Q is a combination of its own; the seismic mass takes all the live cases together with ψ2 (group `Q_LIVE_SEISM`, Linear
  Add). The result is the same as the envelope of all the load patterns. `load_groups.automatic: false` adds the live cases
  together instead; groups written in the file are kept.
- **Roof snow as a load case of its own**: the console asks the snow load on the roof (kN/m, 0 if none) and the page has
  **+ roof snow**. `SNOW` is a variable action with the snow category of the chosen code (altitude up to 1000 m, above
  1000 m, Nordic countries) and its ψ0, ψ1 and ψ2: it leads in `ULS_S_leading`, accompanies with ψ0, and enters the seismic
  mass with ψ2. The names of the combinations use S for the snow and Q for the other variable loads.
- `tests/verify_load_features.py`: 43 checks of the three features above. `tests/verify_project_formats.py`: the three forms of a
  project file give the same run.
- Interstorey heights: one value for all storeys or one per storey (a frame of equal heights is computed as before).
- Materials by name (existing concretes and steels, a new concrete and steel for the retrofit) and the section of every member
  by name, in the project file; EC2 checks of members jacketed with bars of another steel.
- Checks of the existing RC wall panels: their bars and the in-plane shear (`wall_checks.py`).
- A second Word report that explains why the retrofit was selected (`report/retrofit_selection_explained.docx`).
- The record El Centro (`records/elcentro.txt`) for the time history.
- `examples/F4-4B/`: a 4-storey, 4-bay frame whose results were compared with SAP2000 v24.2.0, before and after the
  retrofit (static analyses, modal analysis, response spectrum and linear time history agree to the rounding of the
  exported tables). The folder has the project file, the SAP2000 tables (CSV), the comparison, and the scripts. The page
  opens it with **New frame… → Load the 4×4 frame checked with SAP2000**. See `docs/verification.md`.
- `CITATION.cff` with the ORCIDs of the authors, `.zenodo.json`, `CONTRIBUTING.md`, `THIRD_PARTY_NOTICES.md`,
  `.gitattributes` (no line-ending conversion) and the documentation in `docs/`.

### Changed
- The repository is renamed from `OpenseesPy-concrete-2D-frame-optimizer-` to `ARCOPY-Studio`; GitHub redirects the old address, so old links and the DOIs keep working.
- **The console asks the design data first**: the seismic code (EN 1998-1 or EN 1998-3), the knowledge level, the code of
  the load combinations and its tables; then the model. Answer files written for 1.3.0 do not fit. The input files of the
  examples (`examples/test_rc_portal`, `examples/four_storey_frame`, `examples/six_frames`) were written again for the
  new questions, and `examples/six_frames/make_inputs.py` writes the new files. The answer *Change the load groups? y* keeps
  the groups CROWD, CROWD_SEISM and WIND of 1.3.0.
- **Two new questions in the console**: the snow on the roof (after the permanent loads; answer 0 for none) and, for a
  point load, whether it is on a member or on a node. The answer files of the examples have the extra answer.
- **Behaviour change**: a project with two or more live load cases and no load groups used to add the live cases together
  as separate actions; with a code it now takes Q as the Range Add of the live cases (pattern loading) and has more
  combinations. To get the old behaviour write `"load_groups": {"automatic": false}`.
- The page opens on All steps (the ring of the ten steps) with a new empty project (1 storey, 1 bay, no wall, no load), and so does every
  start from `Start ARCOPY Studio.bat`, which keeps the last project (**Restore it**). The examples (3×2 frame, 4×4 frame
  checked with SAP2000) are loaded only when asked for, with **New frame…**.
- The page needs no internet: js-yaml 4.1.0 and the IBM Plex fonts are inside `ARCOPY Studio.html`.
- Python 3.12 (`requirements.txt`, `environment.yml`): on Windows OpenSeesPy loads only in Python 3.12. The packages
  pyyaml, fastapi and uvicorn are added.
- `.gitignore`: the runs of ARCOPY Studio, the access keys of a server, and the SAP2000 work files.

### Checked
- `tests/run_verification.py`: 33 of 33 checks pass. `tests/verify_test_rc_portal.py`: 56 of 56 pass, with the answer file of this release (checked on Linux, Python 3.13, OpenSeesPy).
- `tests/verify_load_features.py`: 43 of 43 checks pass (point load at a position against closed-form values, Q as Range Add against
  the enumeration of the 16 load patterns of four live cases, the ψ of the snow in the three codes, the project file).
  The page and ARCOPY give the same 23 combinations, the same three periods and the same storey drifts on a frame with two live
  cases, roof snow and a point load; a one-bay beam with a point load at 25 % of the span gives the closed-form moments within 0.5 %.
- The results of 1.3.0 are reproduced by this version: the portal (periods 0.819299 s and 0.283436 s, floor masses); the periods
  and the drifts of the static combinations that both versions have for the six baseline frames of `examples/six_frames`;
  for `F4-5B_screen` the cost, drift and feasibility of the 21 strategies; for `F4-5B_bayes` the cost, drift and feasibility
  of the 37 strategies, the 97 trials of the search and the utilizations of the 20 jacketed members; for `examples/four_storey_frame` the cost, drift and feasibility of the 36 strategies
  and the 88 trials. In the four-storey example the utilization η of two jacketed columns differs in the third decimal
  (1.2119 in 1.3.0, 1.2102 now, before the retrofit; 0.7399 and 0.7393 after it); the cause was not traced.
  Version 2.0.0 has more combinations than 1.3.0 (the `_leading` and favourable-load ones of EN 1990).
- The comparison with SAP2000 of `verification/sap2000` (portal and six frames) was made with ARCOPY 1.3.0 and was not repeated
  with 2.0.0; the frame F4-4B of `examples/F4-4B` compares 2.0.0 with SAP2000 v24.2.0.

### Fixed
- The documentation said 10 result pages; there are 11.
- A project that needs no retrofit (for example the new empty project of ARCOPY Studio: no load, so the selected strategy
  costs 0 EUR) printed "Explained selection report not written: float division by zero". The second report is now skipped
  with a clear message, and the run ends as before.

## v1.3.0 – 2026-11-24

This is the version used in the paper "ARCOPY: seismic assessment and cost-based retrofit optimization of RC frames with OpenSeesPy" (verification against SAP2000 and six example frames).

Verification against SAP2000 (`verification/sap2000`, new)
- Scripts that build the SAP2000 models from the ARCOPY data through the SAP2000 API (no number typed by hand), the SAP2000 v24.2.0 models and result tables, the comparison scripts and the paired values with their statistics.
- Two-storey, two-bay portal: 9,282 static results equal to the last digit printed by SAP2000; with the same mass model, equal periods, MAC = 1.000000 and response-spectrum results within 0.002 %.
- Six frames with 4 to 8 storeys and 5 or 7 bays: 228,564 static results equal to the last printed digit; periods within 0.001 %; response-spectrum results within 0.007 % (values of at least 5 kN, kNm or mm).

Examples (`examples/`)
- `test_rc_portal` (new): the two-storey portal, with live load cases and load groups; `tests/verify_test_rc_portal.py` checks it against an independent direct-stiffness calculation (56 checks).
- `six_frames` (new): input files of the six frames (existing frame, screening, Bayesian search), a script that runs them, and the reference results.
- `four_storey_frame`: the input file answers the new questions; the results are those of v1.2.0.

Retrofit search (`main.py`, `frame_app/framekit/smart_search.py`)
- New question "Max wall segments per layout" (1 to 3, default 2), asked before the search method, for both methods. Three segments are needed by tall frames where two walls are not enough; the number of layouts grows quickly (for an 8-storey, 5-bay frame from about 10,000 to about 206,000), so with three segments the Bayesian search is the practical choice.
- Physics-guided first trials of the Bayesian search: with three segments, one more trial with full-height walls in the middle bay and its two neighbours, with the thinnest wall.
- Input files written for v1.2.0 need one more answer (an empty line keeps the default of 2) before the search method.

Seismic action and section stiffness
- NTC 2008 spectrum (`response_spectrum.py`, `ec8_seismic.py`): the response-spectrum input now starts with "Spectrum: 1) EN 1998-1  2) NTC 2008". For NTC 2008 the site parameters ag/g, F0 and Tc*, the ground type and the topographic category are asked; S = Ss·ST, TC = Cc·Tc*, TB = TC/3, TD = 4·ag/g + 1.6 (3.2.3.2.1), and the design spectrum is the elastic one with η = 1/q and Sd ≥ 0.2·ag (3.2.3.5). Used by the RSA, the lateral force method of the retrofit, the plots and the report. Enter keeps EN 1998-1 as before.
- Section stiffness option (`opensees_model.py`, `main.py`): after the material, "1) transformed section (concrete + bars, default)  2) gross concrete section b·h", to compare with programs that ignore the bars (e.g. SAP2000 by default). Enter keeps the transformed section.

Wind loads (`frame_app/framekit/loads.py`)
- New wind profile, now the default: **one distributed load per storey**, asked for every storey from the ground storey up; the value is applied as a uniform horizontal load on the exterior column of that storey. The previous triangular profile (0 at the base, value at the top) is still available as option 2.
- New **leeward part**: after defining W+ (or W-), the program asks whether to apply at the same time, on the exterior columns of the other side, the same storey loads multiplied by a coefficient, **in the same direction** as the windward load (suction on the leeward face). The leeward part belongs to the same load case, so it enters every combination with W+ (or W-).
- In the per-storey mode, W- can reuse the W+ storey loads and coefficient, mirrored.
- A table of the windward and leeward storey loads and the total horizontal force is printed for each case.

Load combinations (`frame_app/framekit/combinations.py`, `main.py`)
- After the automatic Eurocode combinations, the program asks whether to add combinations of your own: limit state (ULS or SLS), name, and a factor for each load case. A ULS combination is used everywhere the automatic ULS combinations are (EC2 checks, deformed shapes, retrofit search, report).

Live load cases and load groups (`loads.py`, `load_groups.py` and `superposition.py` new, `combinations.py`, `ec2_checks.py`, `diagrams.py`, `report_builder.py`, `retrofit_optimizer.py`, `main.py`)
- Live (imposed) load cases: for each case a name, a uniform load [kN/m] and the beams it loads, chosen by floor and bay (several load values per case are possible).
- Load groups as in SAP2000: Linear Add, Range Add and Envelope. Proposed by default: CROWD = Range Add (live cases), CROWD_SEISM = Linear Add (live cases), WIND = Envelope (W+; W-); the groups can also be defined by hand, also as groups of groups.
- Range Add and Envelope are combined at result level, as in SAP2000: every load case is analysed once and the results are superposed (Range Add: positive and negative parts of each case; Envelope: max / min of the members). Each group is one combination. Every response (end forces, N/V/M at the sections, storey drifts) has its own maximum and minimum; the EC2 checks use the largest |N|, |V|, |M| as for the other combinations, and the column N-M interaction is checked with both the most and the least compressive N.
- The Eurocode set keeps its 9 combinations, with Q = CROWD and W+, W- separate; the groups CROWD, CROWD_SEISM and WIND are added as combinations to look at their results (12 combinations in total, plus the seismic ones and your own).
- Seismic mass and seismic combination: SW + G + psi x CROWD_SEISM (all live cases), psi given by the user (default 0.3); used by the modal analysis, the response spectrum, the lateral force method of the retrofit and the report.
- Your own combinations accept factors on the groups.
- N/V/M diagrams of a Range Add / Envelope combination show both envelope curves, as in SAP2000: the maximum as a solid line and the minimum as a dashed line; the positive part of the maximum and the negative part of the minimum are filled (largest sagging and largest hogging). The table beside the frame gives, for every member, the maximum and the minimum at the start, at the end and along the member. (A single curve taking the larger value at each section was tried first: it jumped between maximum and minimum where they have similar size, and zigzagged in members where maximum = -minimum, e.g. the middle column of a symmetric frame under CROWD.)
- Without live load cases the program keeps the previous combinations (Q, W+, W-) exactly.
- Check on the example frame with 4 live cases: the maximum and minimum moments of every member equal those of the 16 explicit load patterns (difference < 1e-9 N m); the EC2 utilizations are equal or up to 0.02 higher (non-concurrent extremes, as in SAP2000); the complete run takes 3 min.

Sections along the members (`frame_app/framekit/member_sections.py`, new)
- The program asks the number of sections along each beam and along each column at which N, V and M are evaluated (both ends included; Enter keeps the built-in values: 41 for the checks and the report, 60-80 for the diagrams). The numbers apply to the diagrams, the EC2 and seismic checks, the retrofit evaluation and the report, and are kept when a run is resumed.

N/V/M diagrams (`frame_app/framekit/diagrams.py`)
- The values are no longer written on the diagrams, where they overlapped: the member IDs are written on the frame and a table beside the frame lists, for every member, the value at the start and at the end (start = bottom of columns, left end of beams) and, for M, the maximum and the minimum along the member (for a curved diagram, inside the span). The member with the largest value is highlighted. The IDs are the element IDs of the EC2 check tables. Columns and beams are in separate tables when the frame is large.
- `plot_structure_NVM(..., value_labels=True)` keeps the previous layout with the values on the diagrams.
- `report_builder.py`: the N/V/M envelopes of the report accept different section numbers for beams and columns.

Tests
- `tests/run_verification.py`: 33 checks against hand calculations (26 in v1.2.0; new: per-storey wind with leeward part, NTC 2008 spectrum, gross-section option).
- `tests/verify_test_rc_portal.py`: 56 checks of the portal example.

Other
- `redraw_nvm.py` (new): redraws the N/V/M diagrams of a saved run from its checkpoints.

## v1.2.0 – 2026-10-27

Licence
- The source code is now released under the MIT License (`LICENSE`). Manual and documentation: CC BY 4.0.
- Added `CITATION.cff`, `requirements.txt`, `environment.yml` and `.gitignore`.
- The code is now in the repository as plain files instead of a zip archive.

New
- Bayesian shear-wall search (`framekit/smart_search.py`): Tree-structured Parzen Estimator (Optuna, multivariate, seed 42) over wall bays, storeys, number of segments and thickness. Physics-guided first trials, 10 exploratory trials, then TPE. Drift, member utilization and complete feasibility (θ, jacketing limits) are handled as constraints. Analysed layouts are cached and do not use the budget; repeated proposals are replaced by a local refinement of the best strategy. The search stops at the budget or after max(20, budget/2) proposals with nothing new to analyse. Outputs: `smart_search_history.csv`, learning curve and search map.
- EC8 seismic action in the retrofit loop (`framekit/ec8_seismic.py`): EN 1998-1 (new design) or EN 1998-3 (existing building, knowledge level and confidence factor); lateral force method for every candidate, damage-limitation drift check, θ check, strong-column/weak-beam check.
- Concrete jacketing designed as built (`framekit/jacketing.py`): new cage and bars inside the jacket, EN 1992-1-1 clear-spacing check, minimum cage, stirrup spacing; iterative increase of thickness and steel until the member passes or a limit is reached.
- Step checkpoints (`framekit/checkpoint.py`): the workflow state is saved after each of the 12 steps; a run can be resumed or restarted from any step.
- Word + Excel retrofit report (`framekit/report_builder.py`) and common figure style (`framekit/plot_style.py`).
- Verification suite `tests/run_verification.py` (hand calculations).
- Example `examples/four_storey_frame` with the full input and reference results.

Changed
- Jacketing of each failed member starts at 75 mm thickness and 150 mm stirrup spacing (or the existing spacing, if smaller).
- Learning-curve plot: the cost axis shows every analysed trial (no points hidden above the axis).
- `main.py` checks that Optuna is installed before the smart search and offers the screening search otherwise.
- Checkpoints work when Spyder re-runs `main.py` in a console that still holds the variables of a previous run.
- The version number is printed at the start of each run.

Removed
- `install_framekit_retrofit_patch.py` and `install_utilization_map_report_patch.py` (their changes are part of the modules).

## Earlier releases

- Initial public release of the OpenSeesPy 2D RC frame optimizer (code archive `Marano- Hajiha - OpenseesPy 2D RC frame Optimizer code.zip`).

[Unreleased]: https://github.com/ARtIStE-Research-Group/ARCOPY-Studio/compare/v2.0.0...HEAD
[2.0.0]: https://github.com/ARtIStE-Research-Group/ARCOPY-Studio/releases/tag/v2.0.0
