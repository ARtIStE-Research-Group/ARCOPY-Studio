"""The results of a run as data: part "results" of results.json (format arcopy-results, version 1).

    results = {
      "summary":   [{"name", "label", "value", "unit", "source": {"file", "sheet", "row", "column"}}, ...],
      "tables":    [{"name", "file", "sheet", "columns": [...], "rows": [[...], ...]}, ...],
      "figures":   [{"file", "title"}, ...],
      "documents": [{"file", "kind", "bytes"}, ...],
      "project_as_run": [file, ...],
      "model": {"nodes", "elements", "storey_heights", "bay_lengths", "walls"}     (batch runs, see model_data)
    }

Every table of every CSV and Excel file of the run folder is copied (all sheets, all rows); a cell that is not a
number, a text or yes/no becomes text; an empty cell or NaN becomes null. The summary only points at cells of
these tables (row = position in the table, from 0), so every number of the summary can be found in its file.
"""
import datetime
import json
import math
import os

import numpy as np
import pandas as pd

TABLE_TYPES = (".csv", ".xlsx")
SKIP_DIRS = {"_checkpoints"}


def _cell(v):
    if v is None:
        return None
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        v = float(v)
        return None if math.isnan(v) or math.isinf(v) else v
    if isinstance(v, (datetime.date, datetime.datetime, pd.Timestamp)):
        return str(v)
    if isinstance(v, str):
        return v
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return str(v)


def _table(df):
    return [str(c) for c in df.columns], [[_cell(v) for v in row] for row in df.itertuples(index=False, name=None)]


def _files(folder, exts):
    out = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            if f.lower().endswith(exts):
                out.append(os.path.relpath(os.path.join(root, f), folder).replace(os.sep, "/"))
    return out


def model_data(geom, nodes, elements, walls=None, wall_tw_mm=None):
    """ARCOPY's frame as data (part "model" of results.json), so that the result pages draw the frame that ARCOPY
    analysed, with ARCOPY's numbers of nodes and members (the numbers of the tables): node x, y [m]; member i, j,
    type; the storey heights and bay lengths [m]; the existing wall panels (bay, storey, thickness [mm])."""
    out_walls = []
    for w in walls or []:
        tw = getattr(w, "tw_mm", None)
        out_walls.append({"bay": int(w.bay_left), "storey": int(w.floor_top),
                          "thickness_mm": float(tw if tw is not None else (wall_tw_mm or 0.0))})
    return {
        "nodes": [{"id": int(n), "x": float(xy[0]), "y": float(xy[1])} for n, xy in sorted(nodes.items())],
        "elements": [{"id": int(e), "i": int(v[0]), "j": int(v[1]), "type": str(v[2])}
                     for e, v in sorted(elements.items())],
        "storey_heights": [float(h) for h in geom.heights],
        "bay_lengths": [float(b) for b in geom.bay_lengths],
        "walls": out_walls,
    }


def read_tables(folder):
    """Every table of the run folder (the project files as run are not results). A table is named by its file without
    the extension, and its sheet; when a CSV and an Excel file have the same name, the extension stays in the name."""
    tables = []
    for rel in _files(folder, TABLE_TYPES):
        if os.path.basename(rel).startswith("project_"):
            continue
        path = os.path.join(folder, rel)
        stem = os.path.splitext(rel)[0]
        if rel.lower().endswith(".csv"):
            sheets = {None: pd.read_csv(path)}
        else:
            sheets = pd.read_excel(path, sheet_name=None)
        for sheet, df in sheets.items():
            columns, rows = _table(df)
            name = stem if sheet is None or len(sheets) == 1 else f"{stem}/{sheet}"
            tables.append({"name": name, "file": rel, "sheet": sheet, "columns": columns, "rows": rows})
    files_of = {}
    for t in tables:
        files_of.setdefault(os.path.splitext(t["file"])[0], set()).add(t["file"])
    for t in tables:
        stem = os.path.splitext(t["file"])[0]
        if len(files_of[stem]) > 1:          # x.csv and x.xlsx: "x.csv", "x.xlsx" (or "x.xlsx/sheet")
            t["name"] = t["file"] if t["name"] == stem else f'{t["file"]}/{t["sheet"]}'
    return tables


# ------------------------------------------------------------------ summary: the key numbers, each with its cell
def _find(tables, file, sheet=None):
    for t in tables:
        if t["file"] == file and (sheet is None or t["sheet"] == sheet):
            return t
    return None


def _col(t, *names):
    if t is None:
        return None
    low = {c.strip().lower(): c for c in t["columns"]}
    for n in names:
        if n.lower() in low:
            return low[n.lower()]
    return None


def _item(name, label, t, row, col, unit="", scale=1.0):
    v = t["rows"][row][t["columns"].index(col)]
    if isinstance(v, (int, float)) and not isinstance(v, bool) and scale != 1.0:
        v = v * scale
    return {"name": name, "label": label, "value": v, "unit": unit,
            "source": {"file": t["file"], "sheet": t["sheet"], "row": row, "column": col,
                       **({"scale": scale} if scale != 1.0 else {})}}


def _combinations(t):
    """Which combinations a member table holds, from its column Combination."""
    c = _col(t, "Combination")
    names = {str(r[t["columns"].index(c)]) for r in t["rows"]} if c else set()
    seis = any(n.upper().startswith("SEIS") for n in names)
    stat = any(not n.upper().startswith("SEIS") for n in names)
    return ("static ULS and seismic combinations" if seis and stat else
            "seismic combination G + ψ2·Q ± E" if seis else "static ULS combinations")


def _argmax(t, col, absolute=False):
    best, i_best = None, None
    for i, r in enumerate(t["rows"]):
        v = r[t["columns"].index(col)]
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            v = abs(v) if absolute else v
            if best is None or v > best:
                best, i_best = v, i
    return i_best


def summary(tables):
    out = []
    t = _find(tables, "modal_periods.csv")
    c = _col(t, "Period [s]")
    if c:
        for i in range(min(len(t["rows"]), 3)):
            out.append(_item(f"T{i + 1}", f"Period of mode {i + 1}", t, i, c, "s"))
    t = _find(tables, "modal_participation.csv")
    c = _col(t, "Cum_mass_ratio")
    if c and t["rows"]:
        out.append(_item("modal_mass_ratio", "Effective modal mass of the modes computed", t, len(t["rows"]) - 1, c, "-"))
    t = _find(tables, "story_drifts.csv")
    c = _col(t, "MaxDriftRatio")
    if c and t["rows"]:
        i = _argmax(t, c, absolute=True)
        if i is not None:
            out.append(_item("max_static_drift_ratio", "Largest storey drift ratio, static combinations", t, i, c, "-"))
            cc = _col(t, "Combination")
            if cc:
                out.append(_item("max_static_drift_combination", "Combination of the largest static drift", t, i, cc))
    for file, tag, when in (("ec2_worst_utilization.xlsx", "static", "before the retrofit"),
                            ("ec8_seismic_member_checks.xlsx", "seismic", "before the retrofit"),
                            ("ec2_worst_utilization_after_retrofit.xlsx", "after", "after the retrofit")):
        t = _find(tables, file)
        c = _col(t, "eta")
        if c and t["rows"]:
            what = f"{when}, {_combinations(t)}"
            i = _argmax(t, c)
            if i is not None:
                out.append(_item(f"ec2_max_eta_{tag}", f"Largest EC2 utilisation {what}", t, i, c, "-"))
                ce = _col(t, "Element")
                if ce:
                    out.append(_item(f"ec2_max_eta_member_{tag}", f"Member with the largest EC2 utilisation {what}", t, i, ce))
            cp = _col(t, "StaticPass")
            if cp:                                            # ARCOPY's own verdict of every member
                n_fail = sum(1 for r in t["rows"] if str(r[t["columns"].index(cp)]).strip().upper() == "FAIL")
                out.append({"name": f"ec2_failing_members_{tag}", "label": f"Members failing the EC2 checks {what}",
                            "value": n_fail, "unit": "members",
                            "source": {"file": t["file"], "sheet": t["sheet"], "column": cp, "count": "FAIL"}})
    t = _find(tables, "wall_checks.xlsx", "Panels")           # the existing walls (framekit.wall_checks)
    c = _col(t, "Largest utilization")
    if c and t["rows"]:
        i = _argmax(t, c)
        if i is not None:
            out.append(_item("walls_max_shear_utilization", "Largest shear utilisation of the existing wall panels", t, i,
                             c, "-"))
            cp = _col(t, "Panel")
            if cp:
                out.append(_item("walls_max_shear_panel", "Wall panel with the largest shear utilisation", t, i, cp))
    t = _find(tables, "wall_checks.xlsx", "Quantities")
    cs, cp = _col(t, "Steel per concrete (kg/m3)"), _col(t, "Panel")
    if cs and cp and t["rows"]:
        i = next((k for k, r in enumerate(t["rows"]) if r[t["columns"].index(cp)] == "All panels"), None)
        if i is not None:                                     # the last row of the sheet: all the panels together
            out.append(_item("walls_steel_per_concrete", "Steel of the existing walls per m³ of concrete", t, i, cs, "kg/m3"))
    t = _find(tables, "wall_checks.xlsx", "Bars")
    c = _col(t, "Result")
    if c:
        n_bad = sum(1 for r in t["rows"] if str(r[t["columns"].index(c)]).strip().upper() == "NOT OK")
        out.append({"name": "walls_bar_rules_not_met", "label": "Rules of the wall bars not met", "value": n_bad,
                    "unit": "rules", "source": {"file": t["file"], "sheet": t["sheet"], "column": c, "count": "NOT OK"}})
    t = _find(tables, "ec8_seismic_storey_checks.xlsx")
    for col_name, name, label in (("DLS utilization", "ec8_max_dls_utilization", "Largest damage-limitation utilisation (EC8 4.4.3.2)"),
                                  ("theta", "ec8_max_theta", "Largest interstorey drift sensitivity θ (EC8 4.4.2.2)")):
        c = _col(t, col_name)
        if c and t["rows"]:
            i = _argmax(t, c)
            if i is not None:
                out.append(_item(name, label, t, i, c, "-"))
    t = _find(tables, "response_spectrum_results.xlsx", "Base_Shear_Combined")
    c = _col(t, "Combined Base Shear [N]")
    if c and t["rows"]:
        out.append(_item("rsa_base_shear", "Base shear of the response spectrum analysis", t, 0, c, "kN", 1e-3))
    t = _find(tables, "report/retrofit_report_data.xlsx", "Top5")
    if t and t["rows"]:
        for col_name, name, unit in (("Strategy", "retrofit_strategy", ""), ("Wall panels", "retrofit_wall_panels", ""),
                                     ("Jacketed", "retrofit_jacketed_members", ""), ("Walls [EUR]", "retrofit_cost_walls", "EUR"),
                                     ("Jackets [EUR]", "retrofit_cost_jackets", "EUR"), ("Total [EUR]", "retrofit_cost_total", "EUR"),
                                     ("Drift util.", "retrofit_drift_utilization", "-"), ("Max η", "retrofit_max_eta", "-"),
                                     ("Feasible", "retrofit_feasible", "")):
            c = _col(t, col_name)
            if c:
                out.append(_item(name, f"Selected retrofit: {col_name}", t, 0, c, unit))
    t = _find(tables, "performance_summary.xlsx", "Global_Summary")
    cm, cv = _col(t, "Metric"), _col(t, "Value")
    if cm and cv:
        for i, r in enumerate(t["rows"]):
            metric = r[t["columns"].index(cm)]
            if str(metric).strip().lower() == "members failing static ec2":
                continue        # the old label of runs made before 5 December 2026 (it counts the seismic ones too)
            slug = "_".join("".join(ch if ch.isalnum() else " " for ch in str(metric)).split()).lower()
            out.append({**_item("performance_" + slug,
                                f"Performance summary: {metric}", t, i, cv)})
    return out


def _title(rel):
    stem = os.path.splitext(os.path.basename(rel))[0]
    parts = stem.split("_", 1)
    if parts[0].isdigit() and len(parts) > 1:
        stem = parts[1]
    return " ".join(stem.replace("_", " ").split()) or stem


def collect(folder):
    """The part "results" of results.json, from the files of the run folder."""
    if not folder or not os.path.isdir(folder):
        return {}
    tables = read_tables(folder)
    titles = {}
    try:
        with open(os.path.join(folder, "figures", "figures.json"), encoding="utf-8") as fh:
            titles = {"figures/" + x["file"]: x["title"] for x in json.load(fh) if x.get("title")}
    except (OSError, ValueError):
        pass
    figures = [{"file": f, "title": titles.get(f) or _title(f)} for f in _files(folder, (".png", ".svg", ".jpg"))]
    kinds = {".docx": "word", ".pdf": "pdf"}
    documents = [{"file": f, "kind": kinds[os.path.splitext(f)[1].lower()],
                  "bytes": os.path.getsize(os.path.join(folder, f))} for f in _files(folder, tuple(kinds))]
    project = [f for f in _files(folder, (".yaml", ".xlsx", ".json")) if os.path.basename(f).startswith("project_")]
    return {"summary": summary(tables), "tables": tables, "figures": figures, "documents": documents,
            "project_as_run": project}
