# F4-4B: a 4-storey, 4-bay frame checked against SAP2000

A planar reinforced concrete frame, 4 storeys of 3.2 m and 4 bays of 5.0 m (36 members, `elasticBeamColumn`), whose
analysis results from ARCOPY Studio were compared with the same model built in SAP2000 v24.2.0, before and after the
retrofit that Studio found. The comparison is described in [`docs/verification.md`](../../docs/verification.md#checked-against-sap2000)
and in [`VERIFICATION_REPORT.md`](VERIFICATION_REPORT.md).

Open the frame in Studio with **New frame… → Load the 4×4 frame checked with SAP2000**, or **Open…** `F4-4B.json`.
Run it in the console with `python main.py examples/F4-4B/F4-4B.json --batch --out runs/F4-4B` (about 2 minutes). It
uses the El Centro record of `records/`.

## The frame

Beams 300×500 (4Ø16 top and bottom). Columns 350×350 (storeys 1 and 2) and 300×300 (storeys 3 and 4). Concrete fck = 20 MPa,
E = 28,000 MPa. Loads: G 25 kN/m (18 on the roof), Q 10 kN/m (5 on the roof), wind W+ and W−. Seismic action: EN 1998-1,
type 1 spectrum, soil B, ag = 0.25 g, q = 1.5. Time history: El Centro, dt = 0.02 s, 1560 steps, Rayleigh damping 5 % on
modes 1 and 3. The retrofit search (Bayesian, 40 analyses; the screening search gives the same result) chooses
3 wall panels of 150 mm in storeys 1 to 3 and 22 jacketed members (30 MPa concrete, B450C), cost 42,774.43 EUR.

## What is in this folder

| File or folder | What it is |
|---|---|
| `F4-4B.json` | The ARCOPY project file of the frame. |
| `f44_sap_data.json` | The data that was given to SAP2000, written from the ARCOPY run: nodes, members with the area, modulus and inertia that OpenSees used (existing and retrofitted frame), loads, combinations, floor masses, spectrum and record. Nothing was typed by hand. |
| `f44_sap_data_arcopy_ref.json` | The results of ARCOPY (OpenSees) that are compared with SAP2000. |
| `f44_results/` | The tables that SAP2000 exported (CSV), for four models: `base_static`, `base_seismic`, `retro_static`, `retro_seismic`, and `build_log.txt`. **Only CSV tables are published**: see the licence note below. |
| `comparison/` | The result of the comparison: `summary.json`, the modal tables, and every compared pair (ARCOPY, SAP2000, difference). |
| `sap_build_f44.py` | Builds the four models in SAP2000 through its programming interface and exports the tables. Needs your own licensed SAP2000. |
| `extract_f44.py` | Writes `f44_sap_data.json` and `f44_sap_data_arcopy_ref.json` from the folder of an ARCOPY run of `F4-4B.json`. |
| `compare_f44.py` | Compares the SAP2000 tables with ARCOPY's results; writes `comparison/`. |
| `indep_check.py` | An independent check: a small NumPy direct-stiffness solver, fed only with `f44_sap_data.json`, against OpenSees. |
| `VERIFICATION_REPORT.md` | The report of the comparison. |

## Repeat the comparison

Without SAP2000 (Python 3.12 with NumPy, pandas and SciPy), in this folder:

    python compare_f44.py                       # reads f44_results/, writes comparison/
    python indep_check.py                       # the independent solver against OpenSees

Both give the numbers of `VERIFICATION_REPORT.md`; `compare_f44.py` writes the same files as the ones in `comparison/`.

With SAP2000 (your own licence, Windows, the package `comtypes`): `python sap_build_f44.py` builds and runs the four
models and writes `f44_results/`. To start from a new ARCOPY run: `python main.py examples/F4-4B/F4-4B.json --batch --out
runs/F4-4B`, then, in this folder, `python extract_f44.py ../../runs/F4-4B`.

## Results

| Analysis | Largest difference between SAP2000 and ARCOPY Studio |
|---|---|
| Existing frame, static (20 cases and combinations, 25,260 values) | N 5.0e-4 kN, V 5.0e-4 kN, M 5.0e-5 kNm, ux 5.0e-4 mm |
| Existing frame, modal | T1/T2/T3 = 0.97144 / 0.35434 / 0.22400 s, relative difference 6e-7, MAC 1.000000 |
| Existing frame, response spectrum (CQC, 5 %) | base shear 558.766 kN in both, 1.9e-7 relative |
| Existing frame, linear time history (1560 steps) | roof peak 0.153019 m in both, history difference 5e-7 m; base shear peak 1089.905 kN, difference 5e-4 kN |
| Retrofitted frame, static (24 cases and combinations, 30,456 values) | N 5.0e-4 kN, V 5.0e-4 kN, M 5.0e-5 kNm |
| Retrofitted frame, modal | T1/T2/T3 = 0.21697 / 0.11433 / 0.05016 s, relative difference 4e-6, MAC 1.000000 |

The differences are the rounding of the exported SAP2000 tables (6 significant digits). SAP2000 was given the section
properties computed by ARCOPY, so this checks the analysis engine and the translation of the project into the model, not the
Eurocode formulas. The comparison was made with the engine of release 2.0.0 (its version string still read 1.3.0 at that time).

## SAP2000 and its licence

SAP2000 is commercial software of Computers and Structures, Inc. (SAP2000 is a registered trademark of that company). It
is not part of ARCOPY, it is not distributed with it, and **no SAP2000 model or work file is published**: the files
`.sdb`, `.$2k`, `.OUT`, `.LOG` and the others that SAP2000 writes can hold licence data, and `.gitignore` keeps them
out of `f44_results/`. The CSV tables here are numbers exported by the authors' own licensed copy. The tables and the
build log were searched for licence data (the words licence, serial, registered, activation and the name of the
computer): there is none. If you add tables of your own, do the same search before you publish them.
