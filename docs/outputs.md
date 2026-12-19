# Output files

Every run writes its files in one run folder (see [Getting started](getting-started.md#where-the-results-go) and
[Batch mode](batch-and-results.md#the-command) for where it is). This page lists every file, with its sheets and
columns. The list comes from two real runs: the example (`help/example_frame.json`, every step with the retrofit) and
a project that uses every input (time history, new building, screening search).

Units: the tables use the units written in the column names (`_kN`, `_mm`, `[m]`, `[s]`…). Where a column has no
unit, a utilisation or a ratio has no dimension, and the raw results of the OpenSees model (sheets of
`response_spectrum_results.xlsx`) are in N, m, N·m and rad.

Member and node numbers are those of ARCOPY: the web page and the first figure (`Structure (IDs)`) show them.

## The run folder at a glance

| File or folder | Step | Written when |
|---|---|---|
| [`story_drifts.csv`](#story_driftscsv) | Static | always |
| [`ec2_worst_utilization.xlsx`](#eurocode-2-member-tables) | EC2 | Eurocode 2 checks on |
| [`wall_checks.xlsx`](#wall_checksxlsx) | EC2, then Response spectrum | existing walls with their bars given |
| [`modal_periods.csv`](#modal_periodscsv), [`modal_participation.csv`](#modal_participationcsv) | Modal | modal analysis on |
| [`response_spectrum_results.xlsx`](#response_spectrum_resultsxlsx), [`response_spectrum_drifts.csv`](#response_spectrum_driftscsv) | Response spectrum | response spectrum on |
| [`ec8_drift_check_single_direction.xlsx`](#ec8_drift_check_single_directionxlsx) | Response spectrum | response spectrum on |
| [`ec8_seismic_storey_checks.xlsx`](#ec8_seismic_storey_checksxlsx) | Response spectrum | response spectrum on |
| [`ec8_seismic_member_checks.xlsx`](#eurocode-2-member-tables) | Response spectrum | response spectrum and Eurocode 2 checks on |
| [`ec8_strong_column_weak_beam.xlsx`](#ec8_strong_column_weak_beamxlsx) | Response spectrum | new building (EN 1998-1) with at least 2 storeys |
| [`time_history_batch_*`](#time-history-files) | Time history | time history on |
| [`performance_summary.xlsx`](#performance_summaryxlsx) | Performance | performance summary on |
| [`smart_search_history.csv`](#smart_search_historycsv) | Retrofit search | Bayesian search |
| [`retrofit_global_optimization.csv`](#retrofit-strategy-tables), [`retrofit_top5_alternatives.csv`](#retrofit-strategy-tables) | Retrofit search | retrofit on |
| [`global_retrofit_optimization_dataset_later_ML.csv`, `global_retrofit_optimization_dataset_later_ML.xlsx`](#retrofit-strategy-tables) | Retrofit search | retrofit on |
| [`retrofit_jacketing_member_report.csv`](#retrofit_jacketing_member_reportcsv) | Retrofit choice | members need jackets |
| [`ec2_worst_utilization_after_retrofit.xlsx`](#eurocode-2-member-tables) | Retrofit choice | retrofit on |
| [`report/`](#the-report-folder) | Report | report on |
| [`figures/`](#figures) | every step | always |
| [`project_<run>.yaml`, `project_<run>.xlsx`](#the-project-as-run) | every step | always |
| [`_checkpoints/`](#saved-steps) | every step | always |
| [`results.json`, `progress.jsonl`](#files-of-batch-runs-and-of-the-server) | — | batch mode |
| [`run.log`](#files-of-batch-runs-and-of-the-server) | — | `run_project` and the server |

A file of a step that does not run is not written. For example, the time-history files exist only when the
project has records.

## Static analysis

### story_drifts.csv

The storey drifts of every static combination: one row per combination and storey. The drift of a storey is the
largest over the column lines.

| Column | Meaning |
|---|---|
| `Case`, `Combination` | The combination (for example `ULS_Q_leading_W+`, `SLS_char_W-`). |
| `Story` | Storey, from 1 (ground storey). |
| `MaxDrift_m`, `MaxDrift_mm` | Largest interstorey drift of the storey. |
| `MaxDriftRatio`, `MaxDriftPercent` | The drift divided by the storey height, as a ratio and in %. |
| `MaxCumDisp_m`, `MaxCumDisp_mm` | Largest displacement of the top of the storey. |
| `ControlGridX` | The column line where the largest drift occurs (from 0 = left). |
| `ControlBottomNode`, `ControlTopNode` | The nodes at the bottom and at the top of that storey and line. |

## Eurocode 2 member tables

Five tables have the same columns, one row per member, for the worst combination of that member:

| File (sheet) | Combinations and stage |
|---|---|
| `ec2_worst_utilization.xlsx` (EC2_Worst) | Before the retrofit, static ULS combinations. |
| `ec8_seismic_member_checks.xlsx` (EC2_Worst) | Before the retrofit, seismic combinations G + ψ2·Q ± E (step Response spectrum). |
| `ec2_worst_utilization_after_retrofit.xlsx` (EC2_Worst) | After the retrofit, with the new walls and the jackets: static and seismic combinations. |
| `report/retrofit_report_data.xlsx` (EC2_before, EC2_after_walls, EC2_final) | The three stages of the report: before, after the new walls, final. |

The Excel files colour each row by its utilisation η: green up to 0.70, yellow up to 0.85, orange up to 1.00,
red above 1.00.

| Column | Meaning |
|---|---|
| `Element`, `ElementID` | Member number. |
| `Type` | `beam` or `column`. |
| `Combination` | The combination that governs the member. |
| `eta` | Utilisation η of the member: the largest of the checks below. Above 1 the member fails. |
| `eta_NM` | Utilisation in bending with axial force. |
| `etaV` | Utilisation in shear. |
| `etaM`, `etaN` | Utilisation in bending and in axial force alone. |
| `NEd_kN`, `VEd_kN`, `MEd_kNm` | Design axial force, shear and bending moment. |
| `NRd_kN`, `VRd_kN`, `MRd_kNm` | Resistances in axial force, shear and bending (EN 1992-1-1). |
| `VRdc_kN`, `VRds_kN` | Shear resistance without shear reinforcement, and of the stirrups. |
| `As_top_mm2`, `As_bottom_mm2`, `As_side_mm2`, `As_total_mm2` | Areas of the longitudinal bars. |
| `rho_long_pct` | Longitudinal reinforcement ratio, %. |
| `StaticPass` | ARCOPY's verdict: `OK` or `FAIL`. |
| `stirrup_phi_mm`, `stirrup_spacing_mm`, `stirrup_spacing_critical_mm`, `stirrup_legs` | The stirrups of the section. |
| `Asw_leg_mm2`, `Asw_total_mm2`, `Asw_per_s_mm2_per_m` | Area of one leg, of all legs, and per metre of member. |
| `fywd_MPa` | Design yield strength of the stirrups. |

## Existing walls

### wall_checks.xlsx

The checks of the existing walls when their bars are given (`existing_walls` with `vertical_bar_mm` …): the bars
against the rules of the code of the load combinations of Design data (EN1990 or none: EN 1992-1-1 and EN 1998-1;
NTC2018: NTC 2018 and EN 1992-1-1 with the Italian NA; ASCE7-22: ACI 318-19), and the in-plane shear of each panel against its resistance. The step EC2
writes it with the ULS combinations; the step Response spectrum writes it again with the seismic combinations
G + ψ2·Q ± E (`SEIS_E+`, `SEIS_E-`) added. The shear of a panel is the horizontal part of the forces of its two
braces in the model.

| Sheet | Columns | Meaning |
|---|---|---|
| Bars | `Check`, `Direction`, `Value`, `Limit`, `Unit`, `Clause`, `Result`, `Kind`, `Wall` | One row per rule. `Direction`: `x` along the wall (spacing of the vertical bars), `z` up the wall (spacing of the horizontal bars), `y` through the thickness. `Result`: `OK`, `NOT OK` or `note`. `Kind`: `limit`, `seismic` (a rule of the seismic design: a note when the run has no seismic analysis) or `note`. `Wall`: `all panels`, or the wall or panel a rule is about. |
| Panels | `Panel`, `Storey`, `Bay`, `Wall`, `lw (m)`, `h (m)`, `hw (m)`, `Critical region`, `t (mm)`, `VRd,s (kN)`, `VRd,max (kN)`, `VRd (kN)`, `VRd seismic (kN)`, `Largest utilization`, `Combination`, `Result`, `Formula`, `Clause` | One row per panel: its wall (the panels of the bay on consecutive storeys, height `hw`), whether it starts in the critical region at the base of the wall, the resistance in the ULS combinations and in the seismic ones, and the largest utilisation VEd/VRd with its combination. |
| Shear | `Panel`, `Combination`, `Seismic`, `V analysis (kN)`, `Factor`, `Factor clause`, `VEd (kN)`, `N (kN)`, `VRd (kN)`, `Utilization`, `Result` | One row per panel and combination: the shear of the analysis, the factor of the code in the seismic combinations (1.0 for EN 1998-3, 1.5 for EN 1998-1 DCM, q for DCH and for NTC 2018 CD"A" and CD"B", Ωv ωv for ACI 318-19), VEd, the axial force of the panel (vertical part of the brace forces, + tension), VRd and their ratio. |
| Quantities | `Panel`, `lc (m)`, `hc (m)`, `t (mm)`, `Concrete (m3)`, `Concrete (kg)`, `Vertical bars`, `Vertical bars (m)`, `Vertical bars (kg)`, `Horizontal bars`, `Horizontal bars (m)`, `Horizontal bars (kg)`, `Ties`, `Ties per m2`, `Ties (m)`, `Ties (kg)`, `Steel (kg)`, `Steel per concrete (kg/m3)`, `Steel (% of the volume)` | One row per panel, then the row `All panels` with the sums. The concrete of a panel: `lc` between the faces of its columns, `hc` from the floor up to the beam above, `t` thick. Its bars counted one by one, as the view Wall 3D of the page draws them: the vertical bars of every curtain (the end bars at the cover + half the bar from the column faces), the straight horizontal bars over the whole length `lc`, and the ties across the thickness (every k-th bar and j-th level, at most 1/√(ties per m²) apart; `Ties per m2` is the number placed, at least the number asked). Each tie: on its centre line around the front and the back vertical bars (their distance + a vertical bar + a tie bar), plus two hooks of 10 diameters. With 3 or 4 curtains the bars are stacked from each face (horizontal bar outside, then vertical bar) and the thickness left over is shared equally by the gaps between the curtains. Lengths inside the panel, without laps and anchorage; steel 7850 kg/m³, the concrete with its density. |
| Data | `Item`, `Value`, `Note` | The rules used, the thickness, the bars, the curtains, the ties, ρv and ρh, the concrete and the steel with the strengths used (existing materials divided by CF with EN 1998-3), the seismic code, and with EN 1998-1 the ductility class and q (they decide the DCH rules and the factor on the shear). |

With strengths missing (no fck or fyk), only the sheet Bars has checks; the sheet Panels says `no strength`.
With ACI 318-19, `VRd,s (kN)` is φ(Vc + Vs) (concrete and bars together) and `VRd,max (kN)` is φ·0.66 √f'c Acv.

## Modal analysis

### modal_periods.csv

| Column | Meaning |
|---|---|
| `Mode` | Mode number. |
| `Period [s]` | Period of the mode. |

### modal_participation.csv

| Column | Meaning |
|---|---|
| `Mode` | Mode number. |
| `Gamma` | Participation factor in the horizontal direction. |
| `M_eff_kg` | Effective modal mass. |
| `Mass_ratio`, `Cum_mass_ratio` | Effective mass divided by the total mass, for the mode and summed over the modes so far. |

## Response spectrum and EC8 checks

### response_spectrum_results.xlsx

| Sheet | Columns | Meaning |
|---|---|---|
| Spectrum | `Period [s]`, `Omega [rad/s]`, `Sa [m/s2]` | Each mode: period, circular frequency, spectral acceleration of the design spectrum. |
| Story_Drifts | `Case`, `Story`, `Drift [m]`, `Drift [mm]` | Interstorey drifts of the combined modal response (elastic, de). |
| Node_Displacements | `Node`, `U1`, `U2`, `U3` | Combined displacements of each node: horizontal and vertical [m], rotation [rad]. |
| Element_Forces | `Element`, `F1`, `F2`, `F3`, `F4`, `F5`, `F6` | Combined end forces of each member in its own axes: axial force, shear and moment at end i (`F1`–`F3`) and at end j (`F4`–`F6`) [N, N·m]. |
| Modal_Node_Disp | `Mode`, `Node`, `U1`, `U2`, `U3` | The same displacements for each mode. |
| Modal_Elem_Forces | `Mode`, `Element`, `F1` … `F6` | The same end forces for each mode. |
| Modal_Base_Shear | `Mode`, `Modal Base Shear [N]` | Base shear of each mode. |
| Base_Shear_Combined | `Combined Base Shear [N]` | Base shear of the modes combined (CQC or SRSS). |
| Design_Spectrum | `Period [s]`, `Se elastic [m/s2]`, `Sd design [m/s2]` | The elastic and the design spectrum, as curves (the spectrum figure). |

### response_spectrum_drifts.csv

The design storey drifts ds = q·de.

| Column | Meaning |
|---|---|
| `Case` | `RSA ds=q·de`. |
| `Story` | The storey. |
| `Drift [m]`, `Drift [mm]` | The design interstorey drift ds. |

### ec8_drift_check_single_direction.xlsx

The damage limitation check of EN 1998-1 4.4.3.2 with the drifts of the response spectrum analysis.

| Column | Meaning |
|---|---|
| `Case` | The check (`EC8_DLS_RSA`). |
| `Story`, `Height [m]` | The storey and its height. |
| `Drift [m]`, `Drift [mm]` | The drift used in the check (ν·ds). |
| `Drift ratio`, `Limit ratio` | The drift divided by the height, and its limit (0.005, 0.0075 or 0.010 by the class of the non-structural elements). |
| `Utilization` | Drift ratio divided by the limit. |
| `Pass` | `OK` or `FAIL`. |
| `NSE class` | The class of the non-structural elements. |

### ec8_seismic_storey_checks.xlsx

The storey checks with the seismic floor forces: damage limitation and second-order effects (EN 1998-1 4.4.3.2 and
4.4.2.2).

| Column | Meaning |
|---|---|
| `Story`, `h [m]` | The storey and its height. |
| `de [mm]`, `ds = q·de [mm]` | Elastic interstorey drift, and design drift. |
| `ν·ds/h [-]`, `DLS limit [-]`, `DLS utilization` | The damage limitation check: the drift ratio, its limit and their ratio. |
| `Ptot [kN]`, `Vtot [kN]` | Total gravity load at and above the storey, and storey shear. |
| `theta`, `theta_status` | The interstorey drift sensitivity θ = Ptot·ds / (Vtot·h), and its verdict (θ ≤ 0.10: no second-order effects; up to 0.20: effects amplified by 1/(1−θ); above: a second-order analysis is needed). |

### ec8_strong_column_weak_beam.xlsx

Capacity design of the joints, ΣMRc ≥ 1.3 ΣMRb (EN 1998-1 4.4.2.3). Only for new buildings (EN 1998-1) with at least
two storeys.

| Column | Meaning |
|---|---|
| `Node`, `Story level` | The joint and its floor. |
| `ΣMRc [kNm]`, `ΣMRb [kNm]` | Sum of the moment resistances of the columns and of the beams at the joint. |
| `ΣMRc / (1.3 ΣMRb)` | The ratio of the check (at least 1). |
| `Status` | `OK` or `FAIL`. |

## Time-history files

Written when the project has a time history. `<record>` is the name of the record file without its extension.

| File (sheet) | Columns | Meaning |
|---|---|---|
| `time_history_batch_summary.csv`, `time_history_batch_results.xlsx` (Summary) | `Record`, `OK`, `Error code`, `Failed step`, `Completed steps`, `Record steps`, `Peak roof disp [m]`, `Peak base shear [N]` | One row per record: whether the analysis finished, how many steps, and the peak roof displacement and base shear. |
| `time_history_batch_peak_drifts.csv`, `time_history_batch_results.xlsx` (Peak_Drifts_All) | `Record`, `Case`, `Story`, `Peak Drift [m]`, `Peak Drift [mm]` | Peak interstorey drift of each storey for each record. |
| `time_history_batch_envelope_drifts.csv`, `time_history_batch_results.xlsx` (Envelope_Drifts) | the same | The largest over all records (`ENVELOPE`). |
| `time_history_batch_results.xlsx` (`<record>_roof`) | `Time [s]`, `Roof displacement [m]` | Roof displacement in time. |
| `time_history_batch_results.xlsx` (`<record>_base`) | `Time [s]`, `Base shear [N]` | Base shear in time. |

## performance_summary.xlsx

ARCOPY's summary of the existing frame, before the retrofit.

| Sheet | Columns | Meaning |
|---|---|---|
| Global_Summary | `Metric`, `Value` | Counts: storeys failing the EC8 drift checks, members failing EC2 (static and seismic combinations), members governed by each dynamic analysis. |
| Story_Performance | `Story`, `Static_Max_Drift_mm`, `RSA_Single_Drift_mm`, `EC8_Single_Drift_Ratio`, `EC8_Single_Utilization`, `EC8_Single_Pass`, `Governing_Drift_Source` | One row per storey: the largest static drift, the response spectrum drift, the EC8 drift check, and which analysis gives the largest drift. |
| Member_Performance | `Element`, `Static_EC2_Utilization`, `Static_EC2_Pass`, `RSA_Single_MaxAbsForce`, `Dynamic_Governing_Source`, `Overall_Static_Status` | One row per member: the EC2 utilisation (the largest of the static and seismic combinations, despite the column name), the verdict, the largest absolute end force or moment of the member in the response spectrum analysis (N or N·m), and the dynamic analysis that gives the largest value. |
| Member_Failures | `Element`, `Static_Failure`, `Static_EC2_Utilization`, `Static_EC2_Pass`, `RSA_Single_MaxAbsForce`, `Dynamic_Governing_Source` | The failing members only. |

With a time history, Story_Performance has two more columns, `TH_Envelope_Drift_mm` (the peak drift over all
records) and `TH_over_RSA_Single` (its ratio to the response spectrum drift), and the member sheets have
`TH_MaxAbsForce` (the largest absolute end force or moment in the time history). When there are failing storeys, a
sheet Story_Failures lists them with the columns of Story_Performance.

## Retrofit

### smart_search_history.csv

Written by the Bayesian (smart) search: one row per trial. The same table is the sheet Smart_search_history of
`report/retrofit_report_data.xlsx`.

| Column | Meaning |
|---|---|
| `Trial` | Trial number. |
| `Analysis` | Number of the complete analysis (empty for a trial that was not analysed). |
| `Layout` | The new walls: `B<bay>:S<storeys>` for each wall line (for example `B1:S1-3`), or `no new wall`. |
| `Wall_tw_mm`, `Num_Panels` | Wall thickness and number of new wall panels. |
| `Total_Cost`, `Wall_Cost`, `Jacketing_Cost` | Costs of the strategy [EUR]. |
| `Drift_Utilization`, `Max_Eta` | Drift utilisation and largest member utilisation after the retrofit. |
| `Feasible` | `YES` when the strategy satisfies the drift and member checks. |
| `Best_Feasible_Cost_So_Far` | The lowest cost of a feasible strategy up to this trial. |
| `Cached` | The strategy was already analysed. |
| `Eval_Time_s` | Computing time of the trial. |
| `Source` | How the trial was chosen: `physics seed`, `random start`, `local refinement`, `TPE (learned)`. |
| `Status` | Why a trial was not analysed (for example `invalid (overlaps existing wall)`). |

### Retrofit strategy tables

Four tables hold one row per strategy checked (new walls plus the jackets they still need), with the same columns:

| File | Rows |
|---|---|
| `retrofit_global_optimization.csv` | Every strategy checked, best first. |
| `retrofit_top5_alternatives.csv` | The five best. |
| `report/retrofit_report_data.xlsx` (All_strategies) | Every strategy, as in the report. |
| `global_retrofit_optimization_dataset_later_ML.csv`, `global_retrofit_optimization_dataset_later_ML.xlsx` | Every strategy, with two more columns `Dataset_Record_ID` and `Structure_ID`, kept as a dataset for later machine-learning studies. |

The main columns, by group:

| Group | Columns | Meaning |
|---|---|---|
| Identity | `Candidate_ID`, `Description`, `Alternative_Number`, `Global_Rank`, `Selected`, `Selection_Explanation`, `Search_Method` | The strategy, its rank, whether ARCOPY chose it and why, and the search that found it. |
| New walls | `Num_Wall_Panels`, `Num_Wall_Lines`, `Wall_Lines`, `Wall_Layout_Mode`, `Wall_Segments`, `Wall_Thickness_mm`, `Constructability_Class` | The layout of the new walls. |
| Drift | `Max_Drift_Ratio`, `Max_Drift_mm`, `Drift_Limit_Ratio`, `Drift_Utilization`, `Drift_OK` | The drift check of the frame with the new walls. |
| Seismic action | `Seismic_Action`, `Seismic_T1_s`, `Seismic_Fb_kN`, `Seismic_DLS_Utilization`, `Seismic_Theta_Max` | The EC8 seismic action of the strategy (lateral force method): period, base shear, damage limitation, θ. |
| Members | `Member_Failures_After_Walls`, `Jacketing_Required`, `Jacketed_Members`, `Jacketing_Num_Members`, `Jacketing_Convergence`, `Final_Max_EC2_Utilization`, `Final_Failed_Members`, `Final_Member_OK`, `Alternative_Required_Members` | Members that still fail with the walls, the jackets added, and the final check. |
| Feasibility | `Feasible`, `Complete_Feasible`, `Analysis_OK_Count`, `Analysis_Failed_Count` | Whether the strategy passes every check, and how many analyses ran. |
| Quantities | `Concrete_m3`, `Rebar_kg`, `Formwork_m2`, `Wall_Concrete_m3`, `Wall_Rebar_kg`, `Wall_Formwork_m2`, `Jacketing_Concrete_m3`, `Jacketing_Rebar_kg`, `Jacketing_Formwork_m2` | Concrete, bars and formwork. `Concrete_m3`, `Rebar_kg` and `Formwork_m2` are those of the wall layout (the first stage of the search); the `Wall_…` and `Jacketing_…` columns give the two parts of the strategy. |
| Costs [EUR] | `Total_Retrofit_Cost`, `Wall_Cost`, `Jacketing_Cost`, `Total_Cost`, `Wall_Material_Cost`, `Wall_Labor_Cost`, `Wall_Indirect_Cost`, `Wall_Foundation_Connection_Cost`, `Wall_Constructability_Cost`, `Wall_Site_Overhead_Cost`, `Jacketing_Material_Cost`, `Jacketing_Labor_Cost`, `Jacketing_Indirect_Cost`, `Jacketing_Site_Overhead_Cost`, `Site_Overhead_Cost`, `Cost_Assumptions` | The cost of the strategy and its parts, and the unit costs used. `Total_Retrofit_Cost` is the cost of the strategy: new walls (`Wall_Cost`) plus jackets (`Jacketing_Cost`). `Total_Cost` and `Site_Overhead_Cost` are those of the wall layout alone. |
| Duration [days] | `Wall_Duration_Days`, `Jacketing_Duration_Days`, `Total_Duration_Days`, `Duration_Days` | Working days, from the productivities of the unit costs. `Duration_Days` is that of the wall layout alone. |
| Objective | `Global_Objective_Score`, `Penalty_Drift`, `Penalty_Member`, `Penalty_Constructability`, `Penalty_Jacketing_Limit`, `Objective_Total_Score`, `Objective_Rank`, `Objective_Constructability_Score`, `Objective_Cost_Score`, `Objective_Drift_Score`, `Objective_Wall_Quantity_Score`, `Objective_Weights` | The score that ranks the strategies: the cost plus penalties for what fails. |
| Comparison | `Static_Drift_Utilization`, `Drift_Reduction_pct`, `Cost_per_Drift_Reduction`, `Cost_per_Drift_Utilization_Reduction`, `Minimum_Wall_Count_Feasible`, `Pareto_Efficient` | How each strategy compares with the others (filled when there is something to compare). |
| Search | `Wall_Strategy_Key`, `Jacketing_Strategy_Key`, `Strategy_Key`, `Global_Evaluation_Rank_Input`, `Search_Max_Global_Candidates`, `Search_Generated_Wall_Candidates`, `Search_Candidates_Sent_To_Global_Stage`, `Search_No_New_Wall_Included`, `Duplicate_Strategies_Removed`, `Search_Unique_Complete_Strategies` | Keys that identify a strategy, and counts of the search. |

### retrofit_jacketing_member_report.csv

One row per jacketed member of the chosen strategy.

| Column | Meaning |
|---|---|
| `Element` | Member number. |
| `Original_Eta`, `Original_Eta_Shear`, `Original_Eta_Flexure_Axial` | Utilisation before the jacket: largest, in shear, in bending with axial force. |
| `Problem_Before`, `Original_Governing_Mode` | What fails before the jacket (`SHEAR`, `MOMENT/FLEXURE-AXIAL`). |
| `Chosen_Jacket_Thickness_mm`, `Chosen_Stirrup_Spacing_mm`, `Chosen_Longitudinal_Rebar_Increase_pct` | The jacket chosen. |
| `Final_Eta`, `Final_Eta_Shear`, `Final_Eta_Flexure_Axial` | Utilisation with the jacket. |
| `Problem_After`, `Final_Governing_Mode` | What governs with the jacket. |
| `Final_Rebar_Min_Clear_Spacing_mm`, `Final_Rebar_Required_Clear_Spacing_mm`, `Final_Rebar_Spacing_Status`, `Final_Rebar_Spacing_Critical_Face`, `Final_Rebar_Spacing_Note` | The bar spacing of the jacket against EN 1992-1-1 8.2(2). |
| `Final_Status` | `PASS` or `FAIL`. |

## The report folder

| File | What it is |
|---|---|
| `report/retrofit_report.docx` | The Word report of the assessment and the retrofit. |
| `report/retrofit_selection_explained.docx` | Why ARCOPY chose the strategy, with the five best. |
| `report/retrofit_report_data.xlsx` | The tables of the report (sheets below). |
| `report/figures/` | The figures of the report, numbered in their order (`01_structure.png`, `02_section_map.png`, …). |
| `report/figures_selection/` | The figures of the explained choice (`s1_layouts_top5.png`, `s2_costs_top5.png`, `s3_all_strategies.png`). |

Sheets of `report/retrofit_report_data.xlsx`:

| Sheet | Columns | Meaning |
|---|---|---|
| Summary | `Item`, `Value` | The key facts of the report, as text: structure, code basis, seismic action, members with η > 1, largest η, drifts, T1, base shear, chosen strategy, costs. |
| Top5 | `Rank`, `Strategy`, `Wall panels`, `Jacketed`, `Walls [EUR]`, `Jackets [EUR]`, `Total [EUR]`, `Drift util.`, `Max η`, `Feasible` | The five best strategies. The first row is the one ARCOPY chose. |
| All_strategies | as the [retrofit strategy tables](#retrofit-strategy-tables) | Every strategy. |
| Walls | `Bay`, `Storey`, `Thickness [mm]`, `Status` | Every wall panel: existing or new. |
| Jacketing | `Member`, `Type`, `Jacket t [mm]`, `Section [mm]`, `Jacket bars`, `Stirrups`, `Governing mode`, `η before`, `η after walls`, `η final`, `Bar spacing` | Every jacketed member. |
| Jacketing_iterations | see below | The iterations of the jacket design. |
| EC2_before, EC2_after_walls, EC2_final | as the [Eurocode 2 member tables](#eurocode-2-member-tables) | The member checks at the three stages. |
| Seismic_storeys_before, Seismic_storeys_after | as [`ec8_seismic_storey_checks.xlsx`](#ec8_seismic_storey_checksxlsx) | The storey checks before and after the retrofit. |
| NVM_envelopes_final | `Element`, `x_m`, `N_max_kN`, `N_min_kN`, `V_max_kN`, `V_min_kN`, `M_max_kNm`, `M_min_kNm` | Envelopes of N, V and M along each member after the retrofit (`x_m` from end i). |
| Smart_search_history | as [`smart_search_history.csv`](#smart_search_historycsv) | The trials of the Bayesian search. |
| Existing_walls_bars, Existing_walls_shear, Existing_walls_quantities | as the sheets Bars, Panels and Quantities of [`wall_checks.xlsx`](#wall_checksxlsx) | The checks of the existing walls (with their bars given) and their concrete and steel. |

The sheet Jacketing_iterations has one row per iteration of the jacket design: `Option_ID`, `Iteration`,
`Jacketed_Members`, `Upgraded_Members`, `Members_Targeted_This_Iteration`, `Num_Jacketed_Members`,
`Jacket_Thickness_mm`, `Stirrup_Spacing_mm`, `Per_Member_Jacket_Thickness_mm`,
`Max_Allowed_Jacket_Thickness_By_Member_mm`, `Max_Jacketed_Section_Dimension_Ratio`,
`Members_At_Jacket_Size_Limit`, `Alternative_Required_Members`, `Alternative_Recommendation`,
`Per_Member_Stirrup_Spacing_mm`, `Per_Member_Longitudinal_Rebar_Increase`, `EC2_Rebar_Spacing_Rule`,
`Rebar_Spacing_Limit_Members`, `Per_Member_Min_Clear_Rebar_Spacing_mm`, `Per_Member_Required_Clear_Rebar_Spacing_mm`,
`Per_Member_Rebar_Spacing_Status`, `Governing_Mode_By_Member`, `Optimization_Action_Rule`, `Max_EC2_Utilization`,
`Remaining_Failed_Members`, `Remaining_Failed_Member_IDs`, `Feasible`, `Selected`, `Convergence_Reason`,
`Concrete_m3`, `Rebar_kg`, `Formwork_m2`, `Total_Cost`, `Duration_Days`, `Site_Overhead_Cost`,
`Limit_Blocked_Members`. The columns `Per_Member_…` hold one value per member, as `member:value; …`. The rule of
each iteration is: shear failure, closer stirrups; bending failure, more longitudinal bars, then a thicker jacket.

## Figures

`figures/` holds every figure of the run as a PNG file, numbered in the order of the run:
`001_Structure__IDs.png`, `002_Structure___Shear_Walls.png`, … The file name loses some characters of the title
(`+`, `-`, `:`), so `figures/figures.json` keeps the real title of each figure: a list of `{"file", "title"}`.

In a console run, the settings of `figures` in the project file decide which figures are also shown on screen.
All the figures are saved in any case.

## The project as run

`project_<run>.yaml` and `project_<run>.xlsx` hold every input of the run, including the values asked in the
console. ARCOPY updates them after each step. Edit either one and run it again (see
[The project file](project-file.md)).

## Saved steps

`_checkpoints/` lets you continue or restart a run (see
[Getting started](getting-started.md#continue-or-restart-a-run)):

- `step_01_model.pkl` … `step_12_report.pkl`: the state of the run after each step;
- `status.json`: which steps are done;
- `imported_project.json` (or `.yaml`, `.xlsx`): a copy of the project file the run started from.

The `.pkl` files may not be readable by another version of ARCOPY or of its packages. They are not results: you
can delete the folder when the run is finished and you do not want to restart it.

## Files of batch runs and of the server

| File | Written by | What it is |
|---|---|---|
| `results.json` | batch mode | The run and every table as data. See [results.json](batch-and-results.md#resultsjson). |
| `progress.jsonl` | batch mode | One line per event of the run. See [progress.jsonl](batch-and-results.md#progressjsonl). |
| `run.log` | `run_project` and the server | Everything ARCOPY printed during the run. |

### The folders of the server

The server of the web page keeps each run in `runs/<id>/` (`<id>` is the date, the time and a random part, for
example `20261205-110000-a1b2c3`):

| Path | What it is |
|---|---|
| `runs/<id>/job.json` | What the server knows of the run: name, status, times. |
| `runs/<id>/input/` | The project file and the record files sent by the page. |
| `runs/<id>/run/` | The run folder: everything above, with `results.json`, `progress.jsonl` and `run.log`. |

The zip that the page offers holds the run folder without the saved steps.
