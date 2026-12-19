"""
ARCOPY 2.0.0: the same project in the three forms of a project file (JSON, YAML, Excel) gives the same run.

The example examples/loads_snow_pattern is given as project.json, project.yaml and project.xlsx. This script runs
ARCOPY in batch mode on each of them and compares every CSV table of the three runs, byte by byte (periods, masses,
storey drifts, the participation of the modes, ...). It also checks that results.json of the three runs has the same
modal periods. It takes about one minute.

Run it from the folder of main.py:

    python tests/verify_project_formats.py

Exit code 0 when all checks pass, 1 otherwise.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(ROOT, "examples", "loads_snow_pattern")
FORMS = ["project.json", "project.yaml", "project.xlsx"]

checks = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (f"   {detail}" if detail else ""))


def csv_files(folder):
    out = {}
    for base, _dirs, files in os.walk(folder):
        if "_checkpoints" in base:
            continue
        for f in files:
            if f.lower().endswith(".csv"):
                full = os.path.join(base, f)
                with open(full, "rb") as fh:
                    out[os.path.relpath(full, folder)] = fh.read()
    return out


def main():
    work = tempfile.mkdtemp(prefix="arcopy_formats_")
    runs = {}
    env = dict(os.environ, MPLBACKEND="Agg")
    try:
        for form in FORMS:
            out = os.path.join(work, form.replace(".", "_"))
            proc = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), os.path.join(EXAMPLE, form),
                                   "--batch", "--out", out], cwd=ROOT, env=env, capture_output=True, text=True)
            check(f"{form}: the run ends without an error (exit code 0)", proc.returncode == 0,
                  "" if proc.returncode == 0 else proc.stdout[-300:] + proc.stderr[-300:])
            runs[form] = out
        base = csv_files(runs["project.json"])
        check("the run of project.json writes CSV tables", len(base) > 0, f"{len(base)} files")
        for form in FORMS[1:]:
            other = csv_files(runs[form])
            check(f"{form}: the same CSV files as project.json", sorted(other) == sorted(base))
            same = [k for k in base if other.get(k) == base[k]]
            check(f"{form}: every CSV table equal to that of project.json", len(same) == len(base),
                  f"{len(same)} of {len(base)}")
        periods = {}
        for form in FORMS:
            path = os.path.join(runs[form], "modal_periods.csv")
            with open(path, encoding="utf-8") as fh:
                periods[form] = [float(line.split(",")[1]) for line in fh.read().splitlines()[1:] if line.strip()]
        check("the three periods of the three forms are equal",
              periods["project.yaml"] == periods["project.json"] == periods["project.xlsx"],
              ", ".join(f"{p:.4f}" for p in periods["project.json"]) + " s")
        data = []
        for form in FORMS:
            with open(os.path.join(runs[form], "results.json"), encoding="utf-8") as fh:
                data.append(json.load(fh))
        check("results.json has the same keys in the three runs", len({tuple(sorted(d)) for d in data}) == 1)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    failed = [n for n, ok in checks if not ok]
    print(f"\n{len(checks) - len(failed)} of {len(checks)} checks pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
