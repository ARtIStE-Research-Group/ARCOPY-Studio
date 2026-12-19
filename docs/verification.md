# What the checks prove

The automatic checks of ARCOPY Studio, named A to AM, are kept in the development copy (the folders `checks/`, `web/`
and `tools/`), which is not part of this repository. This page says, in plain words, what they show and what they do
not show. The comparison with SAP2000 is different: its files are in this repository (`examples/F4-4B/`) and it is
described in [Checked against SAP2000](#checked-against-sap2000) below.

## Run the checks

In the development copy, from the folder that holds `ARCOPY Studio` and `checks`:

```
python checks/run_all.py
python checks/run_all.py --quick
```

All the checks take about 8 minutes. `--quick` leaves out the long ones (the example runs M, V, W and X, the
server AA and AB, the result pages AC) and takes about 2 minutes. The last line says `ALL CHECKS PASS`, or which
checks failed.

They need, besides ARCOPY's packages: the Python packages `jsonschema` and `httpx`, and Node.js with Playwright and
Chromium for the checks made in a browser.

## What the checks show

### The list of the inputs and the check of the project file

Every input of ARCOPY is written once in `project_schema.json`, with its unit, limits, default and clause. The
checks show that this list and the program agree:

- the list is a valid JSON Schema, and every example and test file passes it (A, B);
- 99 broken copies of the example are caught (C), and incomplete files are accepted, because ARCOPY asks for what
  is missing (D);
- ARCOPY's check finds no error in any test file, in YAML, JSON or Excel (E), and gives errors or warnings for the
  broken copies (F);
- on 269 variants, the check never refuses a file that ARCOPY's reader accepts (G), and ARCOPY opens every test
  file (H);
- every limit and list of allowed values of the reader is the same in the list (I), and every input that `main.py`
  reads is in the list, and nothing else (J);
- every default of the list (89 of them) is the value that ARCOPY really uses when the input is left out, and the
  console questions offer the same value (Y).

### The quick check of the web page against OpenSees

The web page has its own small elastic solver for the quick check. The checks compare it with the OpenSees model
that ARCOPY builds:

- on the example, every member end force agrees with OpenSees to 12 digits (K);
- on a project with every load type (point and triangular loads, horizontal loads, live load cases, load groups),
  the member end forces and the reactions agree with OpenSees to 10 digits, the floor masses with ARCOPY's to
  9 digits, and the first three periods with ARCOPY's to 6 digits (Q).

### ARCOPY against its reference results

- The example runs from the beginning to the end of the retrofit with no question, and every number of every table
  is equal to the stored reference results (relative tolerance 10⁻¹²) (M). The same holds in batch mode (V).
- Changes made on purpose since the reference (a renamed label, a corrected table) are listed in
  `checks/compare_runs.py`, so that they are visible.

### The web page against ARCOPY

- The page writes exactly the example project file, and that file passes the check (L).
- The page opens every step and view with no error (N). Every input of the steps Analysis and Retrofit (79) and of
  the loads, groups and combinations (19) has a field (O, S).
- Project files opened in the page and downloaded again keep every value (P). Load groups and user combinations
  follow ARCOPY's rules, and ARCOPY reads the downloaded file with the same groups (R).
- The page's check of the project file gives the same errors and warnings as ARCOPY's, word for word, on 447 files
  and variants (T). A wrong value typed in the page blocks the download with ARCOPY's message (U).

### Batch mode, results and the server

- On 10 different paths through a run (retrofit on or off, smart or screening search, time history, NTC 2008,
  defaults…), the inputs read by the run are exactly those checked before it starts, nothing is asked, and the
  progress file is in order; a run continued with `--resume` reuses its 12 steps (X).
- In `results.json`, every cell of every table, every key number, figure, document and project file is read again
  with other readers and found equal (W).
- `run_project` reports progress, refuses wrong or empty files, stops at a time limit or when cancelled, and leaves a
  saved run untouched (Z).
- The server answers wrong and incomplete files at once, runs one project at a time, serves only the files of its
  run folders, and survives a stop during a run (AA). The page served by it runs a project and shows its results
  (AB).
- On the result pages, each number shown (about 31,700 on two runs) is its cell of `results.json`, each point, bar
  and line of the charts is its value, and each member colour agrees with η and ARCOPY's verdict (AC).

### The documentation

The reference of the project file is the one made from the schema; every link of the documentation leads to a file
that exists; `CITATION.cff` and `.zenodo.json` agree; every command shown uses options that `main.py` accepts (AE).

### The records of the time history

The El Centro record that comes with ARCOPY is the record of the earlier versions, and the example uses it. In the
page, the line under each record (number of values, duration, peak and its time) is what ARCOPY's own reader reads, for
17 files of different forms; for 8 files that ARCOPY refuses, the page says so (AH).

### The story of the page

The numbers of the opening story are the cells of the example run; each member's colour is its η band before and
after the retrofit; one gesture moves one scene; at 10 screen sizes nothing overlaps or leaves the screen (AI).

### The member table, the wind per storey and the step ring

The table of every member shows, for each member, the number, place, length, section, size and materials that ARCOPY
reads from the project file; sections changed in the table are read by ARCOPY exactly as chosen. The wind table gives,
in ARCOPY, the same loads as ARCOPY's own wind builder (windward and leeward exterior columns, W− mirrored or its
own), and its triangular profile is ARCOPY's. On the ring of the ten steps the numbers are ARCOPY's reading of the
example, every cover sits at its angle and depth, the arrows point to the next step, one gesture or one button turns
one step, a step brought forward is below the mark with the rest blurred and its explanation; at 10 screen sizes
nothing overlaps or leaves the screen (AJ).

### One page from the project to the results

`Start ARCOPY Studio.bat` is read, not run (the checks run on Linux): it looks for the environment `arcopy` in the
usual places, uses conda's own activation, starts `main.py --server` from its folder, and when the environment is
missing prints the install commands of the README. A second start while ARCOPY Studio runs opens it and ends without
an error; a port used by another program gives a message with `--port`. The page opened from the disk says that it
cannot run ARCOPY and how to start ARCOPY Studio, sees it start and stop, and Continue carries the project exactly as
Download writes it, with the record file chosen in the page; ARCOPY Studio asks first, then shows the step Run with the
same project and its record ready; a reload, the same project, Keep, a broken link and the page in a frame behave as
described (AK). A run started in the page opens its result pages by itself when it ends (AB, and AD online).
What is not checked here: the launcher running on a real Windows computer (try it once with a double-click).

### A new Studio starts from zero

A browser that never saw ARCOPY Studio shows the story first and then All steps (the ring of the ten steps); every later start opens on the ring, with a new empty project (1 storey of 3.0 m, 1 bay
of 5.0 m, no wall, no load, the materials to start with and the built-in sections); the example frame (3 storeys, 2 bays,
one wall) and the frame checked with SAP2000 are loaded only when asked for with **New frame…**. Every start from
`Start ARCOPY Studio.bat` opens a new empty project and keeps the last project (Restore brings it back exactly); a project
that is the example or the empty starting frame, left as it was, is not kept. Design data uses the whole page, and the
drawing comes in with Geometry. ARCOPY's checker accepts the empty project and ARCOPY runs it to the end. A reload keeps
the project, and a project saved by an older version does not come back. Two rules of ARCOPY that the page did not apply
(a record in the time history even when it is off, at most as many wall segments as bays) are now in the page too, tried
on files that ARCOPY refuses. A second start while ARCOPY Studio of another folder runs on the port says so. The checks
that need the example frame set `arcopy.start` to `example` in the browser storage before they open the page.

### Design data, the drawing and the sections

The page opens on All steps, the ring of the ten steps, with Design data at the front; Design data (the project's name, the
seismic code and the knowledge level with ARCOPY's confidence factors) is the first step, and ARCOPY's console asks the same first; a file written after a change of the knowledge level
is read by ARCOPY with that level and its CF. In the drawing every beam and column is drawn centred on its axis, the
axis of ARCOPY's model, with Storey and Bay names, and the X-Z axes stay at the bottom left when the frame is zoomed,
on a desk and on a phone, touching no text at rest. A section given to a member in the box that opens when it is
clicked, or in the member table, is the section ARCOPY reads; the Type and Dimension of every member are ARCOPY's.
ARCOPY's Excel project file has the same words (sheet Design data, Interstorey height, Span, Existing building or new);
Excel itself (LibreOffice) works out the Type and Dimension of each member in the sheet Sections, and ARCOPY reads
from the Excel file the same inputs as from the YAML file; Excel files of older versions are still read (AM).

### Load combinations of the codes and loads of every beam

The tables of the codes in ARCOPY are those of NTC 2018 (Tab. 2.5.I and 2.6.I) and EN 1990 (Tables A1.1 and A1.2), and
the combinations of ASCE 7-22 as published by ICC; the page shows the same values. With EN 1990 as the code gives it,
ARCOPY's nine combinations of the earlier versions come out the same (names, factors and loads), plus the six the code
asks for too; a project file of an earlier version keeps the earlier set. For NTC 2018 with changed values and two
categories, ASCE 7-22 and load groups, every factor and the seismic mass (ψ2 of each category) are those worked out by
hand. The page makes the same combinations and seismic mass as ARCOPY; a load defined and assigned in the page is the
load ARCOPY reads on each beam, with its kind and category; the Excel and YAML files are read as the JSON file; wrong
files are refused with a message that names the problem; the console asks the same (AN).

### Bars of the existing walls

The rules of the wall bars (spacing along the wall x and up the wall z, amounts, diameters, curtains, ties, cover,
thickness of the web) follow the code of the load combinations: EN 1992-1-1 9.6 with EN 1998-1, NTC 2018 7.4.6.2.4 with EN
1992-1-1 9.6 and its Italian National Annex (ρv ≥ 0.4 %), or ACI 318-19 11.6, 11.7 and 18.10; purpose-made cases give
the expected OK and NOT OK (ρv = 0.314 % passes with EN 1990 and fails with NTC 2018; one curtain fails; the DCH web
rules of EN 1998-1 5.5.3.4.5 only with DCH; the ties between the curtains: at least 9 per m² with NTC 2018 and 4 with
DCH, a note with EN 1992-1-1 9.6.4(2) and with ACI 318-19 when ρv > 1 %; the bars of 1 to 4 curtains must fit in the
thickness). The rules and formulas were reviewed by a separate agent against the code
texts (13 December 2026); the open points are under What the checks do not prove. The shear resistance of a panel (EN
1992-1-1 6.2.3 with the best strut angle for the ULS and 45° in the seismic combinations; NTC 2018 with VRcd × 0.4 in
the critical region; ACI 318-19 11.5.4 with αc from hw/lw) is the one worked out by hand. The page gives the same
rows and resistances as ARCOPY on 120 random cases (1 to 4 curtains, 0 to 12.5 ties per m²) and on the project files,
and the same concrete and bars of a panel, bar by bar, on the same cases. The bars and ties are read from JSON, YAML
and Excel, written back by a run, and refused when incomplete, too thick for the wall, with an unknown steel, more than
4 curtains or ties out of range; a file without bars still runs, and one with bars but no ties takes 4 per m², Ø6. The shear of a panel taken from its two braces balances the storey shear with the columns.
A run writes `wall_checks.xlsx` (with the sheet Quantities, its row All panels the sum of the panels), and the page
shows its cells (AO). The view Wall 3D of the example's panel gives the dimensions of the concrete (between the column
faces, up to the beam above), the vertical bars, the straight horizontal bars and the ties counted as worked out by
hand (the fewest bars that keep the spacing; the ties at most 1/√(ties per m²) apart), the bars at their cover in the
section, and the volume of concrete and the kilograms of bars and ties as by hand, at least ρv + ρh of the concrete,
with 1, 2 and 3 curtains and with 4 and 6 ties per m²; the run's sheet Quantities gives the same for that panel. The
vertical bars, horizontal bars and ties have one colour each (orange, blue, grey), the same in the form, the drawing,
the section and the legend (AO). The example's 21 result files are unchanged by
the bars (M).

### Directions of the loads

A load gives its direction, Z- (down), Z+ (up), X+ (right) or X- (left), and its size (14 December 2026). Rows of every
kind written by hand (uniform on beams and columns, point, triangular, and the rows of earlier files: vertical,
horizontal, no direction) give ARCOPY and the page the same signed loads of the frame; both refuse a negative size with
a direction and a direction that is not one. The 47 project files of the checks, almost all written before, are written
again by ARCOPY in YAML and Excel in the new form and read back with the same loads and load cases; the page opens them
with the same loads and writes the new form too. The console asks the direction and then the size. The page shows the
direction beside every value, and an earlier example opened in it is written again as the example is (AP). The
example's results do not change (M).

### Point loads on members, live loads as pattern loading and the roof snow

Added on 17 December 2026. `tests/verify_load_features.py` (43 checks, run with `python tests/verify_load_features.py`) checks
the engine of ARCOPY:

- a point load on a beam or a column at a position given as a percentage of the span: the end moments and the
  moment under the load of a beam between very stiff columns against the closed-form values (within 3 %), the sum
  of the reactions, the step of the shear diagram at the load, the section at the load that the diagrams add, the
  load at 0 % of the span, a horizontal load on a column, and the mass of the load that goes to the floors;
- the variable load Q of two or more live load cases as the Range Add group `Q_LIVE`: the envelope of the combination
  equals the envelope of the explicit enumeration of the 16 patterns of four live cases, and is larger than the sum of all the cases;
- the roof snow `SNOW`: its ψ0, ψ1 and ψ2 are those of the chosen code (EN 1990, NTC 2018, ASCE/SEI 7-22), it leads in
  `ULS_S_leading`, accompanies with ψ0 and enters the seismic mass with ψ2;
- the project file: the rows of a point load keep their position when the file is written and read back.

The errors of the position (none given, outside 0 to 100, on a node) are the same in the page and in ARCOPY. The page was compared with ARCOPY on a frame of three storeys with two live cases on the floors, the roof snow and a point load
at 30 % of a beam: the 23 combinations (names and factors, among them `Q_LIVE`, `Q_LIVE_SEISM` and `SLS_quasi_perm`) are the same, the
three periods are the same (0.9638, 0.3551 and 0.2222 s) and the storey drifts of a combination are the same to the digits
printed. On a one-bay fixed-end beam with 100 kN at 25 % of the span, the page gives the moments of the closed-form
solution within 0.5 % (the columns are not infinitely stiff) and the exact step of 100 kN in the shear diagram. A browser
test opens the page, adds the roof snow and a point load with its position, and reads the combinations and the diagrams.

The tests of 1.3.0 still pass: 33 of 33 (`run_verification.py`) and 56 of 56 (`verify_test_rc_portal.py`).


### The three forms of a project file (JSON, YAML, Excel)

Added on 18 December 2026. A project can be written as JSON, YAML or Excel sheets (or built in ARCOPY Studio, or given by the
questions of the console). `tests/verify_project_formats.py` (run with `python tests/verify_project_formats.py`, about one minute)
runs ARCOPY in batch mode on `examples/loads_snow_pattern/project.json`, `project.yaml` and `project.xlsx` and compares every CSV
table of the three runs byte by byte: they are equal. The example frame of `help/` was also run from `example_frame.json` and from
`example_frame.xlsx` (a complete run with the retrofit search): the CSV tables of the results, the Bayesian search, the retrofit
alternatives and the jacketed members are equal; only the column `Eval_Time_s` of `smart_search_history.csv` (the seconds of each
evaluation) differs. The project that a run writes (YAML and Excel) is read back by ARCOPY with the same result.

### Installation

When OpenSeesPy does not load, ARCOPY stops at the start with a message that says why and what to do (on
Windows, OpenSeesPy works only with Python 3.12), and the documentation gives the same commands (AG). Tested by hand
on Windows with Anaconda and Python 3.12 (December 2026): the example gave results identical to the reference run.

## What the checks do not prove

- **The Eurocode checks themselves.** The reference results are ARCOPY's own results, stored at one time. Check M
  shows that the results do not change by accident; it does not show that they are right. ARCOPY's Eurocode 2 and
  Eurocode 8 checks have not been compared here with hand calculations or with another program.
- **The model.** The checks do not judge the modelling choices: walls as two diagonal braces, the cracked
  stiffness factor, fixed bases, a plane frame, linear analyses. They show only that the page and ARCOPY use the
  same model.
- **The retrofit choice.** The search finds the cheapest feasible strategy among those it checks. The Bayesian
  search checks a limited number of strategies, so a cheaper one may exist. The costs are those of the unit costs
  of the project.
- **The walls: what is not checked yet.** For an existing building (EN 1998-3) the shear of a wall panel uses the
  formulas of EN 1992-1-1 6.2.3 with the strengths divided by CF, not the capacity of EN 1998-3 Annex A (A.3.3.1).
  Squat walls (αs < 2) and sliding shear of EN 1998-1 5.5.3.4.3-4 and NTC 2018 [7.4.16]-[7.4.22] are not checked; nor
  the boundary zones (ρv ≥ 0.5 % where εc > 0.2 %), the shear envelope of dual systems (EN 1998-1 5.4.2.4(8)), αc of
  ACI 318-19 11.5.4.4 under axial tension, φ = 0.60 of 21.2.4.1. The ACI 318-19 rules were reviewed on secondary
  sources. The rules of the design of new walls (bars, spacing) are information for an existing building.
- **Point loads inside a member.** The Eurocode 2 checks of a column use the forces at its ends: a point load at
  mid-height of a column is in the end forces, but the moment peak inside the column is not checked (the same holds for
  a uniform load on a column). The page draws the deformed shape of a member as a cubic curve, which is not exact inside a
  member that carries a point load, and its result pages give the results per load case; the groups (Range Add,
  Envelope) are results of ARCOPY.
- **Other browsers.** The browser checks run in Chromium (the engine of Chrome and Edge).

ARCOPY is a tool for engineers. The engineer remains responsible for the model, the inputs and the use of the
results.

## Checked against SAP2000

The checks above compare ARCOPY with itself and with OpenSees. A different program was used as well: the same frame
was built in SAP2000 v24.2.0 and the results were compared. The frame, **F4-4B**, has 4 storeys of 3.2 m and 4 bays
of 5.0 m (36 members); it is in `examples/F4-4B/` and Studio opens it with **New frame… → Load the 4×4 frame checked
with SAP2000**. The comparison was made with the engine of this release (the Studio code that became 2.0.0; its version string still read 1.3.0 at the time, and a package named 1.4.0 that was never published carried the same engine).

SAP2000 received exactly what ARCOPY used: geometry, the area and inertia of every member (inertia ×1.0 for the
static analyses and ×0.5 for the seismic ones), the loads and the 15 combinations, the joint masses of each floor, the
design spectrum (EN 1998-1, type 1, soil B, ag = 0.25 g, q = 1.5) and the El Centro record (dt 0.02 s, 1560 steps,
Rayleigh damping 5 % on modes 1 and 3). The retrofit is the one that Studio found (Bayesian search, 40 analyses, and the
screening search gave the same): 3 wall panels of 150 mm in storeys 1 to 3 and 22 jacketed members; the walls are
the two diagonal braces of ARCOPY's model.

| Analysis | Values compared | Largest difference |
|---|---|---|
| Existing frame, static (20 cases and combinations) | 25,260 (N, V, M, displacements, reactions) | N 5.0e-4 kN, V 5.0e-4 kN, M 5.0e-5 kNm, ux 5.0e-4 mm |
| Existing frame, modal | T1/T2/T3 = 0.97144 / 0.35434 / 0.22400 s | relative 6e-7; modal mass ratios equal; MAC 1.000000 |
| Existing frame, response spectrum (CQC, 5 %) | base shear 558.766 kN | 1.9e-7 relative; member forces within 4.9e-4 kN on 235 kN |
| Existing frame, linear time history | 1560 steps, 25 joints | roof peak 0.153019 m in both, history difference 5e-7 m; base shear peak 1089.905 kN, difference 5e-4 kN |
| Retrofitted frame, static (24 cases and combinations) | 30,456 | N 5.0e-4 kN, V 5.0e-4 kN, M 5.0e-5 kNm |
| Retrofitted frame, modal | T1/T2/T3 = 0.21697 / 0.11433 / 0.05016 s | relative 4e-6; MAC 1.000000 |
| Retrofitted frame, lateral force pattern E | storey displacements | 4.8e-4 mm on 9.83 mm |

The differences are the rounding of the tables that SAP2000 exports (6 significant digits). A small NumPy
direct-stiffness solver, fed only with the data written for SAP2000, gives the same numbers as OpenSees to 1e-11.

**What this shows and what it does not.** SAP2000 was given the section properties that ARCOPY computed, so the
comparison checks the analysis engine (OpenSees) and the translation of the project into the model; it does not check the
Eurocode 2 and 8 formulas, nor the computation of the section properties (checked by hand: jacketed sections within
4–10 % of the gross rectangle). The Eurocode shear check of the governing member was repeated by hand (VRd,c = 108.239 kN,
VRd,s = 106.002 kN, the same as Studio). One planar frame and one retrofit technique (walls and jackets) were
tested; nonlinear analysis, 3D models and other retrofit techniques are not covered. The shear resistance is taken as the larger of VRd,c and VRd,s
with θ = 45°, and the member check uses the stirrup spacing outside the critical zone: these are choices of the code of
ARCOPY, not errors.

**The retrofit works.** Members failing the Eurocode 2 check under the seismic combinations: 32 of 36 before, none
after (largest utilisation 2.923 before, 0.9998 after); EC8 damage-limitation drift utilisation 1.246 → 0.2316; first
period 0.971 s → 0.217 s; the walls carry about 93 % of the lateral force of storey 1; cost 42,774.43 EUR. A replay of the
retrofitted model and of the member assessment reproduces the stored results of the run exactly. The utilisation after
the retrofit stops at 0.9998, just under 1.

**SAP2000 and its licence.** SAP2000 is commercial software of Computers and Structures, Inc. (SAP2000 is a registered
trademark of that company). It is not part of ARCOPY and it is not distributed here. Only the CSV tables that the
authors' licensed copy exported are in the repository (`examples/F4-4B/f44_results/`); the SAP2000 model and work
files (`.sdb`, `.$2k`, `.OUT`, `.LOG` and the others) are not published, because they can hold licence data, and
`.gitignore` keeps them out. Repeating the SAP2000 side (`sap_build_f44.py`) needs your own licence and the SAP2000
programming interface; comparing the tables that are already here (`compare_f44.py`, `indep_check.py`) needs only
Python with NumPy, pandas and SciPy.
