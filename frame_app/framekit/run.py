"""run_project: one ARCOPY run, with nobody at the keyboard, for the web server or a script.

    from framekit.run import run_project
    result = run_project("help/example_frame.json", "runs/example", on_progress=print)
    result["run"]["status"]      # done, refused, incomplete, needs_person, failed, stopped, cancelled
    result["results"]["summary"] # the key numbers; result["results"]["tables"]: every table

The run is main.py in batch mode (python main.py file --batch --out folder) in its own process: an error, a stop or
the memory of a run never touch the caller. The run folder holds the results (the files of ARCOPY), results.json,
progress.jsonl and run.log (what ARCOPY printed).
"""
import json
import os
import subprocess
import sys
import time

STUDIO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAIN = os.path.join(STUDIO, "main.py")


def _free_folder(path):
    out, k = path, 2
    while os.path.exists(out):
        out, k = f"{path}_{k}", k + 1
    return out


def _now():
    import datetime
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def run_project(project_file, out_dir=None, on_progress=None, timeout_s=None, cancel=None, resume=False,
                python=None, poll_s=0.2, name=None):
    """Runs ARCOPY on `project_file` and returns results.json as a dict.

    out_dir      run folder (default: a new folder next to main.py named after the project file)
    on_progress  function called with every event of progress.jsonl (dict), in order, while the run goes on
    timeout_s    the run is stopped after this time (status "stopped")
    cancel       an object with is_set() (threading.Event): when set, the run is stopped (status "cancelled")
    resume       continue the saved run of out_dir instead of refusing a folder that holds one
    name         the name of the run in its files and reports (default: the name of out_dir)
    """
    project_file = os.path.abspath(project_file)
    if out_dir is None:
        out_dir = _free_folder(os.path.join(STUDIO, os.path.splitext(os.path.basename(project_file))[0]))
    out_dir = os.path.abspath(out_dir)
    saved = os.path.join(out_dir, "_checkpoints")
    if not resume and os.path.isdir(saved) and os.listdir(saved):
        # a folder that holds a saved run is left as it is (its results.json too)
        return {"format": "arcopy-results", "format_version": 1, "results": {},
                "run": {"status": "refused", "exit_code": 2, "project_file": project_file, "run_folder": out_dir,
                        "message": f"{out_dir} has a saved run: continue it (resume) or give another folder."}}
    os.makedirs(out_dir, exist_ok=True)
    cmd = [python or sys.executable, MAIN, project_file, "--batch", "--out", out_dir] + (["--resume"] if resume else []) \
        + (["--name", str(name)] if name else [])
    env = dict(os.environ, MPLBACKEND="Agg", PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    progress_path = os.path.join(out_dir, "progress.jsonl")
    results_path = os.path.join(out_dir, "results.json")
    if os.path.exists(progress_path):
        os.remove(progress_path)                      # the events of an earlier run in this folder (--resume)
    t0, started = time.time(), _now()
    seen, ended_by = 0, None
    with open(os.path.join(out_dir, "run.log"), "w", encoding="utf-8") as log:
        proc = subprocess.Popen(cmd, cwd=STUDIO, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT)

        def new_events():
            nonlocal seen
            if not os.path.exists(progress_path):
                return
            with open(progress_path, encoding="utf-8") as fh:
                lines = fh.read().split("\n")
            complete = lines[:-1]                     # the last part may still be written
            for line in complete[seen:]:
                if line.strip() and on_progress is not None:
                    try:
                        on_progress(json.loads(line))
                    except ValueError:
                        pass
            seen = len(complete)

        while proc.poll() is None:
            new_events()
            if timeout_s is not None and time.time() - t0 > timeout_s:
                ended_by = "stopped"
            elif cancel is not None and cancel.is_set():
                ended_by = "cancelled"
            if ended_by:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                break
            time.sleep(poll_s)
        new_events()
    code = proc.returncode
    result = None
    if os.path.exists(results_path):
        try:
            with open(results_path, encoding="utf-8") as fh:
                result = json.load(fh)
        except ValueError:
            result = None
        if result is not None and result.get("run", {}).get("started", "") < started:
            result = None                             # results.json of an earlier run in this folder
    if ended_by or result is None:
        # the process could not write its own record: stopped, cancelled, or ended before it wrote anything
        try:
            with open(os.path.join(out_dir, "run.log"), encoding="utf-8") as fh:
                tail = fh.read()[-1500:]
        except OSError:
            tail = ""
        status = ended_by or "failed"
        message = {"stopped": f"stopped after {timeout_s} s (time limit)", "cancelled": "cancelled",
                   "failed": "ARCOPY ended without results.json"}[status]
        result = {"format": "arcopy-results", "format_version": 1,
                  "run": {"status": status, "exit_code": code, "message": message, "log_tail": tail,
                          "project_file": project_file, "run_folder": out_dir, "started": started,
                          "finished": _now(), "duration_s": round(time.time() - t0, 1)},
                  "results": {}}
        with open(results_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1, ensure_ascii=False)
        with open(progress_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"event": "end", "status": status, "message": message,
                                 "t_s": round(time.time() - t0, 2)}) + "\n")
        if on_progress is not None:
            on_progress({"event": "end", "status": status, "message": message})
    return result
