# Troubleshooting

## Spyder console or Anaconda Prompt?

Commands such as `python main.py help/example_frame.json` are typed in the **Anaconda Prompt** (or a terminal), in the
folder `ARCOPY Studio`. The Spyder console is a Python console: there, `python main.py` is not a command.

| What you want | Where |
|---|---|
| A run with questions (console mode) | Spyder: open `main.py`, press Run, type the project file at the first question. Or the Anaconda Prompt: `python main.py my_project.json`. |
| A batch run | The Anaconda Prompt: `python main.py my_project.json --batch --out my_run`. |
| The server of the web page (ARCOPY Studio) | A double-click on `Start ARCOPY Studio.bat`, or the Anaconda Prompt: `python main.py --server`. It keeps running until you press Ctrl+C. Do not start it in the Spyder console: the console runs its own event loop, so the server may fail to start there, and it would block the console. |
| Install a package | The Anaconda Prompt: `pip install …` in the active environment. Or the Spyder console: `%pip install …`, then restart the kernel. |

Other things to know about Spyder:

- **Spyder keeps modules in memory.** If you have two ARCOPY folders, `main.py` notices a `framekit` loaded from
  the other folder and loads it again from its own folder (it prints a line about it). After you update ARCOPY,
  restart the kernel (menu Consoles > Restart kernel) to be sure.
- **Packages installed with `%pip`** are used only after a restart of the kernel.
- **Spyder must use the Python where the packages are.** If `import openseespy` fails in Spyder but works in the
  Anaconda Prompt, Spyder runs another Python. Install Spyder in the `arcopy` environment (see
  [Getting started](getting-started.md#install-with-anaconda-recommended-on-windows)). On Windows that Python must
  be 3.12: in the Spyder console, `import sys; sys.version` shows which one Spyder runs.

## DLL load failed while importing opensees

On Windows, ARCOPY stops at the start with:

```
OpenSeesPy could not be loaded: DLL load failed while importing opensees: The specified module could not be found.
   OpenSeesPy for Windows works only with Python 3.12, and this Python is 3.14.
```

OpenSeesPy 3.8 for Windows is built for Python 3.12 only. With Python 3.13 or 3.14 (for example the base
environment of a recent Anaconda), `pip` installs it without complaint, but it cannot be loaded. Make an environment
with Python 3.12 once, in the Anaconda Prompt, in the folder `ARCOPY Studio`:

```
conda create -n arcopy python=3.12
conda activate arcopy
pip install -r requirements.txt
```

Then type `conda activate arcopy` first each time you open the Anaconda Prompt. The line starts with `(arcopy)`
when the environment is active.

The same message with Python 3.12 means that OpenSeesPy is damaged in that environment. Install it again:
`python -m pip install --force-reinstall openseespy`.

## Figure windows in the Anaconda Prompt

A run with questions (console mode) started from the Anaconda Prompt opens the figures in windows, and the run waits
each time until you close them. From the prompt, use batch mode instead: the figures are saved as files, no window
opens, and nothing is asked.

```
python main.py help/example_frame.json --batch --out example_run
```

In Spyder (default settings) the figures go to the Plots pane.

## The port is in use

When ARCOPY Studio is already running (started earlier, in another window), a second start says so, opens its page
on a new project (the project you had is kept: Restore it) and ends:

```
ARCOPY Studio is already running at http://127.0.0.1:8765/ (started in another window). The page opens in the browser, on a new project.
```

When another program uses the port, ARCOPY Studio stops with:

```
ARCOPY Studio server: port 8765 is used by another program. Start ARCOPY Studio on another port:
    python main.py --server --port 8800
```

The page then opens at `http://127.0.0.1:8800` (with the launcher: `"Start ARCOPY Studio.bat" --port 8800`). The
button Continue in ARCOPY Studio of a page opened from the disk goes to port 8765 only: on another port, open the
project there with **Open…**.

## Start ARCOPY Studio.bat closes at once, or says that "arcopy" was not found

The launcher looks for the conda environment `arcopy` where conda says and in the usual places of Anaconda and
Miniconda (`C:\anaconda3`, `%USERPROFILE%\anaconda3`, `%USERPROFILE%\miniconda3`, …). When it is not found, make it
once (README, Install), or set `ARCOPY_PYTHON` to the `python.exe` to use (System settings > Environment variables).
When ARCOPY Studio stops with an error, the window stays open with the lines that say why; the messages are those of
`python main.py --server` (for example "DLL load failed" above).

If the page says that ARCOPY Studio is not started, check that its window is still open, and use the page at
`http://127.0.0.1:8765` (Continue in ARCOPY Studio goes there), not the file on the disk.

## A package is missing

When ARCOPY needs a package that is not installed, it says which one, for example:

```
The Python package 'openpyxl' is not installed. Install it by typing in the Spyder console:
       %pip install openpyxl
```

In the Anaconda Prompt, activate the environment and install all the packages at once:

```
conda activate arcopy
pip install -r requirements.txt
```

`python -m pip install -r requirements.txt` makes sure that pip installs into the same Python that runs ARCOPY.

Particular cases:

- **Optuna** is needed only by the Bayesian (smart) retrofit search. Without it, the console offers the screening
  search instead; a batch run stops with exit code 4. Install it, or set `retrofit.search_method` to `screening`.
- **FastAPI and Uvicorn** are needed only by the server: `pip install fastapi uvicorn`.
- **openpyxl** is needed for Excel project files. Without it ARCOPY still writes the YAML project file.
- **OpenSeesPy** does not install or does not load: OpenSeesPy publishes its packages for a limited set of Python
  versions. Create the environment with Python 3.12 as in [Getting started](getting-started.md) (see
  [DLL load failed while importing opensees](#dll-load-failed-while-importing-opensees)), and the
  [OpenSeesPy installation page](https://openseespydoc.readthedocs.io/en/latest/src/installation.html).

## Windows paths

- **Spaces.** The folder `ARCOPY Studio` has a space in its name. Put quotes around a path with spaces:
  `cd "C:\Users\me\Documents\ARCOPY Studio"`.
- **Paths in a JSON project file.** In JSON a backslash must be doubled: `"C:\\data\\record.txt"`. Forward
  slashes work too and are simpler: `"C:/data/record.txt"`. In YAML, use forward slashes or single quotes.
- **Relative paths.** The project file is looked for in the folder of `main.py` and in the folder where you typed
  the command. `--out` starts from the folder where you typed the command. A record file is looked for as written,
  next to the project file, and in the folder of ARCOPY (next to `main.py`).
- **Files open in Excel.** Windows does not let a program write a file that is open in Excel. Close the Excel
  files of a run folder before you run or continue that run.

## Record files of the time history

| Message | What to do |
|---|---|
| `analysis > time_history > records > 1: file not found: …` | ARCOPY looks for the file as written, then next to the project file, then in the folder of ARCOPY (next to `main.py`, where `records/elcentro.txt` is). Put the record next to the project file and write only its name, or give the full path. |
| `… has no acceleration values that ARCOPY can read (one number per line, or numbers separated by spaces or commas)` | The file must hold only numbers, with the same number of values on every line. Remove the header lines (for example the four header lines of a PEER `.AT2` file, after you note the time step `DT` in them). A PEER file whose last line is shorter must have its values one per line. In the step Analysis of the page, the line under the record says which line of the file is the problem. |
| `analysis > time_history: no record.` | The time history is on but no record is given: add a record, or set `analysis.time_history.run` to `false`. |

Also check:

- `dt_s` is the time step of the record, in seconds, as written in its source.
- `unit` is `g` when the values are fractions of g, `m/s2` when they are accelerations in m/s². A wrong unit scales
  the whole analysis by 9.81.
- In the page, the line under each record shows the number of values, the duration and the peak as ARCOPY reads
  them: a duration or a peak far from what you expect usually means a wrong time step or unit.
- With the server, the page sends the file of each record with the project (choose it in the step Analysis or in
  the step Run). El Centro (`records/elcentro.txt`) comes with ARCOPY and needs no file.

## Other messages

| Situation | What to do |
|---|---|
| A batch run stops with exit code 3 | Values are missing and have no default. The message and `results.json` (`run.missing`) list them. Add them to the project file. |
| A batch run stops with exit code 2 and says the folder has a saved run | Add `--resume` to continue that run, or give another `--out` folder. |
| The project file is refused with a list of problems | Each line gives the place in the file (or the Excel cell). See the [project file reference](project-file-reference.md) for the allowed values. |
| A warning about a name that ARCOPY does not know | Usually a misspelled key: ARCOPY ignores it and goes on. Correct the name, or the value is not used. |
| A `.yaml` file does not open in the web page | The page reads YAML with a small library that it loads from the internet (cdnjs). Without internet, open a `.json` file, or run the `.yaml` file in ARCOPY directly. |
| The result pages show no figures | The figures are files of the run folder. The page shows them when it is served by the ARCOPY server; a `results.json` opened from the disk lists them only. |

If something else goes wrong, keep the run folder (with `run.log` or the console output) and the project file:
they are what is needed to find the cause.
