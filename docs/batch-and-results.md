# Batch mode and results.json

Batch mode runs ARCOPY with nobody at the keyboard: from a script, a scheduled job or a server. Nothing is asked.
The run writes its results as data in `results.json`, and its progress in `progress.jsonl`.

## The command

```
python main.py my_project.json --batch
python main.py my_project.json --batch --out my_run
python main.py my_project.json --batch --out my_run --resume
python main.py my_project.json --batch --out my_run --name frame_A
```

| Option | What it does |
|---|---|
| `--batch` | Run without questions. A project file (`.json`, `.yaml`, `.yml`, `.xlsx`, `.xlsm`) is needed. |
| `--out FOLDER` | The run folder. A relative path starts from the folder where you typed the command. Without `--out`, the run folder is a new folder next to `main.py`, named after the project file (as in the console). |
| `--resume` | With `--out`: continue the saved run of that folder. The steps already done are reused. Without `--resume`, a folder that holds a saved run is refused, and left as it is. |
| `--name NAME` | The name of the run in its files and reports (for example `project_NAME.yaml`). Default: the name of the `--out` folder. Characters other than letters, digits, `-`, `_` and `.` become `_`. |

What batch mode does:

- **Nothing is asked.** Before any calculation, ARCOPY follows the path of the run and lists, all together, the
  values that are missing and have no default. Then it stops (exit code 3).
- **Defaults.** A missing value that has a default takes the default of `project_schema.json` (the value that the
  web page shows as "not given: …"). The defaults used are printed at the start of the run and written in
  `results.json`.
- **Figures** are saved as files, never shown in a window.
- If the run still reaches a question (for example, the Bayesian search without the package Optuna), it stops
  with exit code 4.

An example of a project without its response spectrum:

```
❌ The project file misses values that have no default (nothing was calculated):
  - spectrum: analysis > response_spectrum > spectrum > ag_g, analysis > response_spectrum > spectrum > soil_class
  - retrofit_seismic_settings: retrofit > seismic_action > spectrum > ag_g, retrofit > seismic_action > spectrum > soil_class, retrofit > seismic_action > behaviour_factor > q
```

## Exit codes

| Code | Status in `results.json` | Meaning |
|---|---|---|
| 0 | `done` | The run is complete. |
| 1 | `failed` | An error during the calculation. `message` holds the error. |
| 2 | `refused` | The project file was refused (problems in the file, or a file that cannot be read), or `--out` holds a saved run and `--resume` was not given. Nothing was calculated. |
| 3 | `incomplete` | Values are missing and have no default. Nothing was calculated; `missing` lists them. |
| 4 | `needs_person` | The run reached a question that only a person can answer. |

Two more statuses are written by `run_project` (below): `stopped` (time limit) and `cancelled`. The server of the
web page adds `interrupted` for a run that was going on when the server stopped.

## The run folder

A batch run writes the same files as a console run (see [Output files](outputs.md)), plus:

- `results.json`: the run and its results, as data;
- `progress.jsonl`: one line per event while the run goes on.

`run_project` adds `run.log`, everything ARCOPY printed.

## results.json

`results.json` is written in the run folder at the end of every batch run, also when the project is refused or the
run fails. (When `--out` holds a saved run and `--resume` is not given, the folder and its `results.json` are left
as they are.) It has four keys:

```json
{
  "format": "arcopy-results",
  "format_version": 1,
  "run": {"status": "done", "exit_code": 0, "...": "..."},
  "results": {"summary": [], "tables": [], "figures": [], "documents": [], "project_as_run": [], "model": {}}
}
```

Open it in the web page (step Results, **Open a results.json…**) to see the 11 result pages.

### Part `run`

| Key | What it holds |
|---|---|
| `status`, `exit_code` | See [Exit codes](#exit-codes). |
| `message` | Empty when the run is done; otherwise why it stopped (the list of problems, the missing values, the error). |
| `project_file`, `project_sha256` | The project file (full path) and its SHA-256 checksum. |
| `run_folder` | The run folder (full path). |
| `missing` | The missing values: a list of `{"input", "places"}`, for example `{"input": "spectrum", "places": ["analysis > response_spectrum > spectrum > ag_g"]}`. |
| `defaults_used` | The defaults used: a list of `{"place", "value"}`, for example `{"place": "analysis > modal > modes", "value": 3}`. |
| `inputs_read` | The input groups that the run read, in the order of the run. |
| `steps_done` | The steps finished in this run, among the 12: `model`, `loads`, `static`, `ec2`, `nvm`, `modal`, `rsa`, `th`, `perf`, `retrofit_search`, `retrofit_select`, `report`. |
| `started`, `finished`, `duration_s` | Times (ISO 8601 with the time zone) and the duration in seconds. |
| `arcopy_version`, `python` | The versions of ARCOPY and Python. |
| `command` | The options of the command line. |

### Part `results`

Every table of every CSV and Excel file of the run folder is copied into `results.json` (all sheets, all rows). The
project files of the run are not tables of results, and the saved steps (`_checkpoints/`) are left out.

| Key | What it holds |
|---|---|
| `summary` | The key numbers. Each is `{"name", "label", "value", "unit", "source"}`; `source` is the cell it comes from: `{"file", "sheet", "row", "column"}` (`row` counts from 0; `scale` when the value was converted, for example N to kN). A count of failing members has `{"file", "sheet", "column", "count": "FAIL"}` instead. |
| `tables` | Every table: `{"name", "file", "sheet", "columns", "rows"}`. `rows` is a list of rows; a cell is a number, a text, `true`/`false`, or `null` for an empty cell. `name` is the file without its extension, plus `/sheet` when the Excel file has more than one sheet. |
| `figures` | Every figure: `{"file", "title"}` (the real title of the figure). |
| `documents` | The Word reports: `{"file", "kind", "bytes"}`. |
| `project_as_run` | The project files of the run (`project_<name>.yaml` and `.xlsx`). |
| `model` | ARCOPY's frame: `nodes` (`id`, `x`, `y` in m), `elements` (`id`, `i`, `j`, `type`), `storey_heights`, `bay_lengths` (m), `walls` (`bay`, `storey`, `thickness_mm`). The numbers are those of the tables. |

`results` is empty when the run was refused or incomplete.

The names of the key numbers in `summary`, when the run has the step that gives them:

| Name | Value |
|---|---|
| `T1`, `T2`, `T3` | Periods of the first three modes [s]. |
| `modal_mass_ratio` | Effective modal mass of the modes computed (cumulative ratio). |
| `max_static_drift_ratio`, `max_static_drift_combination` | Largest storey drift ratio of the static combinations, and its combination. |
| `ec2_max_eta_static`, `ec2_max_eta_member_static`, `ec2_failing_members_static` | Largest EC2 utilisation before the retrofit (static ULS combinations), its member, and the number of failing members. |
| `ec2_max_eta_seismic`, `ec2_max_eta_member_seismic`, `ec2_failing_members_seismic` | The same with the seismic combinations too. |
| `ec2_max_eta_after`, `ec2_max_eta_member_after`, `ec2_failing_members_after` | The same after the retrofit. |
| `walls_max_shear_utilization`, `walls_max_shear_panel`, `walls_bar_rules_not_met`, `walls_steel_per_concrete` | The existing walls with their bars given: the largest shear utilisation VEd/VRd and its panel, the rules of the bars not met, and the kilograms of bars and ties per m³ of concrete of all the panels (row All panels of the sheet Quantities) [kg/m3]. |
| `ec8_max_dls_utilization`, `ec8_max_theta` | Largest damage-limitation utilisation (EN 1998-1 4.4.3.2) and largest θ (4.4.2.2). |
| `rsa_base_shear` | Base shear of the response spectrum analysis [kN]. |
| `retrofit_strategy`, `retrofit_wall_panels`, `retrofit_jacketed_members`, `retrofit_cost_walls`, `retrofit_cost_jackets`, `retrofit_cost_total`, `retrofit_drift_utilization`, `retrofit_max_eta`, `retrofit_feasible` | The selected retrofit strategy (first row of the five best). |
| `performance_…` | One item per line of the performance summary (sheet Global_Summary). |

Two items of the example run:

```json
{"name": "T1", "label": "Period of mode 1", "value": 0.3705919992402903, "unit": "s",
 "source": {"file": "modal_periods.csv", "sheet": null, "row": 0, "column": "Period [s]"}}
```

```json
{"name": "rsa_base_shear", "label": "Base shear of the response spectrum analysis", "value": 323.7512462561572,
 "unit": "kN", "source": {"file": "response_spectrum_results.xlsx", "sheet": "Base_Shear_Combined", "row": 0,
 "column": "Combined Base Shear [N]", "scale": 0.001}}
```

## progress.jsonl

One JSON object per line, written while the run goes on. `t_s` is the time in seconds since the start.

| Event | Keys | When |
|---|---|---|
| `start` | `steps`: the 12 steps, each `{"step", "label"}` | The run starts. |
| `step` | `step`, `index`, `of`, `label` | A step starts. |
| `loaded` | `step`, `index`, `of`, `label` | A saved step is reused (`--resume`). |
| `done` | `step`, `index`, `of`, `label` | A step is finished. |
| `detail` | `step`, `k`, `n`, `text` | Inside a step: k of n (the trials of the retrofit search). |
| `end` | `status`, `message` | The run is over. |

Lines of the example run:

```
{"event": "step", "step": "model", "index": 1, "of": 12, "label": "Design data, geometry, shear walls, sections, materials", "t_s": 0.02}
{"event": "done", "step": "model", "index": 1, "of": 12, "label": "Design data, geometry, shear walls, sections, materials", "t_s": 1.29}
{"event": "detail", "step": "retrofit_search", "k": 1, "n": 30, "text": "trial 1: no new wall, cost 13,090, feasible", "t_s": 13.2}
{"event": "end", "status": "done", "message": "", "t_s": 38.43}
```

A program that follows a run reads the file again from time to time and uses the complete lines only (the last
line may still be written).

## From Python: run_project

`run_project` runs ARCOPY in batch mode in its own process and returns `results.json` as a dictionary. An error,
a stop or the memory of a run never touch your Python session. This is what the server of the web page uses.

```python
import sys
sys.path.insert(0, "frame_app")          # in the folder ARCOPY Studio: the folder of framekit
from framekit.run import run_project

result = run_project("help/example_frame.json", "my_run", on_progress=print)
print(result["run"]["status"])
for item in result["results"].get("summary", []):
    print(item["label"], item["value"], item["unit"])
```

```
run_project(project_file, out_dir=None, on_progress=None, timeout_s=None, cancel=None, resume=False,
            python=None, poll_s=0.2, name=None)
```

| Argument | What it does |
|---|---|
| `project_file` | The project file. |
| `out_dir` | The run folder. Default: a new folder next to `main.py`, named after the project file. |
| `on_progress` | A function called with each event of `progress.jsonl` (a dictionary), in order, while the run goes on. |
| `timeout_s` | Stop the run after this time in seconds (status `stopped`). |
| `cancel` | An object with `is_set()`, such as `threading.Event`: when it is set, the run is stopped (status `cancelled`). |
| `resume` | Continue the saved run of `out_dir`, instead of refusing a folder that holds one. |
| `python` | The Python to use for the run (default: the one that calls `run_project`). |
| `poll_s` | How often the progress file is read, in seconds. |
| `name` | The name of the run in its files and reports (default: the name of `out_dir`). |

The value returned is always a dictionary with the keys of `results.json`, also when the run is refused, stopped or
cancelled. A folder that holds a saved run is refused (status `refused`) and left untouched, unless `resume=True`.
