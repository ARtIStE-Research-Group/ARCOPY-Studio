"""
Reading an ARCOPY project file (Excel .xlsx or YAML .yaml) as the input of a new run.

main.py asks every input through _P(key, console_question, ...): when a project file is
loaded, Project.value(key, ...) gives the value from the file, built into the same object the
console question returns (Geometry, RCSection, list of Load, ...). When the file does not
contain the value, Project.value returns MISSING and main.py asks the question in the console.

The file is checked when it is loaded (types, ranges, names of load cases and groups) and
every problem is reported with the sheet and row (Excel) or the key (YAML).
"""
import datetime
import os
import re

from framekit.project_file import (FORMAT_VERSION, LIBRARY_COLUMNS, MEMBER_COLUMNS, POSITION_KEYS, READ_VERSIONS,
                                   SECTION_KV, SPECTRUM_NAMES, expand_positions, level_range, position_range)


class ProjectFileError(Exception):
    pass


class _Missing:
    def __repr__(self):
        return "MISSING"

    def __bool__(self):
        return False


MISSING = _Missing()
PROJECT_EXTENSIONS = (".xlsx", ".xlsm", ".yaml", ".yml", ".json")


def is_project_path(text):
    return isinstance(text, str) and text.strip().strip('"').strip("'").lower().endswith(PROJECT_EXTENSIONS)


# ----------------------------------------------------------------------------------------
# value conversion
# ----------------------------------------------------------------------------------------
TRUE = {"y", "yes", "true", "1", "si", "s", "on"}
FALSE = {"n", "no", "false", "0", "off"}


def _empty(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _to_bool(v, where):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and v in (0, 1):
        return bool(v)
    s = str(v).strip().lower()
    if s in TRUE:
        return True
    if s in FALSE:
        return False
    raise ProjectFileError(f"{where}: '{v}' is not yes or no.")


def _to_float(v, where, lo=None, hi=None):
    if isinstance(v, bool):
        raise ProjectFileError(f"{where}: '{v}' is not a number.")
    try:
        x = float(str(v).strip().replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        raise ProjectFileError(f"{where}: '{v}' is not a number.") from None
    if lo is not None and x < lo:
        raise ProjectFileError(f"{where}: {x:g} is smaller than the minimum {lo:g}.")
    if hi is not None and x > hi:
        raise ProjectFileError(f"{where}: {x:g} is larger than the maximum {hi:g}.")
    return x


def _to_int(v, where, lo=None, hi=None):
    x = _to_float(v, where, lo, hi)
    if abs(x - round(x)) > 1e-9:
        raise ProjectFileError(f"{where}: '{v}' is not a whole number.")
    return int(round(x))


def _to_choice(v, where, choices):
    s = str(v).strip()
    for c in choices:
        if s.lower().replace(" ", "") == str(c).lower().replace(" ", ""):
            return c
    raise ProjectFileError(f"{where}: '{v}' is not one of: {', '.join(map(str, choices))}.")


def _to_list(v):
    if isinstance(v, (list, tuple)):
        return list(v)
    if _empty(v):
        return []
    return [p.strip() for p in re.split(r"[;\n]", str(v)) if p.strip()]


def parse_ids(spec, valid, where):
    """'all', 3, '1-3', '1, 3', '2:4' -> sorted list of numbers, all inside `valid`."""
    if isinstance(spec, (datetime.date, datetime.datetime)):
        raise ProjectFileError(f"{where}: Excel turned the value into a date ({spec}). Format the cell as text "
                               f"and write the range again (for example 1-3).")
    if isinstance(spec, (list, tuple)):
        parts = [str(p) for p in spec]
    else:
        s = str(spec).strip().lower()
        if s in ("all", "*", ""):
            return sorted(valid)
        parts = re.split(r"[,;\s]+", s)
    out = set()
    for p in parts:
        if not p:
            continue
        m = re.fullmatch(r"(\d+)\s*(?:-|:|to)\s*(\d+)", p)
        try:
            if m:
                a, b = sorted((int(m.group(1)), int(m.group(2))))
                rng = range(a, b + 1)
            else:
                rng = [int(float(p))]
        except ValueError:
            raise ProjectFileError(f"{where}: '{spec}' is not valid (use all, a number, 1-3 or 1, 3).") from None
        for k in rng:
            if k not in valid:
                raise ProjectFileError(f"{where}: {k} does not exist in this frame (from {min(valid)} to {max(valid)}). "
                                       f"Delete or change this row.")
            out.add(k)
    if not out:
        raise ProjectFileError(f"{where}: no position given.")
    return sorted(out)


# ----------------------------------------------------------------------------------------
# reading the files -> the same nested dictionary as the YAML file
# ----------------------------------------------------------------------------------------
def _set_path(d, path, value):
    """'a.b[2].c' -> d['a']['b'][1]['c'] = value."""
    keys = []
    for part in path.split("."):
        m = re.fullmatch(r"(.+?)\[(\d+)\]", part)
        if m:
            keys += [m.group(1), int(m.group(2)) - 1]
        else:
            keys.append(part)
    cur = d
    for k, nxt in zip(keys[:-1], keys[1:]):
        if isinstance(k, int):
            while len(cur) <= k:
                cur.append({} if not isinstance(nxt, int) else [])
            cur = cur[k]
        else:
            if k not in cur or not isinstance(cur[k], (dict, list)):
                cur[k] = [] if isinstance(nxt, int) else {}
            cur = cur[k]
    last = keys[-1]
    if isinstance(last, int):
        while len(cur) <= last:
            cur.append(None)
    cur[last] = value


def _cell(v):
    if isinstance(v, str):
        v = v.strip()
        return None if v == "" else v
    return v


def _blocks(ws):
    """Blocks of a sheet: a header row (bold first row of a table) and the rows below it, until an empty row.
    Returns [(header list, [(row number, values), ...]), ...]."""
    known = {"parameter": ("value", "column", "section"),            # Height and Length: files before 8 December 2026
             "category": ("psi0",), "set": ("action",), "asce combination": ("kind",), "load": ("kind",),
             "storey": ("bay", "interstorey height (m)", "height (m)"), "bay": ("span (m)", "length (m)"),
             "load case": ("type",), "group": ("type",), "combination": ("load case or group",),
             "name": ("type",), "member": ("floor / storey",),
             "concrete": ("1",), "steel": ("1",), "grade": ("fyk (mpa)",)}
    rows = [(r[0].row, [_cell(c.value) for c in r]) for r in ws.iter_rows()]
    out, cur = [], None
    for rn, vals in rows:
        first = vals[0] if vals else None
        second = vals[1] if len(vals) > 1 else None
        if isinstance(first, str) and isinstance(second, str) and first.strip().lower() in known \
                and second.strip().lower() in known[first.strip().lower()]:
            cur = ([str(v).strip() if v is not None else "" for v in vals], [])
            out.append(cur)
            continue
        # empty rows inside a table are skipped (a table ends at the next header row or at the end of the sheet)
        if cur is not None and not all(_empty(v) for v in vals):
            cur[1].append((rn, vals))
    return out


def _note_row(vals):
    """A line of text written above a table (sheet Design data): text with spaces in A, nothing else."""
    return isinstance(vals[0], str) and " " in vals[0].strip() and all(_empty(v) for v in vals[1:])


def _read_material_table(kind, head, rows, data, where):
    """Sheet Materials, table Concrete or Steel (one material per column, one property per row) ->
    data['materials'][kind] = [ {name, kind, ...} ]."""
    from openpyxl.utils import get_column_letter
    from framekit.excel_materials import CONCRETE_ROWS, STEEL_ROWS
    norm = lambda t: re.sub(r"\s+", " ", str(t or "").strip().lower())
    labels = {norm(lb): key for lb, key in (CONCRETE_ROWS if kind == "concrete" else STEEL_ROWS)}
    labels["existing or new"] = "kind"                 # the label of files before December 2026
    cols = [j for j in range(1, len(head)) if norm(head[j]) != "note"]
    by_key = {}
    for rn, vals in rows:
        lab = norm(vals[0] if vals else None)
        if lab in labels and labels[lab]:
            by_key[labels[lab]] = (rn, list(vals) + [None] * len(head))
    if "name" not in by_key:
        raise ProjectFileError(f"sheet Materials, table {kind.capitalize()}: the row Name is missing.")
    out = []
    for j in cols:
        col = get_column_letter(j + 1)
        name = by_key["name"][1][j]
        others = [k for k, (rn, vals) in by_key.items() if k not in ("name", "note") and not _empty(vals[j])]
        if _empty(name):
            if others:
                raise ProjectFileError(f"sheet Materials, {kind} in column {col}: the name is missing (row "
                                       f"{by_key['name'][0]}).")
            continue
        name = str(name).strip()
        d = {"name": name, "_where": f"sheet Materials, {kind} {name} (column {col})"}
        for key, (rn, vals) in by_key.items():
            if key != "name" and not _empty(vals[j]):
                d[key] = vals[j]
                d.setdefault("_where_of", {})[key] = f"sheet Materials, row {rn}, column {col} ({kind} {name})"
        out.append(d)
    data.setdefault("materials", {})[kind] = out


def _read_library(head, rows, data, where):
    """Sheet Section library -> data['sections']['library'] = {name: section dictionary}."""
    norm = lambda t: re.sub(r"\s+", " ", str(t or "").strip().lower())
    cols = {norm(c): j for j, c in enumerate(head)}
    lib = data.setdefault("sections", {}).setdefault("library", {})
    notes = data["sections"].setdefault("_notes", {})
    for rn, vals in rows:
        vals = list(vals) + [None] * len(head)
        name = vals[0]
        w = f"sheet Section library, row {rn}"
        if _empty(name):
            if any(not _empty(v) for v in vals[1:len(head) - 1]):
                raise ProjectFileError(f"{w}: the name of the section is missing.")
            continue
        name = str(name).strip()
        if name in lib:
            raise ProjectFileError(f"{w}: the name {name} is used twice (row {lib[name]['_row']}).")
        d = {"_where": f"{w} ({name})", "_row": rn}
        for title, key in LIBRARY_COLUMNS:
            if key is None:
                continue
            j = cols.get(norm(title))
            if j is None:
                continue
            v = vals[j]
            if not _empty(v):
                _set_path(d, key, v)
        j = cols.get("note")
        if j is not None and not _empty(vals[j]):
            notes[name] = str(vals[j]).strip()
        lib[name] = d


def read_excel(path):
    from openpyxl import load_workbook
    try:
        wb = load_workbook(path, data_only=True)
    except PermissionError:
        raise ProjectFileError(f"{path} cannot be opened: close it in Excel first.") from None
    data, where = {}, {}

    def kv(sheet, prefix, rows):
        for rn, vals in rows:
            name = vals[0]
            if _empty(name):
                continue
            value = vals[1] if len(vals) > 1 else None
            full = prefix + str(name).strip()
            _set_path(data, full, value)            # an empty cell is kept as empty: asked, or the built-in value
            where[full] = f"sheet {sheet}, row {rn} ({name})"

    for ws in wb.worksheets:
        title = ws.title.strip()
        for head, rows in _blocks(ws):
            h0 = head[0].lower()
            if title in ("Design data", "Project") and h0 == "parameter":    # Project: files before December 2026
                for rn, vals in rows:
                    name = str(vals[0] or "").strip()
                    if name and not _empty(vals[1] if len(vals) > 1 else None):
                        full = name if name.startswith(("code_basis.", "combination_basis.")) else "project." + name
                        _set_path(data, full, vals[1])
                        where[full] = f"sheet {title}, row {rn} ({name})"
            elif title in ("Design data", "Project") and h0 == "category":
                psi = data.setdefault("combination_basis", {}).setdefault("psi", {})
                for rn, vals in rows:
                    vals = list(vals) + [None] * 4
                    if _empty(vals[0]):
                        continue
                    if _note_row(vals):                    # the line that explains the next table
                        continue
                    key = str(vals[0]).strip()
                    psi[key] = None if all(_empty(v) for v in vals[1:4]) else list(vals[1:4])
                    where[f"combination_basis.psi.{key}"] = f"sheet {title}, row {rn} ({key})"
            elif title in ("Design data", "Project") and h0 == "set":
                gamma = data.setdefault("combination_basis", {}).setdefault("gamma", {})
                for rn, vals in rows:
                    vals = list(vals) + [None] * 4
                    if _empty(vals[0]) and _empty(vals[1]):
                        continue
                    if _note_row(vals):                    # the line that explains the next table
                        continue
                    st, act = str(vals[0] or "").strip(), str(vals[1] or "").strip()
                    gamma.setdefault(st, {})[act] = [vals[2], vals[3]]
                    where[f"combination_basis.gamma.{st}"] = f"sheet {title}, row {rn} ({st})"
            elif title in ("Design data", "Project") and h0 == "asce combination":
                asce = data.setdefault("combination_basis", {}).setdefault("asce", {})
                for rn, vals in rows:
                    vals = list(vals) + [None] * 8
                    if _empty(vals[0]):
                        continue
                    if _note_row(vals):                    # the line that explains the next table
                        continue
                    part = "service" if str(vals[1] or "").strip().lower().startswith("serv") else "combinations"
                    row = {"id": str(vals[0]).strip(), "label": vals[2] or "", "_where": f"sheet {title}, row {rn}"}
                    for t, v in zip(("D", "L", "Lr", "S", "W"), vals[3:8]):
                        if not _empty(v):
                            row[t] = v
                    asce.setdefault(part, []).append(row)
            elif title == "Load cases" and h0 == "load":
                lc = data.setdefault("load_cases", {})
                hd = [str(x or "").strip().lower() for x in head]
                with_dir = len(hd) > 4 and hd[4].startswith("direction")       # since 14 December 2026
                for rn, vals in rows:
                    vals = list(vals) + [None] * 6
                    if _empty(vals[0]):
                        continue
                    item = {"kind": vals[1], "_where": f"sheet Load cases, row {rn}"}
                    for k, v in (("category", vals[2]), ("value", vals[3]), ("direction", vals[4] if with_dir else None),
                                 ("description", vals[5] if with_dir else vals[4])):
                        if not _empty(v):
                            item[k] = v
                    lc[str(vals[0]).strip()] = item
            elif title == "Geometry" and h0 in ("storey", "bay"):
                what = "storey" if h0 == "storey" else "bay"
                items = []
                for rn, vals in rows:
                    num = vals[0]
                    val = vals[1] if len(vals) > 1 else None
                    if _empty(num) and _empty(val):
                        continue
                    w = f"sheet Geometry, row {rn}"
                    num = _to_int(num, w + f" ({what} number)", lo=1)
                    if _empty(val):
                        raise ProjectFileError(f"{w}: the {'interstorey height' if what == 'storey' else 'span'} of {what} "
                                               f"{num} is missing.")
                    items.append((num, val, rn))
                items.sort()
                nums = [b[0] for b in items]
                if nums != list(range(1, len(nums) + 1)):
                    raise ProjectFileError(f"sheet Geometry: the {what}s must be numbered 1, 2, 3 ... without gaps "
                                           f"(found {nums}).")
                if items:
                    key = "storey_heights_m" if what == "storey" else "bay_lengths_m"
                    data.setdefault("geometry", {})[key] = [b[1] for b in items]
                    where["geometry." + key] = f"sheet Geometry, rows {items[0][2]}-{items[-1][2]}"
            elif title == "Geometry" and h0 == "parameter":
                bays = []
                for rn, vals in rows:
                    name = str(vals[0] or "").strip().lower()
                    m = re.fullmatch(r"bay\s*(\d+)(?:\s+length.*)?", name)
                    if m:
                        if not _empty(vals[1]):
                            bays.append((int(m.group(1)), vals[1], rn))
                    elif name in ("storeys", "storey_height_m") and not _empty(vals[1]):
                        _set_path(data, "geometry." + name, vals[1])
                        where["geometry." + name] = f"sheet Geometry, row {rn} ({name})"
                if bays:
                    bays.sort()
                    nums = [b[0] for b in bays]
                    if nums != list(range(1, len(nums) + 1)):
                        raise ProjectFileError(f"sheet Geometry: the bays must be numbered 1, 2, 3 ... without gaps "
                                               f"(found {nums}).")
                    data.setdefault("geometry", {})["bay_lengths_m"] = [b[1] for b in bays]
                    where["geometry.bay_lengths_m"] = f"sheet Geometry, rows {bays[0][2]}-{bays[-1][2]}"
            elif title == "Existing walls" and h0 == "parameter":
                kv(title, "existing_walls.", rows)
            elif title == "Existing walls" and h0 == "storey":
                panels = []
                for rn, vals in rows:
                    panels.append({"storey": vals[0], "bay": vals[1] if len(vals) > 1 else None,
                                   "_where": f"sheet Existing walls, row {rn}"})
                data.setdefault("existing_walls", {})["panels"] = panels
            elif title == "Section library" and h0 == "name":
                _read_library(head, rows, data, where)
            elif title == "Sections" and h0 == "parameter" and len(head) > 1 and head[1].lower() == "section":
                for rn, vals in rows:
                    name = str(vals[0] or "").strip().lower()
                    if name in SECTION_KV:
                        full = "sections." + SECTION_KV[name]
                        _set_path(data, full, vals[1] if len(vals) > 1 else None)
                        where[full] = f"sheet Sections, row {rn} ({vals[0]})"
            elif title == "Sections" and h0 == "member":
                members = data.setdefault("sections", {}).setdefault("members", [])
                for rn, vals in rows:
                    vals = list(vals) + [None] * 7
                    if _empty(vals[4]):                      # empty section = default section
                        continue
                    members.append({"member": vals[0], "_levels": vals[1], "_positions": vals[2],
                                    "section": vals[4], "_where": f"sheet Sections, row {rn}"})
            elif title == "Sections" and h0 == "parameter":
                for rn, vals in rows:
                    name = str(vals[0] or "").strip()
                    for j, sec in ((1, "column"), (2, "beam")):
                        v = vals[j] if len(vals) > j else None
                        full = f"sections.{sec}.{name}"
                        if name:
                            _set_path(data, full, v)
                            where[full] = f"sheet Sections, row {rn} ({name}, {sec})"
            elif title == "Loads" and h0 == "load case":
                loads = data.setdefault("loads", {})
                for rn, vals in rows:
                    vals = list(vals) + [None] * (10 - len(vals))
                    case = vals[0]
                    if _empty(case):
                        raise ProjectFileError(f"sheet Loads, row {rn}: the load case name is missing.")
                    case = str(case).strip()
                    lst = loads.setdefault(case, [])
                    if str(vals[1] or "").strip().lower() in ("none", "(no load)"):
                        continue
                    row = {"type": vals[1], "direction": vals[2], "value": vals[3], "w1": vals[4], "w2": vals[5],
                           "applied_to": vals[6], "_levels": vals[7], "_positions": vals[8],
                           "position": vals[9], "_where": f"sheet Loads, row {rn}"}
                    lst.append(row)
            elif title == "Load groups" and h0 == "group":
                groups = {}
                for rn, vals in rows:
                    if _empty(vals[0]):
                        continue
                    groups[str(vals[0]).strip()] = {"type": vals[1], "members": _to_list(vals[2]),
                                                    "_where": f"sheet Load groups, row {rn}"}
                data.setdefault("load_groups", {})["groups"] = groups
            elif title == "Load groups" and h0 == "parameter":
                kv(title, "load_groups.", rows)
            elif title == "User combinations" and h0 == "combination":
                uc = {}
                for rn, vals in rows:
                    vals = list(vals) + [None] * 3
                    if _empty(vals[0]) or _empty(vals[1]):
                        raise ProjectFileError(f"sheet User combinations, row {rn}: name and load case are needed.")
                    uc.setdefault(str(vals[0]).strip(), {})[str(vals[1]).strip()] = \
                        _to_float(vals[2], f"sheet User combinations, row {rn} (factor)")
                data["user_combinations"] = uc
            elif title in ("Materials", "Analysis", "Retrofit", "Figures") and h0 == "parameter":
                kv(title, title.lower() + ".", rows)
            elif title == "Materials" and h0 in ("concrete", "steel"):
                _read_material_table(h0, head, rows, data, where)
    if "user_combinations" not in data and "User combinations" in wb.sheetnames:
        data["user_combinations"] = {}
    if "Load groups" in wb.sheetnames:
        data.setdefault("load_groups", {})
    cb = data.get("combination_basis")
    if isinstance(cb, dict) and "tables_of" in cb:      # the code whose tables the sheet Design data shows
        of = str(cb.pop("tables_of") or "").strip()
        where.pop("combination_basis.tables_of", None)
        code = str(cb.get("code") or "").strip()
        if of and code and of.lower() != code.lower():
            for k in ("psi", "gamma", "asce"):
                cb.pop(k, None)
            print(f"  ⚠ sheet Design data: the code of the load combinations is now {code}, the tables below are those "
                  f"of {of}: ARCOPY uses the values of {code} (its tables are in the next project file it writes).")
    return data, where


def read_json(path):
    """Project file in JSON (the same content as the YAML file; written for example by the ARCOPY web page)."""
    import json
    with open(path, encoding="utf-8") as f:
        try:
            data = json.load(f)
        except ValueError as exc:
            raise ProjectFileError(f"{path}: the JSON file cannot be read: {exc}") from None
    return _yaml_data(data, path)


def read_yaml(path):
    import yaml
    with open(path, encoding="utf-8") as f:
        try:
            data = yaml.safe_load(f)
        except yaml.YAMLError as exc:
            raise ProjectFileError(f"{path}: the YAML file cannot be read: {exc}") from None
    return _yaml_data(data, path)


def _yaml_data(data, path):
    if not isinstance(data, dict):
        raise ProjectFileError(f"{path}: this is not an ARCOPY project file.")
    for case, rows in (data.get("loads") or {}).items():
        for i, r in enumerate(rows or [], 1):
            if isinstance(r, dict):
                r["_where"] = f"loads > {case} > row {i}"
    for i, p in enumerate((data.get("existing_walls") or {}).get("panels") or [], 1):
        if isinstance(p, dict):
            p["_where"] = f"existing_walls > panels > row {i}"
    mats = data.get("materials")
    for kind in ("concrete", "steel"):
        lst = mats.get(kind) if isinstance(mats, dict) else None
        for i, m in enumerate(lst if isinstance(lst, list) else [], 1):
            if isinstance(m, dict):
                m["_where"] = f"materials > {kind} > {m.get('name') or 'item ' + str(i)}"
    return data, {}


# ----------------------------------------------------------------------------------------
# the project
# ----------------------------------------------------------------------------------------
class Project:
    def __init__(self, data, where, path):
        self.data = data
        self.where = where
        self.path = os.path.abspath(path)
        self.folder = os.path.dirname(self.path)
        self.strict = os.environ.get("ARCOPY_PROJECT_STRICT", "") not in ("", "0")
        self._geom = None
        self.name = os.path.splitext(os.path.basename(path))[0]     # the new run takes the name of the file
        version = data.get("arcopy_project_file", data.get("project", {}).get("file_format", FORMAT_VERSION))
        if version is not None and str(version) not in {str(v) for v in READ_VERSIONS}:
            print(f"[project file] ⚠ file format {version}; this version of ARCOPY reads formats "
                  f"{', '.join(map(str, READ_VERSIONS))}.")
        self._secs = None
        self._mats = None

    # ---------------- access
    def _raw(self, path):
        cur = self.data
        for k in path.split("."):
            if not isinstance(cur, dict) or k not in cur:
                return MISSING
            cur = cur[k]
        return MISSING if _empty(cur) and not isinstance(cur, (list, dict)) else cur

    def _where(self, path):
        return self.where.get(path) or path.replace(".", " > ")

    def _get(self, path, conv=None, **kw):
        v = self._raw(path)
        if v is MISSING:
            return MISSING
        w = self._where(path)
        if conv is None:
            return v
        if conv is bool:
            return _to_bool(v, w)
        if conv is int:
            return _to_int(v, w, kw.get("lo"), kw.get("hi"))
        if conv is float:
            return _to_float(v, w, kw.get("lo"), kw.get("hi"))
        if isinstance(conv, (list, tuple)):
            return _to_choice(v, w, conv)
        return conv(v, w)

    def _need(self, path, conv=None, **kw):
        v = self._get(path, conv, **kw)
        if v is MISSING:
            raise ProjectFileError(f"{path.replace('.', ' > ')} is missing in the project file.")
        return v

    def has(self, path):
        return self._raw(path) is not MISSING

    def _yn(self, path, default=MISSING):
        v = self._get(path, bool)
        if v is MISSING:
            return default
        return "y" if v else "n"

    # ---------------- entry point used by main.py
    def value(self, key, *args, **kwargs):
        getter = getattr(self, "v_" + key)
        out = getter(*args, **kwargs)
        if out is MISSING and self.strict:
            raise ProjectFileError(f"'{key}' is missing in the project file (strict mode).")
        return out

    # ================= model
    def v_structure_type(self, *a, **k):
        return self._get("project.structure_type", ["rc", "steel"])

    def _storey_heights(self):
        """Interstorey heights [m]: geometry.storey_heights_m (one per storey, or one value for all with
        geometry.storeys), or the format 1 keys geometry.storeys and geometry.storey_height_m."""
        nf = self._get("geometry.storeys", int, lo=1, hi=200)
        raw = self._raw("geometry.storey_heights_m")
        if raw is MISSING:
            if nf is MISSING:
                raise ProjectFileError("geometry: the interstorey heights are missing.")
            h = self._need("geometry.storey_height_m", float, lo=0.01)
            return [h] * nf
        w = self._where("geometry.storey_heights_m")
        hs = [_to_float(h, w, lo=0.01) for h in (_to_list(raw) if not isinstance(raw, (int, float)) else [raw])]
        if not hs:
            raise ProjectFileError("geometry: the interstorey heights are missing.")
        if nf is not MISSING and len(hs) != nf:
            if len(hs) == 1:
                return hs * nf
            raise ProjectFileError(f"geometry: storeys is {nf} but {len(hs)} interstorey heights are given. Give one "
                                   f"interstorey height per storey (the line storeys is not needed: the number of storeys "
                                   f"is the number of heights).")
        if len(hs) > 200:
            raise ProjectFileError("geometry: at most 200 storeys.")
        return hs

    def v_geometry(self, *a, **k):
        from framekit.data_models import Geometry
        if not self.has("geometry"):
            return MISSING
        hs = self._storey_heights()
        bays = self._raw("geometry.bay_lengths_m")
        if bays is MISSING or not _to_list(bays):
            raise ProjectFileError("geometry: the spans of the bays are missing.")
        w = self._where("geometry.bay_lengths_m")
        bays = [_to_float(b, w, lo=0.01) for b in _to_list(bays)]
        self._geom = Geometry(len(hs), None, len(bays), bays, storey_heights=hs)
        g = self._geom
        txt = f"{g.num_floors} storeys of {g.floor_height:g} m" if g.uniform else \
            f"{g.num_floors} storeys, heights {', '.join(f'{h:g}' for h in hs)} m"
        print(f"  ← project file: {txt}, bays {', '.join(f'{b:g}' for b in bays)} m")
        return self._geom

    def v_walls(self, geom, *a, **k):
        from framekit.data_models import ShearWall
        if not self.has("existing_walls"):
            return MISSING
        panels = self._raw("existing_walls.panels")
        walls = []
        for i, p in enumerate(panels if isinstance(panels, list) else [], 1):
            w = p.get("_where", f"existing_walls > panels > row {i}") if isinstance(p, dict) else f"panel {i}"
            if not isinstance(p, dict):
                raise ProjectFileError(f"{w}: a panel needs storey and bay.")
            st = _to_int(p.get("storey"), w + " (storey)")
            bay = _to_int(p.get("bay"), w + " (bay)")
            if not 1 <= st <= geom.num_floors:
                raise ProjectFileError(f"{w}: storey {st} does not exist (the frame has {geom.num_floors} storeys).")
            if not 1 <= bay <= geom.num_bays:
                raise ProjectFileError(f"{w}: bay {bay} does not exist (the frame has {geom.num_bays} bays).")
            walls.append(ShearWall(bay_left=bay, bay_right=bay + 1, floor_bot=st - 1, floor_top=st))
        print(f"  ← project file: {len(walls)} existing wall panel(s)")
        return walls

    def v_wall_section(self, *a, **k):
        if self.materials_by_name():
            tw = self._get("existing_walls.thickness_mm", float, lo=50.0)
            if tw is MISSING:
                return MISSING
            fm = self._material_lib()
            c = fm["concrete"][fm.get("walls") or fm["default_concrete"]]
            return tw, c.E, c.density
        tw = self._get("existing_walls.thickness_mm", float, lo=50.0)
        E = self._get("existing_walls.E_MPa", float, lo=1000.0)
        d = self._get("existing_walls.density_kg_m3", float, lo=100.0)
        if MISSING in (tw, E, d) and any(v is not MISSING for v in (tw, E, d)):
            raise ProjectFileError("existing_walls: thickness_mm, E_MPa and density_kg_m3 are all needed.")
        return MISSING if tw is MISSING else (tw, E, d)

    def v_wall_reinforcement(self, *a, **k):
        """Bars of the existing walls (framekit.wall_checks.WALL_REINFORCEMENT_KEYS), or None when the file gives no
        bars (the walls are then not checked: they still work as braces in the model)."""
        if not self.has("existing_walls"):
            return MISSING
        P = "existing_walls."
        bars = ("vertical_bar_mm", "vertical_spacing_mm", "horizontal_bar_mm", "horizontal_spacing_mm")
        given = [k for k in bars if self.has(P + k)]
        if not given:
            extra = [k for k in ("curtains", "cover_mm", "steel", "ties_per_m2", "tie_bar_mm") if self.has(P + k)]
            if extra:
                print(f"  ← project file: existing_walls > {extra[0]} is not used without the bars of the walls")
            return None
        missing = [k for k in bars if k not in given]
        if missing:
            raise ProjectFileError(f"existing_walls: the bars of the walls need {', '.join(bars)} "
                                   f"(missing: {', '.join(missing)}).")
        out = {
            "vertical_bar_mm": self._get(P + "vertical_bar_mm", float, lo=5.0, hi=40.0),
            "vertical_spacing_mm": self._get(P + "vertical_spacing_mm", float, lo=40.0, hi=1000.0),
            "horizontal_bar_mm": self._get(P + "horizontal_bar_mm", float, lo=5.0, hi=40.0),
            "horizontal_spacing_mm": self._get(P + "horizontal_spacing_mm", float, lo=40.0, hi=1000.0),
            "curtains": self._get(P + "curtains", int, lo=1, hi=4) if self.has(P + "curtains") else 2,
            "cover_mm": self._get(P + "cover_mm", float, lo=10.0, hi=100.0) if self.has(P + "cover_mm") else 30.0,
            "steel": None,
            "ties_per_m2": self._get(P + "ties_per_m2", float, lo=0.0, hi=25.0) if self.has(P + "ties_per_m2") else 4.0,
            "tie_bar_mm": self._get(P + "tie_bar_mm", float, lo=4.0, hi=20.0) if self.has(P + "tie_bar_mm") else 6.0,
        }
        if self.has(P + "steel"):
            if self.materials_by_name():
                out["steel"] = self._material_ref(self._raw(P + "steel"), "steel", self._where(P + "steel"))
            else:
                print("  ← project file: existing_walls > steel is not used (one steel in this file)")
        tw = self._get(P + "thickness_mm", float, lo=50.0)
        if tw is not MISSING:
            from framekit.wall_checks import bars_fit_text
            msg = bars_fit_text(out, tw)
            if msg:
                raise ProjectFileError(f"existing_walls: {msg}")
        print(f"  ← project file: wall bars vertical Ø{out['vertical_bar_mm']:g}/{out['vertical_spacing_mm']:g} mm, "
              f"horizontal Ø{out['horizontal_bar_mm']:g}/{out['horizontal_spacing_mm']:g} mm, "
              f"{out['curtains']} curtain{'s' if out['curtains'] != 1 else ''}, cover {out['cover_mm']:g} mm"
              + (f", ties {out['ties_per_m2']:g}/m² Ø{out['tie_bar_mm']:g}" if out["curtains"] >= 2 else ""))
        return out

    def _section(self, role, path=None, where=None):
        """RCSection from the dictionary at `path` (format 1: sections.column / sections.beam)."""
        from framekit.section_library import RCSection
        p = (path or f"sections.{role}") + "."
        label = where or p[:-1].replace(".", " > ")

        def g(k, conv=float, **kw):
            v = self._get(p + k, conv, **kw)
            if v is MISSING:
                raise ProjectFileError(f"{label}: {k.replace('.', ' ')} is missing.")
            return v
        opt = lambda k, conv=float, **kw: self._get(p + k, conv, **kw)
        crit = opt("stirrups.spacing_critical_mm", lo=10.0)
        side_d = opt("side_bars.diameter_mm", lo=4.0)
        nl = opt("side_bars.number_left", int, lo=0)
        nr = opt("side_bars.number_right", int, lo=0)
        sec = RCSection(
            b_mm=g("b_mm", lo=50.0), h_mm=g("h_mm", lo=50.0), cover_mm=g("cover_mm", lo=5.0),
            n_top=g("top_bars.number", int, lo=0), phi_top_mm=g("top_bars.diameter_mm", lo=4.0),
            n_bot=g("bottom_bars.number", int, lo=0), phi_bot_mm=g("bottom_bars.diameter_mm", lo=4.0),
            stirrup_phi_mm=g("stirrups.diameter_mm", lo=4.0), stirrup_spacing_mm=g("stirrups.spacing_mm", lo=10.0),
            stirrup_legs=g("stirrups.legs", int, lo=1),
            stirrup_spacing_critical_mm=None if crit is MISSING else crit,
            section_role=role,
            n_left=0 if nl is MISSING else nl, n_right=0 if nr is MISSING else nr,
            phi_side_mm=None if side_d is MISSING else side_d,
        )
        if 2 * sec.cover_mm >= min(sec.b_mm, sec.h_mm):
            raise ProjectFileError(f"{label}: the cover ({sec.cover_mm:g} mm) is too large for "
                                   f"{sec.b_mm:g} x {sec.h_mm:g} mm.")
        return sec

    def _new_sections_format(self):
        s = self._raw("sections")
        return isinstance(s, dict) and any(k in s for k in ("default_beam", "default_column", "library", "members"))

    def _section_library(self):
        """{name: RCSection} of the file, the two defaults {"beam": name, "column": name} and the notes."""
        if self._secs is not None:
            return self._secs
        from framekit.frame_sections import builtin_sections, make_frame_sections
        if not self._new_sections_format():                       # format 1: one section per member type
            col, beam = self._section("column"), self._section("beam")
            self._secs = (make_frame_sections(col, beam), {})
            return self._secs
        raw = self._raw("sections.library")
        raw = raw if isinstance(raw, dict) else {}
        builtin = builtin_sections()
        lib = {}
        notes = self._raw("sections._notes")
        notes = dict(notes) if isinstance(notes, dict) else {}
        for name, d in raw.items():
            name = str(name).strip()
            where = (d.get("_where") if isinstance(d, dict) else None) or f"sections > library > {name}"
            if not isinstance(d, dict):
                raise ProjectFileError(f"{where}: the data of the section are missing.")
            role = d.get("type")
            if _empty(role):
                if name in builtin:
                    role = builtin[name][0].section_role
                else:
                    raise ProjectFileError(f"{where}: the type (beam or column) is missing.")
            role = _to_choice(role, where + " (type)", ["beam", "column"])
            lib[name] = self._section_from(d, role, where)
        defaults = {}
        for et in ("beam", "column"):
            key = "sections.default_" + et
            name = self._get(key)
            if name is MISSING:
                raise ProjectFileError(f"sections: the default {et} section is missing ({self._where(key)}).")
            name = str(name).strip()
            name, sec = self._library_section(name, lib, builtin, self._where(key))
            if sec.section_role != et:
                raise ProjectFileError(f"{self._where(key)}: {name} is a {sec.section_role} section, not a {et} section.")
            defaults[et] = name
        fs = make_frame_sections(lib[defaults["column"]], lib[defaults["beam"]], library=lib,
                                 default_beam=defaults["beam"], default_column=defaults["column"])
        fs["notes"] = notes
        self._secs = (fs, builtin)
        return self._secs

    def _library_section(self, name, lib, builtin, where):
        """Section `name` from the library of the file, otherwise from the built-in sections (it is then added
        to the library of the run)."""
        if name not in lib and name not in builtin:            # c5 -> C5 (when only one name matches)
            same = {n for n in list(lib) + list(builtin) if n.lower() == name.lower()}
            if len(same) == 1:
                name = same.pop()
        if name in lib:
            return name, lib[name]
        if name in builtin:
            lib[name] = builtin[name][0]
            return name, lib[name]
        raise ProjectFileError(f"{where}: the section {name} is not in the section library "
                               f"(and it is not a built-in section B1-B10 or C1-C10).")

    def _section_from(self, d, role, where):
        """RCSection from a library entry (YAML dictionary or one row of the sheet Section library)."""
        from framekit.section_library import RCSection

        def get(key, conv=float, need=True, **kw):
            cur = d
            for part in key.split("."):
                cur = cur.get(part) if isinstance(cur, dict) else None
            if _empty(cur):
                if need:
                    raise ProjectFileError(f"{where}: {key.replace('.', ' ').replace('_mm', ' (mm)')} is missing.")
                return None
            w = f"{where}, {key.replace('.', ' ')}"
            return _to_int(cur, w, **kw) if conv is int else _to_float(cur, w, **kw)
        sec = RCSection(
            b_mm=get("b_mm", lo=50.0), h_mm=get("h_mm", lo=50.0), cover_mm=get("cover_mm", lo=5.0),
            n_top=get("top_bars.number", int, lo=0), phi_top_mm=get("top_bars.diameter_mm", lo=4.0),
            n_bot=get("bottom_bars.number", int, lo=0), phi_bot_mm=get("bottom_bars.diameter_mm", lo=4.0),
            stirrup_phi_mm=get("stirrups.diameter_mm", lo=4.0), stirrup_spacing_mm=get("stirrups.spacing_mm", lo=10.0),
            stirrup_legs=get("stirrups.legs", int, lo=1),
            stirrup_spacing_critical_mm=get("stirrups.spacing_critical_mm", need=False, lo=10.0),
            section_role=role,
            n_left=get("side_bars.number_left", int, need=False, lo=0) or 0,
            n_right=get("side_bars.number_right", int, need=False, lo=0) or 0,
            phi_side_mm=get("side_bars.diameter_mm", need=False, lo=4.0),
        )
        if 2 * sec.cover_mm >= min(sec.b_mm, sec.h_mm):
            raise ProjectFileError(f"{where}: the cover ({sec.cover_mm:g} mm) is too large for "
                                   f"{sec.b_mm:g} x {sec.h_mm:g} mm.")
        for kind in ("concrete", "steel"):                  # materials of the section (empty = default)
            v = d.get(kind)
            if _empty(v):
                continue
            if not self.materials_by_name():
                raise ProjectFileError(f"{where}: a {kind} is given, but the file has no materials by name (sheet "
                                       f"Materials with the tables Concrete and Steel).")
            name = self._material_ref(v, kind, f"{where}, {kind}")
            if kind == "concrete" and self._material_lib()["concrete"][name].fck is None:
                raise ProjectFileError(f"{where}: the concrete {name} needs fck (Eurocode 2 checks).")
            setattr(sec, kind, name)
        return sec

    def v_sections(self, *a, **k):
        if not self.has("sections"):
            return MISSING
        if not self._new_sections_format() and (not self.has("sections.column") or not self.has("sections.beam")):
            return MISSING
        fs, _b = self._section_library()
        col, beam = fs["library"][fs["default_column"]], fs["library"][fs["default_beam"]]
        print(f"  ← project file: default sections: columns {fs['default_column']} {col.b_mm:g} x {col.h_mm:g} mm, "
              f"beams {fs['default_beam']} {beam.b_mm:g} x {beam.h_mm:g} mm")
        return col, beam

    def v_frame_sections(self, column_sec=None, beam_sec=None, *a, _geom=None, _elements=None, **k):
        """Sections of the run: library, defaults and the members with another section (element id -> name)."""
        if self.v_sections_quiet() is MISSING:
            return MISSING
        fs, builtin = self._section_library()
        fs = dict(fs, library=dict(fs["library"]), members={})
        geom = _geom or self._geom
        if geom is None:
            raise ProjectFileError("sections > members: the geometry is needed to place the members.")
        nf, nb = int(geom.num_floors), int(geom.num_bays)
        rows = self._raw("sections.members")
        rows = rows if isinstance(rows, list) else []
        defaults = {"beam": fs["default_beam"], "column": fs["default_column"]}
        for i, r in enumerate(rows, 1):
            w = (r.get("_where") if isinstance(r, dict) else None) or f"sections > members > row {i}"
            if not isinstance(r, dict):
                raise ProjectFileError(f"{w}: a row needs member, positions and section.")
            if _empty(r.get("member")):
                raise ProjectFileError(f"{w}: the member type (beam or column) is missing.")
            et = _to_choice(str(r.get("member")).strip().lower().rstrip("s"), w + " (member)", ["beam", "column"])
            kind = et + "s"
            lk, pk = POSITION_KEYS[kind]
            lv = r.get("_levels", r.get(lk, r.get("levels")))
            ps = r.get("_positions", r.get(pk, r.get("positions")))
            if _empty(lv) or _empty(ps):
                where_txt = "floor and bay" if et == "beam" else "storey and column line"
                raise ProjectFileError(f"{w}: the {where_txt} of the member are missing.")
            levels = parse_ids(lv, level_range(kind, nf), w + (" (floor)" if et == "beam" else " (storey)"))
            posits = parse_ids(ps, position_range(kind, nb), w + (" (bay)" if et == "beam" else " (column line)"))
            name = str(r.get("section") or "").strip()
            if not name:
                continue
            name, sec = self._library_section(name, fs["library"], builtin, w + " (section)")
            if sec.section_role != et:
                raise ProjectFileError(f"{w}: {name} is a {sec.section_role} section and cannot be given to a {et}.")
            for eid in expand_positions(kind, levels, posits, nf, nb):
                fs["members"][eid] = name
        fs["members"] = {e: n for e, n in sorted(fs["members"].items())
                         if n != defaults["beam" if e > nf * (nb + 1) else "column"]}
        if fs["members"]:
            print(f"  ← project file: {len(fs['members'])} member(s) with another section than the default")
        return fs

    def v_sections_quiet(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return self.v_sections()

    def v_ec2_materials(self, *a, **k):
        from framekit.data_models import EC2MaterialStrengths
        if self.materials_by_name():
            fm = self._material_lib()
            c, st = fm["concrete"][fm["default_concrete"]], fm["steel"][fm["default_steel"]]
            return EC2MaterialStrengths(fck=c.fck, fyk=st.fyk, gamma_c=c.gamma_c, gamma_s=st.gamma_s,
                                        alpha_cc=c.alpha_cc, Es=st.Es)
        fck = self._get("materials.concrete.fck_MPa", float, lo=8.0, hi=120.0)
        fyk = self._get("materials.steel.fyk_MPa", float, lo=150.0, hi=800.0)
        if fck is MISSING or fyk is MISSING:
            return MISSING
        val = lambda p, d, lo, hi: (lambda v: d if v is MISSING else v)(self._get(p, float, lo=lo, hi=hi))
        return EC2MaterialStrengths(fck=fck, fyk=fyk,
                                    gamma_c=val("materials.concrete.gamma_c", 1.5, 1.0, 3.0),
                                    gamma_s=val("materials.steel.gamma_s", 1.15, 1.0, 3.0),
                                    alpha_cc=val("materials.concrete.alpha_cc", 0.85, 0.5, 1.0))

    def v_code_basis(self, *a, **k):
        from framekit.ec8_seismic import CF_BY_KL
        code = self._get("code_basis.seismic_code", ["EN1998-1", "EN1998-3"])
        if code is MISSING:
            return MISSING
        if code == "EN1998-1":
            print("  ← project file: EN 1998-1, new building")
            return {"code": "EN1998-1", "knowledge_level": None, "CF": 1.0}
        kl = self._need("code_basis.knowledge_level", ["KL1", "KL2", "KL3"])
        cf = CF_BY_KL[kl]
        given = self._get("code_basis.confidence_factor", float)
        if given is not MISSING and abs(given - cf) > 1e-9:
            print(f"[project file] ⚠ confidence factor {given:g} in the file: {kl} gives CF = {cf:g}, which is used.")
        print(f"  ← project file: EN 1998-3, {kl} (CF = {cf:.2f})")
        return {"code": "EN1998-3", "knowledge_level": kl, "CF": cf}

    def v_combination_basis(self, *a, **k):
        """The code of the load combinations with its tables (missing values: the code's values), or None:
        no combination_basis = the fixed Eurocode combinations of the earlier versions."""
        from framekit.combination_basis import CODES, full_basis
        cb = self.data.get("combination_basis")
        if not cb:
            return None
        code = self._need("combination_basis.code", list(CODES["codes"]))
        c = CODES["codes"][code]
        out = {"code": code}
        rows = c["psi_rows"]
        psi = self._get("combination_basis.psi")
        if psi is not MISSING:
            if not isinstance(psi, dict):
                raise ProjectFileError(f"{self._where('combination_basis.psi')}: give psi0, psi1, psi2 for each row.")
            out["psi"] = {}
            for key, v in psi.items():
                w = self.where.get(f"combination_basis.psi.{key}") or f"combination_basis > psi > {key}"
                if key not in rows:
                    raise ProjectFileError(f"{w}: '{key}' is not a row of the table of {c['short']} "
                                           f"(rows: {', '.join(rows)}).")
                if v is None or (isinstance(v, (list, tuple)) and all(_empty(x) for x in v)):
                    out["psi"][key] = None                 # no value: the code's (NTC 2018 I and K: case by case)
                    continue
                vals = _to_list(v) if not isinstance(v, (list, tuple)) else list(v)
                if len(vals) != 3:
                    raise ProjectFileError(f"{w}: give three values, psi0, psi1 and psi2.")
                out["psi"][key] = [_to_float(x, f"{w} (psi{i})", 0.0, 1.0) for i, x in enumerate(vals)]
        gamma = self._get("combination_basis.gamma")
        if gamma is not MISSING and gamma:
            if code.startswith("ASCE"):
                raise ProjectFileError(f"{self._where('combination_basis.gamma')}: ASCE 7 has no partial factors "
                                       f"gamma: its factors are in the combinations (asce).")
            out["gamma"] = {}
            for st, acts in gamma.items():
                w = self.where.get(f"combination_basis.gamma.{st}") or f"combination_basis > gamma > {st}"
                if st not in c["gamma_sets"]:
                    raise ProjectFileError(f"{w}: '{st}' is not a set of {c['short']} ({', '.join(c['gamma_sets'])}).")
                out["gamma"][st] = {}
                for act, v in (acts or {}).items():
                    if act not in ("G1", "G2", "Q"):
                        raise ProjectFileError(f"{w}: '{act}' is not G1, G2 or Q.")
                    vals = list(v) if isinstance(v, (list, tuple)) else _to_list(v)
                    if len(vals) != 2:
                        raise ProjectFileError(f"{w} > {act}: give two values, favourable and unfavourable.")
                    out["gamma"][st][act] = [_to_float(x, f"{w} > {act}", 0.0) for x in vals]
        asce = self._get("combination_basis.asce")
        if asce is not MISSING and asce:
            if not code.startswith("ASCE"):
                raise ProjectFileError(f"{self._where('combination_basis.asce')}: the ASCE 7 combinations are used "
                                       f"only with the code ASCE7-22.")
            out["asce"] = {}
            for part in ("combinations", "service"):
                rows_ = asce.get(part)
                if rows_ is None:
                    continue
                lst = []
                for i, r in enumerate(rows_, 1):
                    w = r.get("_where", f"combination_basis > asce > {part} > row {i}")
                    if _empty(r.get("id")):
                        raise ProjectFileError(f"{w}: the combination has no number (id).")
                    if any(x["id"] == str(r["id"]).strip() for x in lst):
                        raise ProjectFileError(f"{w}: the number {str(r['id']).strip()} is given twice.")
                    row = {"id": str(r["id"]).strip(), "label": str(r.get("label") or "").strip()}
                    for t in ("D", "L", "Lr", "S", "W"):
                        if not _empty(r.get(t)):
                            row[t] = _to_float(r.get(t), f"{w} ({t})")
                    lst.append(row)
                if part == "combinations" and not lst:
                    raise ProjectFileError(f"combination_basis > asce > combinations: give at least one combination.")
                out["asce"][part] = lst
        b = full_basis(out)
        print(f"  ← project file: load combinations {c['title']}")
        return b

    def v_load_cases(self, cases=None, basis=None, *a, **k):
        """What each load case is ({case: {kind, category, value}}); {} when the file has no load_cases."""
        from framekit.combination_basis import CODES, KINDS
        lc = self.data.get("load_cases")
        if not lc:
            return {}
        rows = CODES["codes"][basis["code"]]["psi_rows"] if basis else [c["key"] for c in CODES["categories"]]
        out = {}
        for name, d in lc.items():
            name = str(name).strip()
            w = (d or {}).get("_where", f"load_cases > {name}")
            if name.upper() in ("SW", "W+", "W-"):
                raise ProjectFileError(f"{w}: {name} is not a load to define (SW is the self-weight, W+ and W- the wind).")
            kind = _to_choice((d or {}).get("kind"), w + " (kind)", list(KINDS))
            item = {"kind": kind, "category": None}
            if kind == "Q":
                cat = (d or {}).get("category")
                if _empty(cat):
                    raise ProjectFileError(f"{w}: a variable load needs its category (A, B, ... H, snow).")
                cat = _to_choice(cat, w + " (category)", [c for c in rows if c not in ("wind", "thermal")])
                item["category"] = cat
            raw = (d or {}).get("direction")
            if not _empty(raw):                          # Z- (down), Z+ (up), X+ (right), X- (left): the value is a size
                from framekit import load_direction as LD
                ldir = LD.clean(raw)
                if ldir not in LD.DIRECTIONS:
                    raise ProjectFileError(f"{w} (direction): '{raw}' is not one of: Z- (down), Z+ (up), X+ (right), "
                                           f"X- (left).")
                item["direction"] = ldir
            if not _empty((d or {}).get("value")):
                item["value"] = _to_float(d["value"], w + " (value)")
                if "direction" in item and item["value"] < 0:
                    raise ProjectFileError(f"{w} (value): {item['value']:g} with direction {item['direction']}: give "
                                           f"the size of the load (0 or more) and its direction.")
                if "direction" not in item:              # files before 14 December 2026: a signed value, positive up
                    if item["value"] > 0:
                        print(f"  ⚠ {w}: value {item['value']:g} without a direction, read as written before 14 December "
                              f"2026: up (Z+). Write the direction Z- (down) if that is what you meant.")
                    item["direction"], item["value"] = ("Z-", -item["value"]) if item["value"] <= 0 else ("Z+", item["value"])
                    item["value"] += 0.0
            if (d or {}).get("description"):
                item["description"] = str(d["description"])
            out[name] = item
        if cases is not None:
            lost = [n for n in out if n not in cases]
            if lost:
                print(f"  ⚠ load_cases: {', '.join(lost)} {'is' if len(lost) == 1 else 'are'} not a load case of loads "
                      f"(the name must be the one used in loads): not used.")
        if basis and cases is not None:
            from framekit.combination_basis import check_categories
            check_categories(basis, out, list(cases))
        return out

    def v_material(self, name="Concrete", *a, **k):
        from framekit.data_models import Material
        if self.materials_by_name():
            fm = self._material_lib()
            c = fm["concrete"][fm["default_concrete"]]
            return Material(name, c.E, c.density)
        E = self._get("materials.concrete.E_MPa", float, lo=1000.0)
        d = self._get("materials.concrete.density_kg_m3", float, lo=100.0)
        if E is MISSING or d is MISSING:
            return MISSING
        return Material(name, E, d)

    # ---------------- materials by name (format 3)
    def materials_by_name(self):
        """True for a file with the materials by name (lists of concretes and steels)."""
        m = self._raw("materials")
        return isinstance(m, dict) and (isinstance(m.get("concrete"), list) or isinstance(m.get("steel"), list))

    def _material_names(self):
        if not self.materials_by_name():
            return None
        fm = self._material_lib()
        return set(fm["concrete"]), set(fm["steel"])

    def _material_ref(self, value, kind, where, allow_empty=True):
        """Name of a concrete or steel of the sheet Materials (None for an empty cell)."""
        if _empty(value):
            if allow_empty:
                return None
            raise ProjectFileError(f"{where}: the name of the {kind} is missing.")
        name = str(value).strip()
        fm = self._material_lib()
        names = fm[kind]
        if name not in names:
            same = [n for n in names if n.lower() == name.lower()]
            if len(same) == 1:
                return same[0]
            raise ProjectFileError(f"{where}: {name} is not a {kind} of the sheet Materials "
                                   f"({', '.join(names) or 'none'}).")
        return name

    def _material_lib(self):
        """Concretes and steels of a format 3 file, checked: the state dictionary of frame_materials."""
        if self._mats is not None:
            return self._mats
        from framekit.frame_materials import Concrete, Steel, make_frame_materials
        out = {"concrete": {}, "steel": {}}
        for kind in ("concrete", "steel"):
            lst = self._raw(f"materials.{kind}")
            lst = lst if isinstance(lst, list) else []
            for i, d in enumerate(lst, 1):
                if not isinstance(d, dict):
                    raise ProjectFileError(f"materials > {kind} > item {i}: give name and properties.")
                w0 = d.get("_where") or f"materials > {kind} > item {i}"
                wof = d.get("_where_of") or {}
                wk = lambda key: wof.get(key) or f"{w0}, {key}"
                if _empty(d.get("name")):
                    raise ProjectFileError(f"{w0}: the name is missing.")
                name = str(d["name"]).strip()
                if name in out["concrete"] or name in out["steel"]:
                    raise ProjectFileError(f"{w0}: the name {name} is used twice (concrete and steel names must be "
                                           f"all different).")
                kv = d.get("kind")
                kv = "existing" if _empty(kv) else _to_choice(str(kv).strip().lower(), wk("kind"), ["existing", "new"])

                def num(key, need, default=None, **kw):
                    v = d.get(key)
                    if _empty(v):
                        if need:
                            raise ProjectFileError(f"{w0}: {key.replace('_', ' ')} is missing.")
                        return default
                    return _to_float(v, wk(key), **kw)
                note = "" if _empty(d.get("note")) else str(d.get("note")).strip()
                if kind == "concrete":
                    out[kind][name] = Concrete(name, kv, num("fck_MPa", False, lo=5.0, hi=120.0),
                                               num("E_MPa", True, lo=1000.0, hi=100000.0),
                                               num("density_kg_m3", True, lo=100.0, hi=5000.0),
                                               num("gamma_c", False, 1.5, lo=1.0, hi=3.0),
                                               num("alpha_cc", False, 0.85, lo=0.5, hi=1.0), note)
                else:
                    grade = "" if _empty(d.get("grade")) else str(d.get("grade")).strip()
                    out[kind][name] = Steel(name, kv, grade, num("fyk_MPa", True, lo=100.0, hi=1000.0),
                                            num("Es_MPa", False, 200000.0, lo=100000.0, hi=250000.0),
                                            num("gamma_s", False, 1.15, lo=1.0, hi=3.0), note)
        for kind in ("concrete", "steel"):
            if not out[kind]:
                raise ProjectFileError(f"materials: no {kind} is given (sheet Materials, table "
                                       f"{kind.capitalize()}).")
        defaults = {}
        for kind in ("concrete", "steel"):
            key = f"materials.default_{kind}"
            v = self._get(key)
            if v is MISSING:
                if len(out[kind]) > 1:
                    raise ProjectFileError(f"materials: default_{kind} is missing ({self._where(key)}): give the "
                                           f"name of the {kind} of the members with an empty {kind} cell.")
                defaults[kind] = next(iter(out[kind]))
                continue
            name = str(v).strip()
            same = [n for n in out[kind] if n.lower() == name.lower()]
            if not same:
                raise ProjectFileError(f"{self._where(key)}: {name} is not a {kind} of the sheet Materials "
                                       f"({', '.join(out[kind])}).")
            defaults[kind] = same[0]
        tol = self._get("materials.E_check_tolerance_pct", float, lo=0.0, hi=100.0)
        self._mats = make_frame_materials(list(out["concrete"].values()), list(out["steel"].values()),
                                          defaults["concrete"], defaults["steel"],
                                          tolerance_pct=10.0 if tol is MISSING else tol)
        fm = self._mats
        fm["walls"] = self._material_ref(self._raw("existing_walls.concrete") if self.has("existing_walls.concrete")
                                         else None, "concrete", self._where("existing_walls.concrete"))
        for key, path, kind in (("jacket_concrete", "retrofit.jacketing.concrete", "concrete"),
                                ("jacket_steel", "retrofit.jacketing.steel", "steel"),
                                ("new_walls", "retrofit.walls.concrete", "concrete"),
                                ("wall_steel", "existing_walls.steel", "steel")):
            fm[key] = self._material_ref(self._raw(path) if self.has(path) else None, kind, self._where(path))
        for key in ("default_concrete", "jacket_concrete"):
            c = fm["concrete"].get(fm.get(key) or "")
            if c is not None and c.fck is None:
                what = "default concrete" if key == "default_concrete" else "concrete of the jackets"
                raise ProjectFileError(f"materials: the {what} {c.name} needs fck (Eurocode 2 checks).")
        return fm

    def v_frame_materials(self, *a, **k):
        """Concretes and steels by name (format 3); earlier formats: one concrete and one steel, made from the
        material, the EC2 strengths and the walls of the file (the arguments of main.py)."""
        if not self.materials_by_name():
            if a and a[0] is not None and a[0] is not MISSING:     # no material in the file: missing, not a crash
                from framekit.frame_materials import legacy_frame_materials
                return legacy_frame_materials(*a)
            return MISSING
        import copy
        fm = copy.deepcopy(self._material_lib())
        if len(fm["concrete"]) > 1 or len(fm["steel"]) > 1:
            print(f"  ← project file: materials: {len(fm['concrete'])} concrete(s) ({', '.join(fm['concrete'])}), "
                  f"{len(fm['steel'])} steel(s) ({', '.join(fm['steel'])})")
        return fm

    def v_section_stiffness(self, *a, **k):
        from framekit.opensees_model import set_section_stiffness
        mode = self._get("materials.section_stiffness", ["transformed", "gross"])
        if mode is not MISSING:
            set_section_stiffness(mode)
        return mode

    # ================= loads
    def v_loads(self, nodes, elements, geom, *a, **k):
        """The loads of every case. A row gives its direction, Z- (down), Z+ (up), X+ (right) or X- (left), and the
        size of the load (0 or more); rows of files written before 14 December 2026 give vertical (positive up) or
        horizontal (positive to the right) and a signed value (framekit.load_direction)."""
        from framekit.data_models import Load
        from framekit import load_direction as LD
        if "loads" not in self.data:
            return MISSING
        nf, nb = geom.num_floors, geom.num_bays
        cases = {"G": [], "Q": [], "W+": [], "W-": []}
        for case, rows in (self.data.get("loads") or {}).items():
            name = str(case).strip()
            if name.upper() == "SW":
                raise ProjectFileError("loads: SW is the self-weight, computed by the program; use another name.")
            lst = cases.setdefault(name, [])
            for i, r in enumerate(rows or [], 1):
                w = r.get("_where", f"loads > {name} > row {i}")
                ltype = _to_choice(r.get("type"), w + " (type)", ["uniform", "point", "triangular"])
                raw = r.get("direction")
                fdir = "vertical" if _empty(raw) else LD.clean(raw)
                if fdir is None:
                    raise ProjectFileError(f"{w} (direction): '{raw}' is not one of: Z- (down), Z+ (up), X+ (right), "
                                           f"X- (left).")
                has_pos = not _empty(r.get("position"))
                kind = _to_choice(r.get("applied_to") or ("nodes" if ltype == "point" and not has_pos else "beams"),
                                  w + " (applied to)", ["beams", "columns", "nodes"])
                if ltype != "point" and kind == "nodes":
                    raise ProjectFileError(f"{w}: uniform and triangular loads go on beams or columns; only point "
                                           f"loads go on nodes.")
                if ltype == "point" and kind == "nodes" and has_pos:
                    raise ProjectFileError(f"{w}: a point load on nodes has no position; put it on beams or columns "
                                           f"to give its position along the span.")
                pos = None
                if ltype == "point" and kind != "nodes":
                    if not has_pos:
                        raise ProjectFileError(f"{w} (position): a point load on {kind} needs its position along the "
                                               f"member: the percentage of the span from the left end of a beam or "
                                               f"the bottom of a column (0 to 100).")
                    pos = _to_float(r.get("position"), f"{w} (position)")
                    if not 0.0 <= pos <= 100.0:
                        raise ProjectFileError(f"{w} (position): {pos:g} is outside 0 to 100 (% of the span from the left).")
                elif has_pos:
                    raise ProjectFileError(f"{w} (position): the position is only for point loads on beams or columns.")
                lk, pk = POSITION_KEYS[kind]
                lv_spec = r.get("_levels", r.get(lk, "all"))
                ps_spec = r.get("_positions", r.get(pk, "all"))
                levels = parse_ids(lv_spec if not _empty(lv_spec) else "all", set(level_range(kind, nf)),
                                   f"{w} ({lk})")
                positions = parse_ids(ps_spec if not _empty(ps_spec) else "all", set(position_range(kind, nb)),
                                      f"{w} ({pk})")
                ids = expand_positions(kind, levels, positions, nf, nb)
                def size(key):                         # with Z-, Z+, X+, X-: the size of the load, 0 or more
                    x = _to_float(r.get(key), f"{w} ({key})")
                    if LD.is_new(fdir) and x < 0:
                        flip = {"Z-": "Z+", "Z+": "Z-", "X+": "X-", "X-": "X+"}[fdir]
                        other = r.get("w2" if key == "w1" else "w1") if ltype == "triangular" else None
                        try:
                            other = float(str(other).replace(",", "."))
                        except (TypeError, ValueError):
                            other = None
                        if other is not None and other > 0:     # a load that changes side along the member
                            axis = LD.AXIS[fdir][0]
                            raise ProjectFileError(f"{w} ({key}): {x:g} with direction {fdir}: a triangular load that "
                                                   f"changes side cannot take one direction; write it with direction "
                                                   f"{axis} and signed values (positive {'up' if axis == 'vertical' else 'to the right'}).")
                        raise ProjectFileError(f"{w} ({key}): {x:g} with direction {fdir}: give the size of the load "
                                               f"(0 or more) and its direction (here {flip}, {abs(x):g}).")
                    return x
                if ltype == "triangular":
                    direction, w1, w2 = LD.to_internal(fdir, size("w1"), size("w2"))
                    lst += [Load("triangular", 0.0, element=e, direction=direction, w1=w1, w2=w2) for e in ids]
                elif ltype == "point" and kind == "nodes":
                    direction, v = LD.to_internal(fdir, size("value"))
                    lst += [Load("point", v, node=n, direction=direction) for n in ids]
                elif ltype == "point":
                    direction, v = LD.to_internal(fdir, size("value"))
                    lst += [Load("point", v, element=e, direction=direction, position=pos / 100.0) for e in ids]
                else:
                    direction, v = LD.to_internal(fdir, size("value"))
                    lst += [Load("uniform", v, element=e, direction=direction) for e in ids]
        n = sum(len(v) for v in cases.values())
        print(f"  ← project file: {n} loads in the cases {', '.join(c for c, v in cases.items() if v)}")
        nodir = [f"{c} row {i}" for c, rws in (self.data.get("loads") or {}).items() for i, r in enumerate(rws or [], 1)
                 if _empty((r or {}).get("direction"))]
        if nodir:
            print(f"  ⚠ loads: {len(nodir)} row{'s' if len(nodir) > 1 else ''} without a direction ({', '.join(nodir[:4])}"
                  f"{' …' if len(nodir) > 4 else ''}): read as written before 14 December 2026, a signed value, "
                  f"positive up. Write the direction: Z- (down), Z+ (up), X+ (right) or X- (left), with the size.")
        return cases

    def v_load_groups(self, cases, *a, **k):
        """The load groups and their roles. With the code of the load combinations (k['_basis']) the groups are
        optional (every variable load is an action of its category) and hold only variable loads."""
        lg = self.data.get("load_groups")
        basis = k.get("_basis")
        auto = lg.get("automatic") if lg else None             # false: keep the live load cases as a Linear Add
        auto = True if auto is None or auto is MISSING else bool(auto)

        def default_groups():
            """Two or more live load cases: Q = Range Add (pattern loading), the mass with all of them together."""
            if not (basis and auto):
                return None
            from framekit.combination_basis import auto_live_groups
            from framekit.load_groups import print_load_groups
            g = auto_live_groups(cases, k.get("_load_cases"))
            if g:
                print("  ← live load cases: Q = Range Add (pattern loading), see 'load_groups.automatic' to switch it off")
                print_load_groups(g, psi_from_code=True)
            return g
        if "load_groups" not in self.data:
            return default_groups() if basis else MISSING
        if not lg or not lg.get("groups"):
            if basis:
                return default_groups()
            live = [c for c, v in cases.items() if v and c not in ("SW", "G", "Q", "W+", "W-")]
            if live:
                return MISSING                       # live cases but no groups: asked in the console
            return None
        types = ["Linear Add", "Range Add", "Envelope"]
        groups = {}
        names = list(lg["groups"])
        for name, g in lg["groups"].items():
            w = g.get("_where", f"load_groups > groups > {name}")
            if name in cases or name in ("SW", "G"):
                raise ProjectFileError(f"{w}: the group name {name} is also a load case.")
            t = _to_choice(g.get("type"), w + " (type)", types)
            members = [str(m).strip() for m in _to_list(g.get("members"))]
            if not members:
                raise ProjectFileError(f"{w}: the group {name} has no load case.")
            for m in members:
                if m not in names and not cases.get(m):
                    raise ProjectFileError(f"{w}: '{m}' is not a load case with loads, nor a group.")
            groups[name] = {"type": t, "members": members}

        def loop_from(item, chain):                  # a group inside itself would make ARCOPY loop for ever
            for m in groups[item]["members"]:
                if m in chain:
                    return chain + [m]
                if m in groups:
                    found = loop_from(m, chain + [m])
                    if found:
                        return found
            return None
        for name in groups:
            loop = loop_from(name, [name])
            if loop:
                w = lg["groups"][name].get("_where", f"load_groups > groups > {name}")
                raise ProjectFileError(f"{w}: a group cannot contain itself ({' > '.join(loop)}).")

        def role(path):
            v = self._get(path)
            if v is MISSING or str(v).strip().lower() in ("none", "-"):
                return None
            return _to_choice(v, self._where(path), names)
        psi = self._get("load_groups.psi_seismic_mass", float, lo=0.0, hi=1.0)
        out = {"groups": groups, "Q": role("load_groups.live_load_group"),
               "mass": role("load_groups.seismic_mass_group"), "psi_mass": 0.3 if psi is MISSING else float(psi)}
        if basis:                                    # the group used as Q and the mass group: variable loads only
            from framekit.combination_basis import case_kinds
            from framekit.combinations import _all_members
            kinds = case_kinds(list(cases), k.get("_load_cases"))
            for r, path, what in (("Q", "load_groups.live_load_group", "the group used as Q"),
                                  ("mass", "load_groups.seismic_mass_group", "the group of the seismic mass")):
                perm = [c for c in _all_members(out[r], groups) if kinds.get(c, {}).get("kind") in ("G1", "G2", "W")] \
                    if out[r] else []
                if perm:
                    raise ProjectFileError(f"{self._where(path)}: {out[r]}, {what}, contains {', '.join(perm)}, which "
                                           f"{'is not a variable load' if len(perm) == 1 else 'are not variable loads'} "
                                           f"(G1, G2 or wind): give it only variable loads Q.")
        from framekit.load_groups import print_load_groups
        print_load_groups(out, psi_from_code=bool(basis))
        return out

    def v_user_combinations(self, cases, combos, load_groups, *a, **k):
        from framekit.combinations import make_combo
        if "user_combinations" not in self.data:
            return MISSING
        groups = (load_groups or {}).get("groups", {})
        added = []
        for name, factors in (self.data.get("user_combinations") or {}).items():
            name = str(name).strip()
            kind = name.split("_")[0].upper()
            if kind not in ("ULS", "SLS"):
                raise ProjectFileError(f"user combination {name}: the name must start with ULS_ or SLS_.")
            if name in combos:
                raise ProjectFileError(f"user combination {name}: this name is already used.")
            items = {}
            for item, f in (factors or {}).items():
                item = str(item).strip()
                if item not in groups and not cases.get(item):
                    raise ProjectFileError(f"user combination {name}: '{item}' is not a load case with loads, "
                                           f"nor a group.")
                f = _to_float(f, f"user combination {name}, factor of {item}")
                if abs(f) > 1e-15:
                    items[item] = f
            if not items:
                raise ProjectFileError(f"user combination {name}: all factors are 0.")
            combos[name] = make_combo(cases, items, groups, f"{kind} user-defined")
            added.append(name)
        if added:
            print(f"  ← project file: user combinations {', '.join(added)}")
        return combos, added

    def v_member_sections(self, *a, **k):
        if not self.has("analysis.sections_along_members"):
            return MISSING
        out = []
        for kind in ("beam", "column"):
            v = self._get(f"analysis.sections_along_members.{kind}", int, lo=0)
            out.append(None if v is MISSING or v == 0 else max(3, v))
        return tuple(out)

    # ================= analyses
    def v_ec2_checks(self, *a, **k):
        return self._yn("analysis.ec2_checks")

    def v_nvm_option(self, *a, **k):
        v = self._get("figures.nvm_diagrams", ["none", "one", "all"])
        return {"none": 3, "one": 1, "all": 2}.get(v, 3)

    def v_nvm_combination(self, *a, _names=None, **k):
        name = self._get("figures.nvm_combination")
        if name is MISSING:
            return MISSING
        names = list(_names or [])
        c = _to_choice(name, self._where("figures.nvm_combination"), names)
        return names.index(c) + 1

    def v_run_dynamics(self, *a, **k):
        return self._yn("analysis.modal.run")

    def v_psi_mass(self, *a, **k):
        return self._get("analysis.modal.psi_live_load_mass", float, lo=0.0, hi=1.0)

    def v_extra_mass(self, *a, **k):
        return self._get("analysis.modal.extra_mass_per_floor_kg", float, lo=0.0)

    def v_rigid_diaphragm(self, *a, **k):
        return self._yn("analysis.modal.rigid_diaphragm")

    def v_crack_factor(self, *a, **k):
        return self._get("analysis.modal.cracked_stiffness_factor", float, lo=0.1, hi=1.0)

    def v_modes(self, *a, max_val=None, **k):
        return self._get("analysis.modal.modes", int, lo=1, hi=max_val)

    def v_run_rsa(self, *a, **k):
        return self._yn("analysis.response_spectrum.run")

    def _spectrum(self, base):
        from framekit.response_spectrum import G
        if not self.has(base):
            return MISSING
        std = self._get(base + ".standard", ["EN1998-1", "EC8", "NTC2008", "NTC 2008", "EN 1998-1"])
        std = "EN1998-1" if std is MISSING else std          # the default of project_schema.json
        std = "NTC2008" if std.replace(" ", "") == "NTC2008" else "EC8"
        ag_g = self._need(base + ".ag_g", float, lo=0.0, hi=3.0)
        soil = self._need(base + ".soil_class", ["A", "B", "C", "D", "E"])
        damping = self._get(base + ".damping_ratio", float, lo=0.0, hi=0.5)
        damping = 0.05 if damping is MISSING else damping
        combo = self._get(base + ".modal_combination", ["CQC", "SRSS"])
        combo = "CQC" if combo is MISSING else combo
        if std == "NTC2008":
            topo = self._get(base + ".topography", ["T1", "T2", "T3", "T4"])
            return {"standard": "NTC2008", "ag": ag_g * G, "F0": self._need(base + ".F0", float, lo=1.0, hi=5.0),
                    "Tc_star": self._need(base + ".Tc_star", float, lo=0.01, hi=2.0),
                    "topography": "T1" if topo is MISSING else topo, "soil_class": soil, "spectrum_type": 1,
                    "damping_ratio": damping, "direction": 1, "importance_factor": 1.0, "combo_method": combo}
        stype = self._get(base + ".spectrum_type", int, lo=1, hi=2)
        gi = self._get(base + ".importance_factor", float, lo=0.1, hi=3.0)
        return {"standard": "EC8", "ag": ag_g * G, "soil_class": soil, "spectrum_type": 1 if stype is MISSING else stype,
                "damping_ratio": damping, "direction": 1, "importance_factor": 1.0 if gi is MISSING else gi,
                "combo_method": combo}

    def _behaviour(self, base, geom, walls, code_info):
        from framekit.ec8_seismic import compute_behaviour_factor
        if not self.has(base):
            return MISSING
        code = code_info.get("code", "EN1998-1")
        if code == "EN1998-3":
            q = self._need(base + ".q", float, lo=1.0, hi=3.0)
            return {"q": q, "ductility": None, "regular_in_elevation": None,
                    "q_details": f"EN 1998-3 q-factor approach, q = {q:.2f}"}
        duct = self._get(base + ".ductility_class", ["DCM", "DCH"])
        duct = "DCM" if duct is MISSING else duct
        reg = self._get(base + ".regular_in_elevation", bool)
        reg = True if reg is MISSING else reg
        q_calc, txt = compute_behaviour_factor(geom, walls, code, duct, reg)
        q = self._get(base + ".q", float, lo=1.0, hi=8.0)
        return {"q": q_calc if q is MISSING else q, "ductility": duct, "regular_in_elevation": reg, "q_details": txt}

    def _dls(self, base):
        from framekit.ec8_seismic import DLS_LIMITS
        if not self.has(base):
            return MISSING
        cls = self._get(base + ".class", list(DLS_LIMITS))
        cls = "brittle_attached" if cls is MISSING else cls
        nu = self._get(base + ".nu", float, lo=0.1, hi=1.0)
        return {"dls_class": cls, "dls_limit": DLS_LIMITS[cls], "nu": 0.5 if nu is MISSING else nu}

    def v_spectrum(self, *a, **k):
        return self._spectrum("analysis.response_spectrum.spectrum")

    def v_behaviour_factor(self, geom, walls, code_info, *a, **k):
        return self._behaviour("analysis.response_spectrum.behaviour_factor", geom, walls, code_info)

    def v_dls(self, *a, **k):
        return self._dls("analysis.response_spectrum.damage_limitation")

    def v_run_th(self, *a, **k):
        return self._yn("analysis.time_history.run")

    def v_th_params(self, *a, **k):
        recs = self._raw("analysis.time_history.records")
        if recs is MISSING:
            return MISSING
        records = []
        for i, r in enumerate(recs if isinstance(recs, list) else [], 1):
            w = f"analysis > time_history > records > {i}"
            if not isinstance(r, dict) or _empty(r.get("file")):
                raise ProjectFileError(f"{w}: the acceleration file is missing.")
            f = str(r["file"]).strip().strip('"')
            program = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # records/ that come with ARCOPY
            cands = [f, os.path.join(self.folder, f), os.path.join(os.environ.get("ARCOPY_HOME", ""), f), os.path.join(program, f)]
            found = next((os.path.abspath(c) for c in cands if c and os.path.isfile(c)), None)
            if found is None:
                raise ProjectFileError(f"{w}: file not found: {f}")
            try:                                     # read now with ARCOPY's reader: a bad record stops the run before it starts
                import warnings
                from framekit.time_history import load_acceleration_record
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    load_acceleration_record(found)
            except Exception:
                raise ProjectFileError(f"{w}: {os.path.basename(found)} has no acceleration values that ARCOPY can read "
                                       "(one number per line, or numbers separated by spaces or commas).") from None
            sf = r.get("scale_factor")
            unit = r.get("unit")
            records.append({"name": os.path.splitext(os.path.basename(found))[0], "file_path": found,
                            "dt": _to_float(r.get("dt_s"), w + " (dt_s)", 1e-5, 1.0),
                            "scale_factor": 1.0 if _empty(sf) else _to_float(sf, w + " (scale_factor)"),
                            "accel_unit": "g" if _empty(unit) else _to_choice(unit, w + " (unit)", ["g", "m/s2"])})
        if not records:
            raise ProjectFileError("analysis > time_history: no record.")
        g = lambda p, d, conv=float, **kw: (lambda v: d if v is MISSING else v)(self._get(p, conv, **kw))
        dt = g("analysis.time_history.analysis_dt_s", 0.0, lo=0.0, hi=1.0)
        return {"records": records, "direction": 1,
                "damping_ratio": g("analysis.time_history.damping_ratio", 0.05, lo=0.0, hi=0.5),
                "mode_i": g("analysis.time_history.rayleigh_mode_i", 1, int, lo=1),
                "mode_j": g("analysis.time_history.rayleigh_mode_j", 3, int, lo=1),
                "dt_analysis": dt if dt > 0 else None}

    def v_perf_summary(self, *a, **k):
        return self._yn("analysis.performance_summary")

    # ================= retrofit
    def v_retrofit_run(self, *a, **k):
        return self._yn("retrofit.run")

    def v_max_segments(self, *a, max_val=None, **k):
        return self._get("retrofit.walls.max_segments_per_layout", int, lo=1, hi=max_val)

    def v_search_method(self, *a, **k):
        v = self._get("retrofit.search_method", ["screening", "bayesian", "1", "2"])
        return MISSING if v is MISSING else {"screening": 1, "1": 1, "bayesian": 2, "2": 2}[v]

    def v_bayesian_budget(self, *a, **k):
        return self._get("retrofit.bayesian_budget", int, lo=5, hi=2000)

    def v_screening_layouts(self, *a, **k):
        v = self._get("retrofit.screening_layouts")
        if v is MISSING:
            return MISSING
        if str(v).strip().lower() in ("all", "none"):
            return None
        return _to_int(v, self._where("retrofit.screening_layouts"), lo=1)

    def v_unit_costs(self, defaults=None, *a, **k):
        from framekit.retrofit_optimizer import DEFAULT_UNIT_COSTS
        uc = self._raw("retrofit.unit_costs")
        if uc is MISSING:
            return MISSING
        out = dict(DEFAULT_UNIT_COSTS)
        for key, v in (uc or {}).items():
            if key not in out:
                raise ProjectFileError(f"retrofit > unit_costs: unknown cost '{key}' "
                                       f"(known: {', '.join(DEFAULT_UNIT_COSTS)}).")
            if not _empty(v):
                out[key] = _to_float(v, self._where(f"retrofit.unit_costs.{key}"), lo=0.0)
        return out

    def v_jacket_ratio(self, *a, **k):
        return self._get("retrofit.jacketing.max_dimension_ratio", float, lo=1.05, hi=3.0)

    def v_jacket_t(self, *a, **k):
        return self._get("retrofit.jacketing.max_thickness_mm", float, lo=75.0, hi=400.0)

    def v_retrofit_seismic_include(self, *a, **k):
        return self._yn("retrofit.seismic_action.include")

    def v_retrofit_seismic_same(self, *a, **k):
        return self._yn("retrofit.seismic_action.same_as_response_spectrum")

    def v_retrofit_seismic_settings(self, geom, walls, code_info, *a, stiffness_factor=None,
                                    extra_mass_floor_kg=0.0, **k):
        from framekit.ec8_seismic import ask_seismic_settings
        base = "retrofit.seismic_action"
        sp = self._spectrum(base + ".spectrum")
        q = self._behaviour(base + ".behaviour_factor", geom, walls, code_info)
        dls = self._dls(base + ".damage_limitation")
        sf = self._get(base + ".cracked_stiffness_factor", float, lo=0.1, hi=1.0)
        if all(v is MISSING for v in (sp, q, dls, sf)):
            return MISSING
        # what is still missing is asked by ask_seismic_settings
        return ask_seismic_settings(geom, walls, code_info,
                                    rsa_params=None if sp is MISSING else sp,
                                    q_info=None if q is MISSING else q,
                                    dls=None if dls is MISSING else dls,
                                    stiffness_factor=stiffness_factor if sf is MISSING else sf,
                                    extra_mass_floor_kg=extra_mass_floor_kg)

    def wall_thicknesses(self, default):
        v = self._raw("retrofit.walls.thicknesses_mm")
        if v is MISSING:
            return default
        w = self._where("retrofit.walls.thicknesses_mm")
        out = [_to_float(t, w, lo=50.0, hi=1000.0) for t in _to_list(v)]
        if not out:
            raise ProjectFileError(f"{w}: give at least one wall thickness.")
        return out

    def v_make_report(self, *a, **k):
        return self._yn("retrofit.report")

    # ================= figures (optional: not shown when missing)
    def _fig(self, key):
        return self._yn(f"figures.{key}", default="n")

    def v_fig_sections(self, *a, **k):
        return self._yn("figures.plot_sections", default="y")      # as the console question: [y]

    def v_fig_ec2_table(self, *a, **k):
        return self._fig("ec2_table")

    def v_fig_ec2_map(self, *a, **k):
        return self._fig("ec2_utilization_map")

    def v_fig_floor_shapes(self, *a, **k):
        return self._fig("mode_shapes_floor")

    def v_fig_struct_modes(self, *a, **k):
        return self._fig("mode_shapes_structure")

    def v_fig_spectrum(self, *a, **k):
        return self._fig("spectrum")

    def v_fig_th(self, *a, **k):
        return self._fig("time_history_plots")

    def v_fig_jacketed(self, *a, **k):
        return self._yn("figures.jacketed_sections", default="y")  # as the console question: [y]


def check_project(prj):
    """Builds everything the file contains once, without printing, so that every error is found before
    the run starts. Raises ProjectFileError."""
    import contextlib
    import io
    from framekit.data_models import Load
    from framekit.geometry import generate_elements, generate_nodes
    with contextlib.redirect_stdout(io.StringIO()):
        prj.v_structure_type()
        geom = prj.v_geometry()
        if geom is MISSING:
            return
        nodes, elements = generate_nodes(geom), generate_elements(geom)
        walls = prj.v_walls(geom)
        walls = [] if walls is MISSING else walls
        prj.v_frame_materials()
        prj.v_wall_section()
        prj.v_wall_reinforcement()
        prj.v_sections()
        prj.v_frame_sections(_geom=geom)
        prj.v_ec2_materials()
        code = prj.v_code_basis()
        code = {"code": "EN1998-3"} if code is MISSING else code
        prj.v_material("Concrete")
        prj._get("materials.section_stiffness", ["transformed", "gross"])
        prj.v_member_sections()
        names = []
        basis = prj.v_combination_basis()
        cases = prj.v_loads(nodes, elements, geom)
        if cases is not MISSING:
            from framekit.combinations import build_eurocode_combinations
            cases["SW"] = [Load("uniform", -1.0, element=1, direction="vertical")]
            lc = prj.v_load_cases(cases, basis)
            lg = prj.v_load_groups(cases, _basis=basis, _load_cases=lc)
            lg = None if lg is MISSING else lg
            if basis:                                # the combinations of the code of Design data, as main.py
                from framekit.combination_basis import build_basis_combinations
                combos = build_basis_combinations(cases, basis, lc, lg)
            else:
                combos = build_eurocode_combinations(cases, lg)
            uc = prj.v_user_combinations(cases, combos, lg)
            names = list(combos)
            if prj.has("figures.nvm_combination"):
                prj.v_nvm_combination(_names=names)
        nb = geom.num_bays
        prj.v_modes(max_val=geom.num_floors * (nb + 1) * 3)
        for key in ("psi_mass", "extra_mass", "crack_factor", "spectrum", "dls", "th_params", "bayesian_budget",
                    "screening_layouts", "search_method", "jacket_ratio", "jacket_t", "nvm_option"):
            getattr(prj, "v_" + key)()
        prj.v_unit_costs()
        prj.v_max_segments(max_val=min(3, nb))
        prj.v_behaviour_factor(geom, walls, code)
        prj.wall_thicknesses([150.0])
        base = "retrofit.seismic_action"
        prj._spectrum(base + ".spectrum")
        prj._behaviour(base + ".behaviour_factor", geom, walls, code)
        prj._dls(base + ".damage_limitation")
        prj._get(base + ".cracked_stiffness_factor", float, lo=0.1, hi=1.0)
        for path in ("analysis.ec2_checks", "analysis.modal.run", "analysis.modal.rigid_diaphragm",
                     "analysis.response_spectrum.run", "analysis.time_history.run", "analysis.performance_summary",
                     "retrofit.run", "retrofit.report", "retrofit.seismic_action.include",
                     "retrofit.seismic_action.same_as_response_spectrum"):
            prj._yn(path)
        for key in ("plot_sections", "ec2_table", "ec2_utilization_map", "mode_shapes_floor", "mode_shapes_structure",
                    "spectrum", "time_history_plots", "jacketed_sections"):
            prj._fig(key)


PIP_NAMES = {"yaml": "pyyaml", "docx": "python-docx",
             "openseespywin": "openseespy", "openseespylinux": "openseespy", "openseespymac": "openseespy"}


def opensees_message(exc, platform=None, version=None):
    """Message for OpenSeesPy that does not load, with what to do. OpenSeesPy 3.8 for Windows is built for Python 3.12
    only: with Python 3.13 or 3.14 pip installs it, and the import stops with "DLL load failed while importing
    opensees" (tested on Windows, December 2026)."""
    import sys
    platform = sys.platform if platform is None else platform
    version = tuple(sys.version_info[:2] if version is None else version[:2])
    head = f"OpenSeesPy could not be loaded: {exc}\n"
    windows_other_python = platform.startswith("win") and version != (3, 12)
    if not windows_other_python and isinstance(exc, ModuleNotFoundError) \
            and str(getattr(exc, "name", "") or "").startswith("openseespy"):
        return missing_package_message(exc)
    if windows_other_python:
        return (head + f"   OpenSeesPy for Windows works only with Python 3.12, and this Python is "
                       f"{version[0]}.{version[1]}.\n"
                       "   Make an environment with Python 3.12 once, in the Anaconda Prompt, in the folder of ARCOPY:\n"
                       "       conda create -n arcopy python=3.12\n"
                       "       conda activate arcopy\n"
                       "       pip install -r requirements.txt\n"
                       "   then run ARCOPY in it (type  conda activate arcopy  first, each time).\n"
                       "   See docs/troubleshooting.md, \"DLL load failed while importing opensees\".")
    more = ("" if version >= (3, 12) else
            f"   Python 3.12 is recommended (docs/getting-started.md); this Python is {version[0]}.{version[1]}.\n")
    return (head + more + "   Install OpenSeesPy again in this environment:\n"
                          "       python -m pip install --force-reinstall openseespy\n"
                          "   See docs/troubleshooting.md.")


def missing_package_message(exc):
    """Message for a Python package that is not installed (e.g. openpyxl for the Excel files)."""
    name = (getattr(exc, "name", None) or str(exc).split("'")[1] if "'" in str(exc) else str(exc)).split(".")[0]
    pkg = PIP_NAMES.get(name, name)
    return (f"The Python package '{pkg}' is not installed. Install it by typing in the Spyder console:\n"
            f"       %pip install {pkg}\n"
            f"   (or all the packages of ARCOPY:  %pip install -r requirements.txt)\n"
            f"   then restart the kernel (menu Consoles > Restart kernel) and run main.py again.")


def check_with_schema(data, where, path):
    """Format 3: every value of the file against project_schema.json (the list of all the inputs of ARCOPY).
    All the problems are listed at once; names that ARCOPY does not know are only warnings."""
    from framekit.project_schema import SCHEMA_PATH, check_against_schema
    if not os.path.isfile(SCHEMA_PATH):
        print(f"[project file] ⚠ {os.path.basename(SCHEMA_PATH)} is missing: the file is checked by the reader only.")
        return
    errors, warnings = check_against_schema(data, where)
    for w in warnings:
        print(f"[project file] ⚠ {w}")
    if errors:
        n = len(errors)
        listed = "\n   - ".join(errors[:30]) + (f"\n   ... and {n - 30} more" if n > 30 else "")
        raise ProjectFileError(f"{os.path.basename(path)}: {n} problem{'s' if n > 1 else ''} in the project file:\n"
                               f"   - {listed}\n   Correct the file and start main.py again.")


def load_project(path, search_dirs=()):
    """Reads and checks a project file. Returns a Project."""
    p = str(path).strip().strip('"').strip("'")
    cands = [p] + [os.path.join(d, p) for d in search_dirs if d]
    found = next((c for c in cands if os.path.isfile(c)), None)
    if found is None:
        raise ProjectFileError(f"Project file not found: {p}")
    try:
        if found.lower().endswith((".xlsx", ".xlsm")):
            data, where = read_excel(found)
        elif found.lower().endswith((".yaml", ".yml")):
            data, where = read_yaml(found)
        elif found.lower().endswith(".json"):
            data, where = read_json(found)
        else:
            raise ProjectFileError(f"{found}: use an .xlsx, .yaml or .json project file.")
    except ImportError as exc:
        raise ProjectFileError(missing_package_message(exc)) from None
    check_with_schema(data, where, found)
    prj = Project(data, where, found)
    check_project(prj)
    parts = [k for k in ("code_basis", "combination_basis", "geometry", "existing_walls", "sections", "materials", "loads",
                         "load_cases", "load_groups", "user_combinations", "analysis", "retrofit", "figures") if k in data]
    print(f"\n[project file] {os.path.basename(found)} read: {', '.join(parts)}")
    print("[project file] values in the file are used; anything missing is asked in the console.")
    return prj
