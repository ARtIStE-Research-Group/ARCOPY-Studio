"""Batch mode of ARCOPY: a run with nobody at the keyboard (the web server, scripts).

    python main.py project.json --batch [--out FOLDER] [--resume]

- Nothing is asked. A question would stop the run with NeedsInput instead of waiting.
- Before any calculation the preflight follows the path of the run (the same conditions as main.py) and lists,
  all together, the values that are missing and have no default.
- A missing value that has a default in project_schema.json takes that default: the value the web page shows
  as "not given: ...". The defaults used are listed at the start of the run and in results.json.
"""
import builtins
import contextlib
import copy
import datetime
import hashlib
import io
import json
import os
import platform
import sys

from framekit.project_read import MISSING, ProjectFileError

SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project_schema.json")

_SP = "analysis.response_spectrum."
_RS = "retrofit.seismic_action."
_SPECTRUM = ["standard", "ag_g", "soil_class", "spectrum_type", "importance_factor", "damping_ratio",
             "modal_combination", "F0", "Tc_star", "topography"]
_SECTION = ["type", "b_mm", "h_mm", "cover_mm", "top_bars.number", "top_bars.diameter_mm", "bottom_bars.number",
            "bottom_bars.diameter_mm", "side_bars.number_left", "side_bars.number_right", "side_bars.diameter_mm",
            "stirrups.diameter_mm", "stirrups.spacing_mm", "stirrups.spacing_critical_mm", "stirrups.legs", "concrete",
            "steel"]
with open(SCHEMA_PATH, encoding="utf-8") as _fh:
    _SCHEMA = json.load(_fh)
_COSTS = list(_SCHEMA["properties"]["retrofit"]["properties"]["unit_costs"]["properties"])

# Input groups of main.py (the keys of _P) and their places in the project file ({} = any name, [] = any row).
INPUTS = {
    "structure_type": ["project.structure_type"],
    "geometry": ["geometry.storey_heights_m", "geometry.bay_lengths_m", "geometry.storeys", "geometry.storey_height_m"],
    "walls": ["existing_walls.panels.[].storey", "existing_walls.panels.[].bay"],
    "wall_section": ["existing_walls.thickness_mm", "existing_walls.concrete", "existing_walls.E_MPa",
                     "existing_walls.density_kg_m3"],
    "wall_reinforcement": ["existing_walls." + k for k in ("vertical_bar_mm", "vertical_spacing_mm", "horizontal_bar_mm",
                                                           "horizontal_spacing_mm", "curtains", "cover_mm", "steel",
                                                           "ties_per_m2", "tie_bar_mm")],
    "sections": ["sections.default_beam", "sections.default_column"] + ["sections.library.{}." + k for k in _SECTION]
                + ["sections.beam." + k for k in _SECTION] + ["sections.column." + k for k in _SECTION],
    "ec2_materials": ["materials.concrete.[].fck_MPa", "materials.concrete.[].gamma_c", "materials.concrete.[].alpha_cc",
                      "materials.steel.[].fyk_MPa", "materials.steel.[].gamma_s", "materials.steel.[].Es_MPa"],
    "frame_sections": ["sections.members.[]." + k for k in ("member", "floors", "bays", "storeys", "lines", "levels",
                                                            "positions", "section")],
    "code_basis": ["code_basis.seismic_code", "code_basis.knowledge_level", "code_basis.confidence_factor"],
    "combination_basis": ["combination_basis", "combination_basis.code", "combination_basis.psi.{}"]
                         + ["combination_basis.gamma.{}." + k for k in ("G1", "G2", "Q")]
                         + [f"combination_basis.asce.{p}.[].{k}" for p in ("combinations", "service")
                            for k in ("id", "label", "D", "L", "Lr", "S", "W")],
    "load_cases": ["load_cases", "load_cases.{}.kind", "load_cases.{}.category", "load_cases.{}.value",
                   "load_cases.{}.direction", "load_cases.{}.description"],
    "material": ["materials.concrete.[].E_MPa", "materials.concrete.[].density_kg_m3"],
    "section_stiffness": ["materials.section_stiffness"],
    "frame_materials": ["materials.default_concrete", "materials.default_steel", "materials.E_check_tolerance_pct",
                        "materials.concrete.[].name", "materials.concrete.[].kind", "materials.concrete.[].note",
                        "materials.steel.[].name", "materials.steel.[].kind", "materials.steel.[].grade",
                        "materials.steel.[].note", "retrofit.jacketing.concrete", "retrofit.jacketing.steel",
                        "retrofit.walls.concrete"],
    "loads": ["loads.{}.[]." + k for k in ("type", "direction", "applied_to", "value", "position", "w1", "w2", "floors",
                                            "bays", "storeys", "lines")],
    "load_groups": ["load_groups", "load_groups.groups.{}.type", "load_groups.groups.{}.members", "load_groups.live_load_group",
                    "load_groups.seismic_mass_group", "load_groups.psi_seismic_mass", "load_groups.automatic"],
    "user_combinations": ["user_combinations.{}.{}"],
    "member_sections": ["analysis.sections_along_members.beam", "analysis.sections_along_members.column"],
    "ec2_checks": ["analysis.ec2_checks"],
    "run_dynamics": ["analysis.modal.run"], "psi_mass": ["analysis.modal.psi_live_load_mass"],
    "extra_mass": ["analysis.modal.extra_mass_per_floor_kg"], "rigid_diaphragm": ["analysis.modal.rigid_diaphragm"],
    "crack_factor": ["analysis.modal.cracked_stiffness_factor"], "modes": ["analysis.modal.modes"],
    "run_rsa": [_SP + "run"], "spectrum": [_SP + "spectrum." + k for k in _SPECTRUM],
    "behaviour_factor": [_SP + "behaviour_factor." + k for k in ("q", "ductility_class", "regular_in_elevation")],
    "dls": [_SP + "damage_limitation.class", _SP + "damage_limitation.nu"],
    "run_th": ["analysis.time_history.run"],
    "th_params": ["analysis.time_history.records.[]." + k for k in ("file", "dt_s", "scale_factor", "unit")]
                 + ["analysis.time_history." + k for k in ("damping_ratio", "rayleigh_mode_i", "rayleigh_mode_j",
                                                           "analysis_dt_s")],
    "perf_summary": ["analysis.performance_summary"],
    "retrofit_run": ["retrofit.run"],
    "max_segments": ["retrofit.walls.max_segments_per_layout", "retrofit.walls.thicknesses_mm"],
    "search_method": ["retrofit.search_method"], "bayesian_budget": ["retrofit.bayesian_budget"],
    "screening_layouts": ["retrofit.screening_layouts"], "unit_costs": ["retrofit.unit_costs." + k for k in _COSTS],
    "jacket_ratio": ["retrofit.jacketing.max_dimension_ratio"], "jacket_t": ["retrofit.jacketing.max_thickness_mm"],
    "retrofit_seismic_include": [_RS + "include"],
    "retrofit_seismic_same": [_RS + "same_as_response_spectrum"],
    "retrofit_seismic_settings": [_RS + "cracked_stiffness_factor"] + [_RS + "spectrum." + k for k in _SPECTRUM]
                                 + [_RS + "behaviour_factor." + k for k in ("q", "ductility_class",
                                                                            "regular_in_elevation")]
                                 + [_RS + "damage_limitation.class", _RS + "damage_limitation.nu"],
    "make_report": ["retrofit.report"],
    "fig_sections": ["figures.plot_sections"], "fig_ec2_table": ["figures.ec2_table"],
    "fig_ec2_map": ["figures.ec2_utilization_map"], "nvm_option": ["figures.nvm_diagrams"],
    "nvm_combination": ["figures.nvm_combination"], "fig_floor_shapes": ["figures.mode_shapes_floor"],
    "fig_struct_modes": ["figures.mode_shapes_structure"], "fig_spectrum": ["figures.spectrum"],
    "fig_th": ["figures.time_history_plots"], "fig_jacketed": ["figures.jacketed_sections"],
}


class NeedsInput(Exception):
    """A value or an answer that a batch run cannot ask for."""

    def __init__(self, what, places=()):
        self.what, self.places = what, list(places)
        super().__init__(what + (": " + ", ".join(p.replace(".", " > ") for p in self.places) if self.places else ""))


def _no_keyboard(prompt=""):
    raise NeedsInput("a question was reached: " + " ".join(str(prompt).split()))


@contextlib.contextmanager
def no_keyboard():
    """input() raises NeedsInput instead of waiting."""
    saved = builtins.input
    builtins.input = _no_keyboard
    try:
        yield
    finally:
        builtins.input = saved


def forbid_keyboard():
    """For the whole batch run: input() never waits. The original input() is kept on the builtins module, so that
    allow_keyboard() finds it even after Spyder reloads framekit."""
    if getattr(builtins.input, "__name__", "") != "_no_keyboard":
        builtins.__arcopy_input__ = builtins.input
    builtins.input = _no_keyboard


def allow_keyboard():
    """input() back to normal (a console run after a batch run in the same Spyder session)."""
    if getattr(builtins.input, "__name__", "") == "_no_keyboard" and hasattr(builtins, "__arcopy_input__"):
        builtins.input = builtins.__arcopy_input__


# ------------------------------------------------------------------ schema: defaults of the inputs
def schema():
    return _SCHEMA


def _resolve(s):
    root = schema()
    while isinstance(s, dict) and "$ref" in s:
        target = root
        for part in s["$ref"].lstrip("#/").split("/"):
            target = target[part]
        extra = {k: v for k, v in s.items() if k != "$ref"}
        s = dict(target, **extra) if extra else target
    return s


def schema_node(path):
    """The schema of a place of the project file (a.b.c; {} = any name, [] = any row), or None."""
    s = _resolve(schema())
    for part in path.split("."):
        if part == "[]":
            s = s.get("items") if isinstance(s, dict) else None
        elif part == "{}":
            s = s.get("additionalProperties") if isinstance(s, dict) else None
        else:
            s = ((s or {}).get("properties") or {}).get(part)
        s = _resolve(s) if isinstance(s, dict) else None
        if s is None:
            return None
    return s


def _container(path):
    """The longest part of a place before any {} or []: the part of the file that can be filled."""
    out = []
    for part in path.split("."):
        if part in ("{}", "[]"):
            break
        out.append(part)
    return ".".join(out)


def _get(data, path):
    cur = data
    for k in path.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return MISSING
        cur = cur[k]
    return cur


def _empty(v):
    return v is MISSING or v is None or (isinstance(v, str) and not v.strip())


def _applies(when, group, data):
    if not when:
        return True
    from framekit.project_schema import _Checker
    c = _Checker(schema(), {})
    c.root = data
    return c.applies(when, group)


def _places(key):
    """The places of an input group that can be filled or reported (old alternative names left out)."""
    out = []
    for p in INPUTS.get(key, []):
        c = _container(p)
        node = schema_node(c) if c else None
        if c and c not in out and node is not None and not node.get("x-legacy") \
                and not any((schema_node(".".join(c.split(".")[:i])) or {}).get("x-legacy")
                            for i in range(1, c.count(".") + 1)):
            out.append(c)
    return out


def fill_defaults(data, key):
    """Writes into `data` the default of every absent place of input `key` that has one in the schema (and
    applies: x-when). Returns [(place, value)]."""
    filled = []
    for place in _places(key):
        node = schema_node(place)
        if "default" not in node or not _empty(_get(data, place)):
            continue
        parent_path, name = (place.rsplit(".", 1) + [""])[:2] if "." in place else ("", place)
        parent = data
        ok = True
        for k in (parent_path.split(".") if parent_path else []):
            if k not in parent or parent[k] is None:
                parent[k] = {}
            if not isinstance(parent[k], dict):
                ok = False
                break
            parent = parent[k]
        if not ok or not _applies(node.get("x-when"), parent, data):
            continue
        parent[name] = copy.deepcopy(node["default"])
        filled.append((place, node["default"]))
    return filled


def missing_places(data, key):
    """The places of input `key` that are absent, apply, and have no default (what must be given)."""
    out = []
    for place in _places(key):
        node = schema_node(place)
        if "default" in node or not _empty(_get(data, place)):
            continue
        parent = _get(data, place.rsplit(".", 1)[0]) if "." in place else data
        if not _applies(node.get("x-when"), parent if isinstance(parent, dict) else {}, data):
            continue
        out.append(place)
    return out


def value_or_default(prj, key, ask, args, kwargs, filled_log):
    """The value of `key` for a batch run: from the file; else the schema default; else the non-question
    fallback of main.py (ask without keyboard). Raises NeedsInput when the value has to be given."""
    v = prj.value(key, *args, **kwargs)
    if v is not MISSING:
        return v
    filled = fill_defaults(prj.data, key)
    if filled:
        filled_log.extend(filled)
        try:
            v = prj.value(key, *args, **kwargs)
        except ProjectFileError as exc:
            raise NeedsInput(f"{key}: {exc}", missing_places(prj.data, key)) from None
        if v is not MISSING:
            return v
    try:
        with no_keyboard():
            return ask(*args, **{k: x for k, x in kwargs.items() if not k.startswith("_")})
    except NeedsInput:
        raise NeedsInput(key, missing_places(prj.data, key) or [_container(p) for p in INPUTS.get(key, [])[:1]]) \
            from None


# ------------------------------------------------------------------ preflight: the path of the run
def preflight(prj, trace=None):
    """Follows the path of main.py with the values of the file (and the defaults), without calculating.
    Returns (missing, filled): missing = [(input group, [places])], filled = [(place, default)].
    trace (a dict, optional) receives the value read for every input group, in the order of the run."""
    from framekit.combinations import build_eurocode_combinations
    from framekit.data_models import Load
    from framekit.geometry import generate_elements, generate_nodes
    missing, filled = [], []

    def P(key, *args, **kwargs):
        v = _P(key, *args, **kwargs)
        if trace is not None:
            trace[key] = v
        return v

    def _P(key, *args, **kwargs):
        ask = kwargs.pop("_ask", None)
        if kwargs.pop("_presence", False):          # no geometry: only what is surely missing
            filled.extend(fill_defaults(prj.data, key))
            need = missing_places(prj.data, key)
            if need:
                missing.append((key, need))
                return MISSING
            v = prj._raw(_container(INPUTS[key][0]))
            return v if v is MISSING else "y" if v is True else "n" if v is False else v
        try:
            return value_or_default(prj, key, ask or _question, args, kwargs, filled)
        except NeedsInput as exc:
            missing.append((key, exc.places))
            return MISSING
        except ProjectFileError as exc:
            missing.append((key, [str(exc)]))
            return MISSING

    with contextlib.redirect_stdout(io.StringIO()), no_keyboard():
        code = P("code_basis")                       # Design data first, as in main.py
        code = {"code": "EN1998-3"} if code is MISSING else code
        cbasis = P("combination_basis")
        cbasis = None if cbasis is MISSING else cbasis
        stype = P("structure_type")
        geom = P("geometry")
        if geom is MISSING:
            return _preflight_without_geometry(P, stype, missing, filled, cbasis)
        nodes, elements = generate_nodes(geom), generate_elements(geom)
        walls = P("walls", geom)
        walls = [] if walls is MISSING else walls
        wall_sec = P("wall_section") if walls else MISSING
        if walls:
            P("wall_reinforcement", wall_sec[0] if wall_sec is not MISSING else None)
        sec = P("sections")
        if stype != "steel":
            P("ec2_materials")
        if sec is not MISSING:
            from framekit.frame_sections import default_frame_sections
            P("frame_sections", sec[0], sec[1], _geom=geom, _elements=elements, _ask=default_frame_sections)
        P("fig_sections")
        mat = P("material", "Concrete" if stype != "steel" else "Steel")
        P("section_stiffness")
        P("frame_materials", mat, None, *(wall_sec[1:] if wall_sec is not MISSING else (None, None)),
          _ask=lambda *a, **k: None)
        cases = P("loads", nodes, elements, geom)
        lg, names = None, []
        if cases is not MISSING:
            cases["SW"] = [Load("uniform", -1.0, element=1, direction="vertical")]
            lci = P("load_cases", cases, cbasis)
            lci = {} if lci is MISSING else lci
            lg = P("load_groups", cases, _basis=cbasis, _load_cases=lci)
            lg = None if lg is MISSING else lg
            if cbasis:
                from framekit.combination_basis import build_basis_combinations
                combos = build_basis_combinations(cases, cbasis, lci, lg)
            else:
                combos = build_eurocode_combinations(cases, lg)
            P("user_combinations", cases, combos, lg)
            names = list(combos)
        P("member_sections")
        if stype != "steel" and P("ec2_checks") == "y":
            P("fig_ec2_table")
            P("fig_ec2_map")
        if str(P("nvm_option")) == "1" and names:
            P("nvm_combination", _names=names)
        rsa_done = False
        if P("run_dynamics") == "y":
            if not lg and not cbasis:
                P("psi_mass")
            P("extra_mass")
            P("rigid_diaphragm")
            P("crack_factor")
            P("modes", max_val=geom.num_floors * (geom.num_bays + 1) * 3)
            P("fig_floor_shapes")
            P("fig_struct_modes")
            if P("run_rsa") == "y":
                rsa_done = P("spectrum") is not MISSING
                P("behaviour_factor", geom, walls, code)
                P("fig_spectrum")
                P("dls")
            if P("run_th") == "y":
                P("th_params")
                P("fig_th")
        P("perf_summary")
        if P("retrofit_run") == "y":
            nb = geom.num_bays
            P("max_segments", max_val=min(3, nb))
            if trace is not None:
                trace["wall_thicknesses"] = prj.wall_thicknesses([150.0, 200.0, 250.0, 300.0])
            method = P("search_method")
            if method == 2:
                P("bayesian_budget")
            else:
                P("screening_layouts")
            P("unit_costs")
            P("jacket_ratio")
            P("jacket_t")
            if P("retrofit_seismic_include") == "y":
                if not rsa_done or P("retrofit_seismic_same") != "y":
                    P("retrofit_seismic_settings", geom, walls, code)
            P("fig_jacketed")
            P("make_report")
    return missing, filled


def _preflight_without_geometry(P, stype, missing, filled, cbasis=None):
    """Without a geometry the values that depend on it cannot be read: the rest is checked for presence only."""
    if P("walls", _presence=True) not in (MISSING, [], None):
        P("wall_section")
        P("wall_reinforcement")
    P("sections")
    if stype != "steel":
        P("ec2_materials")
    P("material", "Concrete" if stype != "steel" else "Steel")
    P("section_stiffness")
    P("loads", _presence=True)
    P("member_sections")
    if P("run_dynamics") == "y":
        for key in ("psi_mass", "extra_mass", "rigid_diaphragm", "crack_factor"):
            if key != "psi_mass" or not cbasis:
                P(key)
        P("modes", _presence=True)
        if P("run_rsa") == "y":
            P("spectrum")
            P("behaviour_factor", _presence=True)
            P("dls")
        if P("run_th") == "y":
            P("th_params")
    P("perf_summary")
    if P("retrofit_run") == "y":
        P("max_segments", _presence=True)
        if P("search_method") == 2:
            P("bayesian_budget")
        else:
            P("screening_layouts")
        for key in ("unit_costs", "jacket_ratio", "jacket_t"):
            P(key)
        if P("retrofit_seismic_include") == "y" and P("retrofit_seismic_same") != "y":
            P("retrofit_seismic_settings", _presence=True)
        P("make_report")
    return missing, filled


def _question(*a, **k):
    """Stands for a console question in the preflight."""
    raise NeedsInput("question")


def describe_missing(missing):
    lines = []
    for key, places in missing:
        lines.append(f"  - {key}: " + (", ".join(p.replace(".", " > ") for p in places) if places else "(no value)"))
    return "\n".join(lines)


# ------------------------------------------------------------------ record of a batch run (results.json, part "run")
STATUS = {0: "done", 1: "failed", 2: "refused", 3: "incomplete", 4: "needs_person"}


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


class RunRecord:
    """What a batch run did: status, exit code, message, missing values, defaults used, inputs read, times,
    versions. Written as the part "run" of results.json in the run folder."""

    def __init__(self):
        try:
            from framekit import __version__ as version
        except ImportError:
            version = "?"
        self.folder = None
        self.model = None                    # ARCOPY's frame (results.model_data), set when the model is built
        self.info = {"status": "running", "exit_code": None, "message": "", "project_file": None,
                     "project_sha256": None, "run_folder": None, "missing": [], "defaults_used": [],
                     "inputs_read": [], "steps_done": [], "started": _now(), "finished": None, "duration_s": None,
                     "arcopy_version": version, "python": platform.python_version(),
                     "command": " ".join(sys.argv[1:])}
        self._t0 = datetime.datetime.now()

    def project(self, path):
        self.info["project_file"] = os.path.abspath(path)
        with open(path, "rb") as fh:
            self.info["project_sha256"] = hashlib.sha256(fh.read()).hexdigest()

    def set_folder(self, folder):
        self.folder = os.path.abspath(folder)
        self.info["run_folder"] = self.folder

    def stop(self, code, message, missing=None):
        self.info.update(status=STATUS.get(code, "failed"), exit_code=code, message=str(message).strip())
        if missing is not None:
            self.info["missing"] = [{"input": k, "places": [p.replace(".", " > ") for p in places]}
                                    for k, places in missing]

    def finish(self):
        if self.info["status"] == "running":
            self.info.update(status="done", exit_code=0)

    def write(self, results=None):
        if not self.folder:
            return None
        self.info["finished"] = _now()
        self.info["duration_s"] = round((datetime.datetime.now() - self._t0).total_seconds(), 1)
        os.makedirs(self.folder, exist_ok=True)
        results = dict(results or {})
        if results and self.model and "model" not in results:
            results["model"] = self.model
        out = {"format": "arcopy-results", "format_version": 1, "run": self.info, "results": results}
        path = os.path.join(self.folder, "results.json")
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1, ensure_ascii=False, default=str)
        os.replace(path + ".tmp", path)
        return path
