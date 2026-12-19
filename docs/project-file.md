# The project file

A project file holds every input of one ARCOPY run, and no results. ARCOPY reads it at the start of a run; the web
page writes it and reads it. This page explains how the file is organised. Every single input, with its unit,
default, limits and clause, is in the [project file reference](project-file-reference.md).

## Formats

The current format is **format 3**. A file of format 3 starts with `"arcopy_project_file": 3`. The same content can
be written in three forms:

| Form | Extensions | Written by |
|---|---|---|
| JSON | `.json` | the web page (**Download**), or by hand |
| YAML | `.yaml`, `.yml` | ARCOPY (the project as run), the web page (**Copy as YAML**), or by hand |
| Excel | `.xlsx`, `.xlsm` | ARCOPY (the project as run), or the ready-made `help/example_frame.xlsx`; fill it in Excel |

Every run folder holds the project as it was run: `project_<run name>.yaml` and `project_<run name>.xlsx`. You can
edit either of them and run it again, with its path: `python main.py example_frame/project_example_frame.xlsx`
(the new run takes the name of the file).

**Ready-made files to start from.** `help/example_frame.json`, `.yaml` and `.xlsx` are the same project (the example frame of
Studio), and so are `examples/loads_snow_pattern/project.json`, `.yaml` and `.xlsx`. To give your own project in Excel, copy
`help/example_frame.xlsx`, change the cells, and run `python main.py my_project.xlsx`. The three ways to give a project
(the web page, Excel sheets, a file written in code) give the same run: `tests/verify_project_formats.py` checks it.

In the Excel form each part of the file is a sheet (Design data, Geometry, Materials, Existing walls, Section library,
Sections, Loads, Load cases, Load groups, User combinations, Analysis, Retrofit, Figures), with the words of the web
page: Design data holds the name, the seismic code and the code of the load combinations with its tables (ψ, γ and,
for ASCE 7, the combinations), Load cases says what each load case is (G1, G2 or Q with its category), Geometry the interstorey heights (Interstorey height (m)) and the spans
(Span (m)), Materials says *Existing building or new*. The settings sheets have the columns Parameter, Value and Note:
change the Value column. In the sheet Sections the grey columns Section used, Type (RECT) and Dimension (b × h, mm)
are worked out by Excel from the sheet Section library. The sheets Nodes and elements and Frame drawing data are
information only. When the file has a mistake, ARCOPY gives the cell. Excel files of earlier versions (with the sheet
Project and the columns Height (m), Length (m), Existing or new) are still read.

Project files of earlier versions of ARCOPY (formats 1 and 2) are still read. The check against the schema
(below) is made on format 3.

## The parts of the file

| Part | What it holds | Step of the web page |
|---|---|---|
| [`arcopy_project_file`](project-file-reference.md#arcopy_project_file) | The format: `3`. | — |
| [`project`](project-file-reference.md#project) | Name (information) and structure type (`rc`). | Design data |
| [`geometry`](project-file-reference.md#geometry) | Interstorey heights from the ground up, spans from the left. Bases are fixed. | Geometry |
| [`existing_walls`](project-file-reference.md#existing_walls) | Existing RC wall panels (storey, bay), their thickness and concrete, and their bars (vertical and horizontal: diameter and spacing; curtains 1 to 4; ties across the thickness: number per m² and diameter; cover, steel) for the checks of the walls. | Walls |
| [`sections`](project-file-reference.md#sections) | The section library, the default beam and column sections, the members with another section. | Sections |
| [`materials`](project-file-reference.md#materials) | Concretes and steels by name, the default ones, the section stiffness. | Materials |
| [`code_basis`](project-file-reference.md#code_basis) | New building (EN1998-1) or existing building (EN1998-3, with the knowledge level). | Design data |
| [`combination_basis`](project-file-reference.md#combination_basis) | The code of the load combinations (EN 1990, NTC 2018 or ASCE 7-22) and the values of its tables that you changed. | Design data |
| [`loads`](project-file-reference.md#loads) | The load cases, each a list of loads. | Loads |
| [`load_cases`](project-file-reference.md#load_cases) | What each load case is: G1, G2 or Q with its category, its value and a description. | Loads |
| [`load_groups`](project-file-reference.md#load_groups) | Groups of load cases (Linear Add, Range Add, Envelope). | Loads |
| [`user_combinations`](project-file-reference.md#user_combinations) | Your own combinations, added to the automatic ones. | Loads |
| [`analysis`](project-file-reference.md#analysis) | EC2 checks, modal analysis, response spectrum, time history, performance summary. | Analysis |
| [`retrofit`](project-file-reference.md#retrofit) | The retrofit search: method, walls, jackets, seismic action, unit costs, report. | Retrofit |
| [`figures`](project-file-reference.md#figures) | Which figures are shown on screen during a console run (all figures are saved anyway). | — |

Every part may be missing (see [Missing values](#missing-values-and-defaults)).

## An example

These parts come from `help/example_frame.json`, the example of the folder.

The geometry and the existing walls (one panel in the ground storey, bay 2), with their bars: vertical bars Ø10 every
250 mm along the wall (x), horizontal bars Ø8 every 250 mm up the wall (z), straight with no hooks, two curtains, ties
Ø6 across the thickness, 4 per m², cover 25 mm, steel OLD_S. Without `vertical_bar_mm` … the bars are not known: the
walls still work as braces, and ARCOPY does not check them. Without `ties_per_m2` and `tie_bar_mm` (files written before
the ties), ARCOPY takes 4 per m² and Ø6.

```json
{
  "geometry": {
    "storey_heights_m": [4.5, 3.2, 3.2],
    "bay_lengths_m": [6, 4.5]
  },
  "existing_walls": {
    "thickness_mm": 200,
    "concrete": "WALL_C",
    "vertical_bar_mm": 10, "vertical_spacing_mm": 250,
    "horizontal_bar_mm": 8, "horizontal_spacing_mm": 250,
    "curtains": 2, "ties_per_m2": 4, "tie_bar_mm": 6, "cover_mm": 25, "steel": "OLD_S",
    "panels": [{"storey": 1, "bay": 2}]
  }
}
```

The bars are checked by the code of the load combinations of Design data (`combination_basis.code`): EN1990 or no
code: EN 1992-1-1 9.6 and EN 1998-1; NTC2018: NTC 2018 7.4.6.2.4 with EN 1992-1-1 9.6 and the Italian National Annex
(ρv ≥ 0.4 %); ASCE7-22: ACI 318-19 11.6, 11.7 and 18.10. The results are in [`wall_checks.xlsx`](outputs.md#wall_checksxlsx).

A material is used by its name. Existing materials are mean values from tests (EN 1998-3); new materials are
those of the retrofit:

```json
{
  "materials": {
    "default_concrete": "FRAME_C",
    "default_steel": "FRAME_S",
    "concrete": [
      {"name": "FRAME_C", "kind": "existing", "fck_MPa": 25, "E_MPa": 30000, "density_kg_m3": 2500,
       "gamma_c": 1.5, "alpha_cc": 0.85, "note": "concrete of the frame"},
      {"name": "JACKET_C30", "kind": "new", "fck_MPa": 30, "E_MPa": 33000, "density_kg_m3": 2500,
       "gamma_c": 1.5, "alpha_cc": 0.85, "note": "C30/37 for jackets and new walls"}
    ],
    "steel": [
      {"name": "FRAME_S", "kind": "existing", "grade": "FeB44k", "fyk_MPa": 450, "Es_MPa": 200000,
       "gamma_s": 1.15, "note": "bars of the frame"}
    ]
  }
}
```

(The example has two more concretes, ROOF_C and WALL_C, and two more steels, OLD_S and JACKET_S.)

Members with another section are given by position. Here the ground-storey columns use `C5`, the inner columns of
storeys 2 and 3 use `C4`, and the roof beams use `ROOF_BEAM`:

```json
{
  "sections": {
    "default_beam": "B4",
    "default_column": "C3",
    "members": [
      {"member": "column", "storeys": 1, "lines": "all", "section": "C5"},
      {"member": "column", "storeys": "2-3", "lines": 2, "section": "C4"},
      {"member": "beam", "floors": 3, "bays": "all", "section": "ROOF_BEAM"}
    ]
  }
}
```

(The sections themselves, B4, C3, C4, C5 and ROOF_BEAM, are in `sections.library`.)

A load case is a list of loads, each with its direction and its size. The permanent load G on the beams, 25 kN/m
down on the floors 1 and 2 and 18 kN/m down on the roof:

```json
{
  "loads": {
    "G": [
      {"type": "uniform", "direction": "Z-", "value": 25, "applied_to": "beams", "floors": "1-2", "bays": "all"},
      {"type": "uniform", "direction": "Z-", "value": 18, "applied_to": "beams", "floors": 3, "bays": "all"}
    ]
  }
}
```

A point load on beams or columns gives its position along the member, as a percentage of the span: from the left end
of a beam, from the bottom of a column (0 to 100, 50 = midspan). A point load on nodes has no position:

```json
{
  "loads": {
    "G": [
      {"type": "point", "direction": "Z-", "value": 40, "applied_to": "beams", "floors": 2, "bays": 2, "position": 30}
    ]
  }
}
```

The snow on the roof is the load case `SNOW`: a uniform load on the roof beams, a variable load of its own. With
`combination_basis` it is snow of the category `snow_low` (altitude up to 1000 m) unless `load_cases.SNOW.category` says
`snow_high` or `snow_nordic`; its ψ0, ψ1 and ψ2 are those of the chosen code.

The code of the load combinations and what each load case is. Only the values that differ from the code are
written; here the example uses EN 1990 as the code gives it:

```json
{
  "combination_basis": {"code": "EN1990"},
  "load_cases": {
    "G": {"kind": "G2", "value": 25, "direction": "Z-", "description": "floors and roof: slab and finishes"},
    "Q": {"kind": "Q", "category": "A", "value": 10, "direction": "Z-", "description": "residential floors and roof"}
  }
}
```

A changed value is written in its table: `"psi": {"B": [0.7, 0.5, 0.4]}` (ψ0, ψ1, ψ2 of category B),
`"gamma": {"STR": {"G2": [0, 1.35]}}` (favourable, unfavourable). With ASCE 7-22 the combinations themselves are
a table: `"asce": {"combinations": [{"id": "2a", "label": "…", "D": 1.2, "L": 1.6, "Lr": 0.5}, …]}`.

## The load combinations

With `combination_basis`, ARCOPY makes the combinations from the tables of the chosen code:

- **EN 1990 and NTC 2018**: the set STR (EN 1990 Table A1.2(B)) or A1 (NTC 2018 Tab. 2.6.I) and expression 6.10.
  Each variable action leads in turn, the others take ψ0. All Q cases of one category are one action; W+ and W−
  are the two directions of one wind action. With wind there are also the combinations with the wind leading and G
  favourable (`ULS_W+_leading_Gfav`), and the characteristic and frequent SLS with each action leading.
  `SLS_quasi_perm` (G + Σ ψ2 Q) is the gravity part of the seismic combination and gives the seismic mass.
- **ASCE 7-22**: the strength combinations of §2.3.1 (`ULS_ASCE_<id>`) and the allowable-stress combinations of
  §2.4.1 as service combinations (`SLS_ASCE_<id>`). D is the self-weight with G1 and G2; L the live loads (categories
  A to G, I, K), Lr the roof (H), S the snow. The seismic part stays EC8, with ψ2 of the table; the member checks stay
  Eurocode 2.
- **Live loads as pattern loading.** With two or more live load cases (variable loads that are not snow or wind), the
  variable load Q is the Range Add of these cases (the group `Q_LIVE`): each case counts only where it makes a result larger,
  so Q is a combination of its own, as in SAP2000. The seismic mass takes all the live cases together with ψ2 of their
  category (the Linear Add group `Q_LIVE_SEISM`). The groups are made by ARCOPY when the file defines no groups; to add the live
  cases together instead, write `"load_groups": {"automatic": false}`.
- **Snow** is an action of its own, with the ψ of its category in the chosen code: it leads in `ULS_S_leading`, takes ψ0
  when another action leads, and ψ2 in the seismic mass. Its label in the names is S.
- The names: with one variable action ARCOPY keeps the names of the earlier versions (`ULS_Q_leading_W+`,
  `ULS_W+_leading`, `SLS_char_W+`, `SLS_frequent_W+`, `SLS_quasi_perm`); with several, the category is in the name
  (`ULS_Q_B_leading_W+`).

With `combination_basis` the load groups are optional (for pattern loading or an envelope) and the groups used as Q
and in the seismic mass hold variable loads only; the seismic mass takes each variable load with ψ2 of its category
(EN 1998-1 3.17), so `analysis.modal.psi_live_load_mass` and `load_groups.psi_seismic_mass` are not used. In the
Excel file, changing the code in Design data makes ARCOPY use the values of the new code (its tables are written in
the next project file).

Without `combination_basis` (files of earlier versions), ARCOPY uses its fixed Eurocode set as before: γG 1.35,
γQ 1.5, ψ 0.7 / 0.5 / 0.3 for Q, 0.6 / 0.2 / 0 for the wind.

The values of NTC 2018 and EN 1990 are those of the official tables. The values of ASCE 7-22 come from the
combinations as published by ICC; check them against your copy of the standard. Categories I and K of NTC 2018
have no ψ in the code ("case by case"): give their ψ in Design data before using them.

## Rules to know

**Units.** Frame lengths in m, sections and bars in mm, forces in kN, distributed loads in kN/m, stresses in MPa,
masses in kg. The name of an input often ends with its unit (`b_mm`, `fck_MPa`, `dt_s`).

**Numbering.** Storeys are counted from the ground storey (1). Floors are counted from the base (0 = base,
1 = first floor). Bays and column lines are counted from the left (1). The web page draws the node and member
numbers that ARCOPY uses.

**Positions.** Where an input takes positions (floors, bays, storeys, column lines), you can write `all`, one
number, a range `1-3` (or `1:3`), a list `1, 3`, or a JSON list `[1, 3]`. In a load, a missing position means
all.

**Directions of the loads.** Each load gives its direction and its size (the value, or w1 and w2, 0 or more):
`Z-` down, `Z+` up, `X+` to the right, `X-` to the left, on the axes of ARCOPY (x along the frame to the right, z
up). The same in `load_cases` (`value` and `direction`), in the sheets Loads and Load cases of the Excel file (a
drop-down) and in the console. Files written before 14 December 2026 give `vertical` (a signed value, positive up) or
`horizontal` (positive to the right), or no direction (vertical); ARCOPY and the page still read them and write
the new form. Only a triangular load that changes side along its member (w1 and w2 of opposite signs) keeps the old
form, which one direction cannot hold.

**Names.**

- Concretes and steels have a name; sections, walls and jackets use them by name. An empty name means the default
  concrete or steel. Names must be all different.
- Sections are named in `sections.library`. A name that is not in the library is taken from the built-in sections
  B1 to B10 (beams) and C1 to C10 (columns).
- Load cases are named by you: G (permanent), Q (variable), W+ and W− (wind from the left and from the right), and
  any live load case. `SW` is not allowed: ARCOPY computes the self-weight itself. In `load_cases` each case is
  G1, G2 or Q; a case that is not there is G2 if it is called G, wind if it is W+ or W−, and Q of category A
  otherwise. The category of a Q case must be a row of the ψ table of the code.
- The name of a user combination starts with `ULS_` or `SLS_`.

**Yes/no values** are `true` or `false` in JSON and YAML, and yes or no in Excel.

**Tolerant reading.** A number may be written with a comma (`4,5`). Yes/no may be written as words. Allowed values
may be written in any case. An empty value counts as missing.

## Missing values and defaults

Every part of the file may be missing. What happens then depends on how ARCOPY runs:

| Run | A missing value with a default | A missing value without a default |
|---|---|---|
| Console or Spyder | ARCOPY asks it, and offers the default | ARCOPY asks it |
| Batch mode | the default is used and listed at the start of the run | the run stops before any calculation, with the list of all such values (exit code 3) |
| Server | as batch mode | the project is answered at once as incomplete, with the list |

The web page shows the default of an empty field as "not given: …". The defaults are those of
[`project_schema.json`](../frame_app/framekit/project_schema.json), listed in the
[reference](project-file-reference.md). A value is needed only when the run needs it: for example, the records of
a time history are needed only when the time history is on.

## How ARCOPY checks the file

At the start of every run, before any calculation, ARCOPY:

1. checks every value of the file against `project_schema.json` and lists **all** the problems at once, each with
   its place (`analysis > modal > modes`, or the cell of an Excel file);
2. shows a name that it does not know (for example a misspelled key) as a warning, and goes on (in
   `retrofit.unit_costs` an unknown name stops the run, so that a cost is never silently ignored);
3. makes the checks that need the whole file: names that must exist, positions inside the frame, the cover against
   the section size, the record files of the time history.

A file with a problem is refused before any calculation, with the list of the problems. In batch mode the exit code
is 2. The web page makes the same check (step 1 and 2) with the same messages before it writes the file.

## Record files of the time history

A time history uses one or more accelerograms, listed in `analysis.time_history.records`:

```json
{
  "analysis": {
    "time_history": {
      "run": true,
      "records": [{"file": "records/elcentro.txt", "dt_s": 0.02, "scale_factor": 1.0, "unit": "g"}]
    }
  }
}
```

- **The file** holds only numbers: one value per line, or values separated by spaces or commas, the same number on
  every line. No header line (a line that starts with `#` is skipped). `dt_s` is the time step of the record; `unit`
  is `g` or `m/s2`.
- **Where ARCOPY looks for it:** the path as written (an absolute path works everywhere), then the folder of the
  project file, then the folder of ARCOPY (the folder of `main.py`). The simplest choice is to keep the record next to
  the project file and write only its name.
- **The records that come with ARCOPY** are in the folder `records` of the program: `records/elcentro.txt`, the El
  Centro record of the earlier ARCOPY versions (in g, `dt_s` 0.02). `records/records.json` gives the time step and
  unit of each one. A project file anywhere can name them as `records/elcentro.txt`.
- ARCOPY reads every record at the start of the run: a record that cannot be read stops the run before any
  calculation.
- With the server, the page sends the record files with the project (step Run).

See also [Troubleshooting](troubleshooting.md#record-files-of-the-time-history).
