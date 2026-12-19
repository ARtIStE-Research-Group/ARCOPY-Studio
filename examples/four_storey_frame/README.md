# Example: 4-storey, 5-bay RC frame

This is the example frame of ARCOPY v1.2.0 (the paper now uses the frames of `examples/six_frames`). `inputs.txt` holds the answers to all 77 prompts, so the whole workflow (model → static → EC2 → modal → EC8 RSA → performance summary → smart retrofit search → selected strategy → report) runs without typing.

## Frame and actions

- 4 storeys of 3.0 m; 5 bays of 5.0, 5.0, 6.0, 5.0, 5.0 m; no existing walls.
- RC sections from the built-in preset (option 2), existing building, knowledge level KL2.
- Concrete E = 30,000 MPa, density 2,500 kg/m³.
- Permanent load G: 35 kN/m on floors 1–3, 30 kN/m on the roof; wind 10 kN/m at the top (W+ and W−).
- EC8: ag = 0.25 g, ground type B, spectrum type 1, 5 % damping, γI = 1.0, CQC, q = 1.5 (default), ν = 0.5.
- Retrofit: smart (Bayesian) wall search with a budget of 40 complete analyses; default costs and jacketing limits; EC8 seismic action included with the RSA parameters.

## Run it

From the repository root, in a terminal (Anaconda Prompt / cmd, Linux or macOS):

```bash
python main.py < examples/four_storey_frame/inputs.txt
```

In Windows PowerShell:

```powershell
Get-Content examples\four_storey_frame\inputs.txt | python main.py
```

The results go to the folder `example_4storey` next to `main.py`. Delete that folder before running the example again; otherwise ARCOPY offers to resume the saved run and the answers in `inputs.txt` no longer match the questions.

When the program runs from a terminal, figure windows may stop the run until they are closed. To run without windows, set the Matplotlib backend first (`set MPLBACKEND=Agg` in cmd, `$env:MPLBACKEND="Agg"` in PowerShell, `export MPLBACKEND=Agg` on Linux/macOS); the figures are still saved in the run folder.

The run takes about 2 minutes on a laptop.

## Expected results

| Quantity | Value |
|---|---|
| Fundamental period T1 | 0.84 s |
| Smart search | 88 proposals, 36 strategies analysed, 17 feasible; stopped by convergence |
| Best strategy | full-height wall in bay 3 (storeys 1–4), 150 mm, found at analysis 8 |
| Jacketing | 22 members (20 beams and 2 columns), η max after retrofit 0.98 |
| Total cost | 53,652 EUR (walls 19,015 + jacketing 34,637) |

The search uses a fixed seed (42), so the same Optuna version gives the same trials. The files in `reference_results/` were produced by this input with ARCOPY v1.2.0 (Python 3.13, Optuna 5.0, OpenSeesPy 3.8); v1.3.0 gives the same results:

- `smart_search_history.csv`: every trial with layout, cost, feasibility, source and best cost so far;
- `retrofit_global_optimization.csv`, `retrofit_top5_alternatives.csv`: all analysed strategies and the 5 cheapest;
- `retrofit_jacketing_member_report.csv`: jacket of each member of the selected strategy;
- `modal_periods.csv`, `modal_participation.csv`, `story_drifts.csv`, `response_spectrum_drifts.csv`;
- `report/retrofit_report.docx` and `report/retrofit_report_data.xlsx`: the retrofit report;
- `report/figures/`: learning curve, search map and selected layout.

> **Version note.** Since ARCOPY 2.0.0 the program first asks the design data (the seismic code, the knowledge level and the code of the load
> combinations); `inputs.txt` follows this order. With ARCOPY 2.0.0 the run gives the numbers of v1.2.0 listed above: the periods, the 36
> strategies (cost, drift and feasibility of each), the 88 trials of the search and the 22 jacketed members are equal to those in `reference_results/`; the utilization η of two jacketed columns (elements 40 and 44) differs in the third decimal (1.2119 before and 0.7399 after the retrofit in `reference_results/`, 1.2102 and 0.7393 with 2.0.0).

## The 77 answers

| # | Prompt | Answer |
|---|---|---|
| 1 | Run name / folder [run_X]: | `example_4storey` |
| 2 | Select (1/2) [2]: | `2` |
| 3 | Knowledge level [KL1/KL2/KL3] (default KL2): | `KL2` |
| 4 | Code of the load combinations [1]: | (Enter = default) |
| 5 | Change any value of these tables? (y/n) [n]: | (Enter = default) |
| 6 | Structure type (RC / Steel): | `rc` |
| 7 | Number of storeys: | `4` |
| 8 | Interstorey height [m] (one value for all storeys, or one value per storey from the ground storey up, separated by spaces or ;): | `3` |
| 9 | Number of bays: | `5` |
| 10 | Span of bay 1 [m]: | `5` |
| 11 | Span of bay 2 [m]: | `5` |
| 12 | Span of bay 3 [m]: | `6` |
| 13 | Span of bay 4 [m]: | `5` |
| 14 | Span of bay 5 [m]: | `5` |
| 15 | Add a shear wall panel? (y/n): | `n` |
| 16 | Select option (1/2/3) [1]: | `2` |
| 17 | Modify default values manually? (y/n) [n]: | `n` |
| 18 | Select option (1/2): | `1` |
| 19 | Change gamma_c? (default 1.5) (y/n): | `n` |
| 20 | Change gamma_s? (default 1.15) (y/n): | `n` |
| 21 | Change alpha_cc? (default 0.85) (y/n): | `n` |
| 22 | Plot selected RC beam/column sections? (y/n) [y]: | `n` |
| 23 | Concrete E [MPa]: | `30000` |
| 24 | Concrete density [kg/m3]: | `2500` |
| 25 | Select (1/2) [1]: | (Enter = default) |
| 26 | G distributed load on floor 1 [kN/m] (size, direction Z-): | `35` |
| 27 | G distributed load on floor 2 [kN/m] (size, direction Z-): | `35` |
| 28 | G distributed load on floor 3 [kN/m] (size, direction Z-): | `35` |
| 29 | G distributed load on roof [kN/m] (size, direction Z-): | `30` |
| 30 | SNOW load on the roof [kN/m] (size, direction Z-; 0 if none): | `0` |
| 31 | Number of live load cases (0 = none) [0]: | (Enter = default) |
| 32 | Choose profile (1/2) [1]: | `2` |
| 33 | Top wind intensity for W+ [kN/m] (0 if none): | `10` |
| 34 | Apply at the same time on the right (leeward) exterior columns the same W+ loads, in the same direction, multiplied by a coefficient? (y/n) [n]: | `n` |
| 35 | Top wind intensity for W- [kN/m] (0 if none): | `10` |
| 36 | Apply at the same time on the left (leeward) exterior columns the same W- loads, in the same direction, multiplied by a coefficient? (y/n) [n]: | `n` |
| 37 | Add extra load? (y/n): | `n` |
| 38 | G: G1, G2 or Q [G2]: | (Enter = default) |
| 39 | Add another load combination of your own? (y/n) [n]: | (Enter = default) |
| 40 | Number of sections along each BEAM [Enter = built-in]: | (Enter = default) |
| 41 | Number of sections along each COLUMN [Enter = built-in]: | (Enter = default) |
| 42 | Run EC2 checks for ULS combinations? (y/n): | `y` |
| 43 | Show colored verification table? (y/n): | `n` |
| 44 | Show utilization colored on structure? (y/n): | `n` |
| 45 | Select option (1/2/3): | `3` |
| 46 | Go to dynamic analysis now? (y/n): | `y` |
| 47 | Additional lumped mass per floor [kg] (0 if none): | `0` |
| 48 | Use rigid diaphragm per floor? (y/n): | `n` |
| 49 | Cracked stiffness factor EI_eff/EI for seismic analyses (EC8 4.3.1(7)) [default 0.5]: | (Enter = default) |
| 50 | Number of eigen modes to compute [max 72]: | `6` |
| 51 | Plot floor mode-shape curves? (y/n): | `n` |
| 52 | Plot full deformed structure for each mode? (y/n): | `n` |
| 53 | Run EC8 response spectrum analysis (design spectrum, q-factor)? (y/n): | `y` |
| 54 | Spectrum: 1) EN 1998-1 2) NTC 2008 (Italy) [1]: | (Enter = default) |
| 55 | Design ground acceleration ag/g [e.g. 0.35]: | `0.25` |
| 56 | Soil class [A/B/C/D/E]: | `B` |
| 57 | Spectrum type [1 or 2] (default 1): | `1` |
| 58 | Damping ratio ξ as decimal [default 0.05]: | `0.05` |
| 59 | Importance factor γI [default 1.0]: | `1` |
| 60 | Modal combination [CQC/SRSS] (default CQC): | `CQC` |
| 61 | Behaviour factor q [default 1.50]: | (Enter = default) |
| 62 | Plot EC8 spectrum? (y/n): | `n` |
| 63 | Select (1/2/3) [1]: | `1` |
| 64 | Reduction factor ν [default 0.50 (importance I-II), 0.40 for III-IV]: | (Enter = default) |
| 65 | Run linear time-history analysis? (y/n): | `n` |
| 66 | Build global performance summary (static + RSA + TH)? (y/n): | `y` |
| 67 | Run retrofit optimization? (y/n): | `y` |
| 68 | Max wall segments per layout (1-3) [default 2]: | (Enter = default) |
| 69 | Choose search method [default 2]: | `2` |
| 70 | Number of smart trials (complete strategies) [default 60]: | `40` |
| 71 | Use default retrofit cost parameters? (y/n) [y]: | (Enter = default) |
| 72 | Max ratio jacketed / original section dimension [default 1.5]: | (Enter = default) |
| 73 | Max jacket thickness [mm] [default 200]: | (Enter = default) |
| 74 | Include the EC8 seismic action in the retrofit (lateral force method per candidate)? (y/n) [y]: | (Enter = default) |
| 75 | Use the seismic parameters of the RSA step (q = 1.50, ag = 0.250 g)? (y/n) [y]: | (Enter = default) |
| 76 | Plot before/after RC sections for jacketed members? (y/n) [y]: | (Enter = default) |
| 77 | Generate the retrofit report (Word + Excel)? (y/n) [y]: | (Enter = default) |