# Getting started

This page installs ARCOPY, runs the example and shows where the results go.

## What you need

- Python 3.12. On Windows exactly 3.12: OpenSeesPy 3.8 for Windows does not load in Python 3.13 or 3.14 (the error
  is "DLL load failed while importing opensees"). On Linux, Python 3.12 or newer (the Docker image uses 3.12).
- The packages of [`requirements.txt`](../requirements.txt): OpenSeesPy, NumPy, pandas, Matplotlib, Pillow,
  openpyxl, PyYAML, XlsxWriter, python-docx, Optuna, FastAPI and Uvicorn. FastAPI and Uvicorn are used only by the
  server of the web page; Optuna only by the Bayesian retrofit search.
- For the web page: Chrome or Edge. The page needs no installation.

All commands on this page are typed in the folder `ARCOPY Studio`, the folder that holds `main.py`.

## Install with Anaconda (recommended on Windows)

Open the **Anaconda Prompt** (not the Spyder console) and type:

```
conda create -n arcopy python=3.12
conda activate arcopy
cd "C:\path\to\ARCOPY Studio"
pip install -r requirements.txt
```

You do this once. Every time you come back, type `conda activate arcopy` first: the line then starts with
`(arcopy)`. This was tested on Windows with Anaconda in December 2026: the example gave the same numbers as the
reference run.

If you work in Spyder, Spyder must use the same Python. Install Spyder in the environment (`conda install spyder`
after `conda activate arcopy`) and start it from there with `spyder`. The Spyder of the Anaconda base environment
runs another Python (often 3.13 or 3.14), where OpenSeesPy does not load on Windows. With a Python that is already
3.12, typing `%pip install -r requirements.txt` in its Spyder console and restarting the kernel (menu Consoles >
Restart kernel) works too.

## Install with pip only

With a Python 3.12 from python.org, a virtual environment keeps ARCOPY's packages apart:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS and Linux the second line is `source .venv/bin/activate`, and the command may be `python3` instead of
`python`.

To see that the main packages are there:

```
python -c "import openseespy.opensees, pandas, docx, optuna; print('ARCOPY packages: ok')"
```

If a package is missing, see [Troubleshooting](troubleshooting.md#a-package-is-missing).

## Start ARCOPY Studio

ARCOPY Studio is the web page with ARCOPY behind it, on your computer. On Windows, double-click
`Start ARCOPY Studio.bat` in the folder `ARCOPY Studio`: it uses the environment `arcopy` made above (no need to type
`conda activate`), and the page opens in the browser at `http://127.0.0.1:8765`. Keep its window open while you work;
close it to stop ARCOPY. Elsewhere, or with the pip-only install, type `python main.py --server` in the folder (with
the pip-only install on Windows the launcher can use your Python too: set `ARCOPY_PYTHON` to its `python.exe`).

In the page, build the project in the steps, press **Run ARCOPY** in the step Run, and the results open in the page
at the end. Everything stays in one page: no file to download, run or upload. See [The web page](web-page.md).

The sections below run ARCOPY without the page: in the console, in Spyder or in batch mode.

## Run the example

The folder `help` holds one example, `help/example_frame.json`: a frame with 3 storeys (4.5, 3.2, 3.2 m) and 2 bays (6.0 and
4.5 m), an existing building (EN 1998-3, knowledge level KL2), from the first analysis to the retrofit report. Its
time history uses the El Centro record that comes with ARCOPY (`records/elcentro.txt`, values in g, time step
0.02 s), as the earlier ARCOPY versions did.

From the Anaconda Prompt or a terminal:

```
python main.py help/example_frame.json
```

From a prompt, the figures open in windows and the run waits each time until you close them. To run without
windows, use batch mode: `python main.py help/example_frame.json --batch --out example_run` (the figures are saved as
files, and the results go to the folder `example_run`).

In Spyder: open `main.py`, press Run, and type `help/example_frame.json` at the first question
(`Run name / folder [...]`). Typing `help` there says where the example is; the folders of the program (`help`,
`records`, `docs`, `frame_app`, `runs`) are not accepted as run names.

Nothing else is asked, because the example file holds every input. The run takes about a minute. ARCOPY prints
what it does, step by step, and saves its progress after each of the 12 steps.

With your own project file it is the same: `python main.py my_project.json` (or `.yaml`, `.xlsx`). When the file
misses a value, ARCOPY asks it in the console. To run with nobody at the keyboard, use
[batch mode](batch-and-results.md).

## Where the results go

A run started from a project file writes everything in a new folder next to `main.py`, named after the file:
`example_frame/` for the example. If that folder exists already, the next run goes to `example_frame_2/`, then
`example_frame_3/`, and so on.

The folder holds:

- `report/`: the Word report of the assessment and the retrofit (`retrofit_report.docx`), the explained choice
  of the retrofit (`retrofit_selection_explained.docx`) and the tables of the report (`retrofit_report_data.xlsx`);
- the Excel and CSV tables of every step: Eurocode 2 checks, periods and modal participation, response spectrum
  results, storey drifts, seismic checks of members and storeys, performance summary, retrofit search and the
  five best strategies;
- `figures/`: every figure of the run, as PNG files;
- `project_example_frame.yaml` and `project_example_frame.xlsx`: the project as it was run (you can edit them and
  run them again);
- `_checkpoints/`: the saved steps.

[Output files](outputs.md) describes every file, with its sheets and columns.

## Continue or restart a run

Start ARCOPY without a file:

```
python main.py
```

The first question lists the runs that have saved steps. Type the name of one (for example `example_frame`).
ARCOPY shows its 12 steps and offers:

- Enter: continue from the first step not done (or reload the results when all steps are done);
- a step number: restart from that step (the earlier steps are reused);
- `n`: start a new model (the old saved steps are archived).

## Next steps

- Build your own frame and run it in ARCOPY Studio: [The web page](web-page.md).
- Learn the parts of a project file: [The project file](project-file.md).
- Run ARCOPY from a script or from the page: [Batch mode and results.json](batch-and-results.md).
