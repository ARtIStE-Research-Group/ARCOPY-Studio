"""
ARCOPY project file: all the inputs of a run in one editable file.

The file holds only inputs (geometry, existing walls, sections, materials, code basis,
loads, load groups, analysis and retrofit settings, optional figures). It holds no results.
It is written in two forms with the same content:

    project_<run name>.yaml     plain text
    project_<run name>.xlsx     Excel workbook, one sheet per part

main.py writes both files in the run folder and updates them after every step, because
some inputs (seismic action, retrofit settings) are asked later in the run.
Either file can be edited and used as the input of a new run (framekit.project_read):

    python main.py project_F4-5B.xlsx
    or, in Spyder, type the file name at the first question ("Run name / folder ...").

Loads are stored by position (floors and bays for beams, storeys and column lines for
columns), not by element number, so that they stay valid when the frame is changed.

The files of a run made with an earlier version can be written from its saved steps:

    python export_project.py <run folder>
"""
import dataclasses
import datetime
import glob
import os
import pickle

FORMAT_VERSION = 3               # 2: storey heights and a section for each member; 3: materials by name
READ_VERSIONS = (1, 2, 3)
G_STD = 9.81                      # the same value as framekit.response_spectrum.G
SEARCH_METHODS = {1: "screening", 2: "bayesian"}
NVM_OPTIONS = {"1": "one", "2": "all", "3": "none"}
SPECTRUM_NAMES = {"EC8": "EN1998-1", "NTC2008": "NTC2008"}


# ----------------------------------------------------------------------------------------
# notes shown in the Excel file (column "Note") and as comments in the YAML file
# ----------------------------------------------------------------------------------------
NOTES = {
    "project.name": "information: the run that wrote this file (a new run takes the name of the file)",
    "project.structure_type": "rc = reinforced concrete frame",
    "project.written": "information only",
    "geometry.storey_heights_m": "m, one height per storey, from the ground storey up",
    "geometry.bay_lengths_m": "m, from left to right",
    "sections.default_beam": "section of every beam that is not listed in members",
    "sections.default_column": "section of every column that is not listed in members",
    "existing_walls.thickness_mm": "mm, all existing wall panels",
    "existing_walls.E_MPa": "MPa",
    "existing_walls.density_kg_m3": "kg/m3",
    "existing_walls.concrete": "name of a concrete of the sheet Materials (empty = default concrete): E and density of the walls",
    "existing_walls.vertical_bar_mm": "mm, diameter of the vertical (longitudinal) bars; empty = bars not known: the "
                                      "walls are not checked",
    "existing_walls.vertical_spacing_mm": "mm, distance between two vertical bars along the wall (x), in each curtain",
    "existing_walls.horizontal_bar_mm": "mm, diameter of the horizontal bars (straight along the wall, no hooks; one in "
                                        "each curtain at each level, the outer ones outside the vertical bars)",
    "existing_walls.horizontal_spacing_mm": "mm, distance between two horizontal bars up the wall (z), in each curtain",
    "existing_walls.curtains": "meshes across the thickness, 1 to 4: 1 = one mesh in the middle, 2 = a mesh near each "
                               "face, 3 or 4 = the others between them with equal gaps (empty = 2)",
    "existing_walls.cover_mm": "mm, cover of the outer bars (the horizontal bars, outside the vertical bars; empty = 30)",
    "existing_walls.steel": "name of a steel of the sheet Materials (empty = default steel): fyk of the wall bars",
    "existing_walls.ties_per_m2": "ties across the thickness linking the curtains, number per m² of wall (empty = 4; "
                                  "usual 4 to 6; not used with 1 curtain)",
    "existing_walls.tie_bar_mm": "mm, diameter of the ties (empty = 6)",
    "materials.default_concrete": "concrete of the sections and walls with an empty concrete",
    "materials.default_steel": "steel of the sections with an empty steel",
    "materials.E_check_tolerance_pct": "information: %, limit of the green colour of the EC2 check of E (Excel)",
    "retrofit.jacketing.concrete": "concrete of the jackets, name from the sheet Materials (empty = the materials of "
                                   "the existing member, as before)",
    "retrofit.jacketing.steel": "steel of the jacket bars, name from the sheet Materials (empty = the steel of the "
                                "existing member, as before)",
    "retrofit.walls.concrete": "concrete of the new walls, name from the sheet Materials (empty = the concrete of the "
                               "existing walls, as before)",
    "materials.concrete.E_MPa": "MPa, used in the analysis",
    "materials.concrete.density_kg_m3": "kg/m3, self-weight and seismic mass",
    "materials.concrete.fck_MPa": "MPa, Eurocode 2 checks (existing building: mean value, divided by the confidence factor)",
    "materials.concrete.gamma_c": "partial factor",
    "materials.concrete.alpha_cc": "long-term coefficient",
    "materials.steel.fyk_MPa": "MPa, Eurocode 2 checks (existing building: mean value, divided by the confidence factor)",
    "materials.steel.gamma_s": "partial factor",
    "materials.section_stiffness": "transformed (concrete + bars) or gross (concrete only)",
    "code_basis.seismic_code": "EN1998-1 = new building, EN1998-3 = existing building",
    "code_basis.knowledge_level": "KL1, KL2 or KL3 (EN1998-3 only)",
    "code_basis.confidence_factor": "follows from the knowledge level (KL1 1.35, KL2 1.20, KL3 1.00)",
    "combination_basis.code": "EN1990, NTC2018 or ASCE7-22: the code of the load combinations; with another code than "
                              "'tables of', ARCOPY uses the values of the new code",
    "combination_basis.tables_of": "information: the code of the tables below",
    "load_groups.live_load_group": "group used as the variable load Q in the Eurocode combinations",
    "load_groups.seismic_mass_group": "group whose loads enter the seismic mass",
    "load_groups.psi_seismic_mass": "seismic mass = SW + G + psi x that group (not used with the load combinations of a code)",
    "analysis.sections_along_members.beam": "points along each beam for N, V, M (empty = built-in value)",
    "analysis.sections_along_members.column": "points along each column for N, V, M (empty = built-in value)",
    "analysis.ec2_checks": "yes / no",
    "analysis.modal.run": "yes / no: modal analysis (needed for the seismic analyses)",
    "analysis.modal.modes": "number of modes",
    "analysis.modal.cracked_stiffness_factor": "EI_eff / EI in the seismic analyses (EC8 4.3.1(7))",
    "analysis.modal.psi_live_load_mass": "live load factor in the seismic mass (only without load groups and without the load combinations of a code)",
    "analysis.modal.extra_mass_per_floor_kg": "kg, added at every floor",
    "analysis.modal.rigid_diaphragm": "yes / no",
    "analysis.response_spectrum.run": "yes / no",
    "analysis.response_spectrum.spectrum.standard": "EN1998-1 or NTC2008",
    "analysis.response_spectrum.spectrum.ag_g": "ground acceleration / g (NTC2008: on rock)",
    "analysis.response_spectrum.spectrum.F0": "NTC2008 only",
    "analysis.response_spectrum.spectrum.Tc_star": "s, NTC2008 only",
    "analysis.response_spectrum.spectrum.topography": "T1 to T4, NTC2008 only",
    "analysis.response_spectrum.spectrum.soil_class": "A, B, C, D or E",
    "analysis.response_spectrum.spectrum.spectrum_type": "1 or 2, EN1998-1 only",
    "analysis.response_spectrum.spectrum.damping_ratio": "e.g. 0.05",
    "analysis.response_spectrum.spectrum.importance_factor": "gamma_I, EN1998-1 only",
    "analysis.response_spectrum.spectrum.modal_combination": "CQC or SRSS",
    "analysis.response_spectrum.behaviour_factor.q": "behaviour factor",
    "analysis.response_spectrum.behaviour_factor.ductility_class": "DCM or DCH (EN1998-1 only)",
    "analysis.response_spectrum.behaviour_factor.regular_in_elevation": "yes / no (EN1998-1 only)",
    "analysis.response_spectrum.damage_limitation.class": "brittle_attached (0.005), ductile_attached (0.0075), detached_or_non_interfering (0.010)",
    "analysis.response_spectrum.damage_limitation.nu": "reduction factor (0.5 importance I-II, 0.4 III-IV)",
    "analysis.time_history.run": "yes / no",
    "analysis.time_history.damping_ratio": "e.g. 0.05",
    "analysis.time_history.rayleigh_mode_i": "first mode of the Rayleigh damping",
    "analysis.time_history.rayleigh_mode_j": "second mode of the Rayleigh damping",
    "analysis.time_history.analysis_dt_s": "s (empty = time step of each record)",
    "analysis.performance_summary": "yes / no",
    "retrofit.run": "yes / no",
    "retrofit.search_method": "screening or bayesian",
    "retrofit.bayesian_budget": "number of complete strategies analysed (Bayesian search)",
    "retrofit.screening_layouts": "number of screened layouts fully checked, or all (screening)",
    "retrofit.walls.max_segments_per_layout": "1 to 3 (at most the number of bays)",
    "retrofit.walls.thicknesses_mm": "mm, candidate thicknesses of the new walls, separated by ;",
    "retrofit.jacketing.max_thickness_mm": "mm",
    "retrofit.jacketing.max_dimension_ratio": "jacketed / original section dimension",
    "retrofit.seismic_action.include": "yes / no: seismic action in the retrofit evaluation",
    "retrofit.seismic_action.same_as_response_spectrum": "yes = same spectrum, q and damage limitation as the response spectrum analysis",
    "retrofit.seismic_action.cracked_stiffness_factor": "EI_eff / EI",
    "retrofit.unit_costs.labor_factor": "fraction (0.3 = 30%)",
    "retrofit.unit_costs.indirect_factor": "fraction (0.1 = 10%)",
    "retrofit.report": "yes / no: Word and Excel report",
    "figures.plot_sections": "yes / no",
    "figures.ec2_table": "yes / no",
    "figures.ec2_utilization_map": "yes / no",
    "figures.nvm_diagrams": "none, one (one combination) or all",
    "figures.nvm_combination": "name of the combination when nvm_diagrams = one",
    "figures.mode_shapes_floor": "yes / no",
    "figures.mode_shapes_structure": "yes / no",
    "figures.spectrum": "yes / no",
    "figures.time_history_plots": "yes / no",
    "figures.jacketed_sections": "yes / no",
}
for _k, _v in (("wall_concrete_per_m3", "EUR/m3"), ("wall_rebar_per_kg", "EUR/kg"), ("wall_formwork_per_m2", "EUR/m2"),
               ("jacket_concrete_per_m3", "EUR/m3"), ("jacket_rebar_per_kg", "EUR/kg"),
               ("jacket_formwork_per_m2", "EUR/m2"), ("foundation_cost_per_wall_line", "EUR per new wall line"),
               ("constructability_cost_per_wall_line", "EUR per new wall line"),
               ("site_overhead_per_day", "EUR/day"), ("wall_productivity_m3_per_day", "m3/day"),
               ("jacketing_productivity_m3_per_day", "m3/day"), ("jacketing_productivity_members_per_day", "members/day")):
    NOTES[f"retrofit.unit_costs.{_k}"] = _v

# allowed values (Excel drop-down lists), by the last part of the parameter name
CHOICES = {
    "curtains": ["1", "2", "3", "4"],
    "structure_type": ["rc"],
    "seismic_code": ["EN1998-1", "EN1998-3"],
    "knowledge_level": ["KL1", "KL2", "KL3"],
    "code": ["EN1990", "NTC2018", "ASCE7-22"],
    "section_stiffness": ["transformed", "gross"],
    "standard": ["EN1998-1", "NTC2008"],
    "soil_class": ["A", "B", "C", "D", "E"],
    "topography": ["T1", "T2", "T3", "T4"],
    "modal_combination": ["CQC", "SRSS"],
    "ductility_class": ["DCM", "DCH"],
    "class": ["brittle_attached", "ductile_attached", "detached_or_non_interfering"],
    "search_method": ["screening", "bayesian"],
    "nvm_diagrams": ["none", "one", "all"],
    "unit": ["g", "m/s2"],
}
LOAD_TYPES = ["uniform", "point", "triangular"]
DIRECTIONS = ["Z-", "Z+", "X+", "X-"]     # down, up, right, left (framekit.load_direction); the value is the size
APPLIED_TO = ["beams", "columns", "nodes"]
GROUP_TYPES = ["Linear Add", "Range Add", "Envelope"]
# position keys of a load row, by member type: (levels, positions)
POSITION_KEYS = {"beams": ("floors", "bays"), "columns": ("storeys", "lines"), "nodes": ("floors", "lines")}


# ----------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------
def _num(v):
    """Plain Python number without binary noise (0.8999999999999999 -> 0.9)."""
    if v is None or isinstance(v, (bool, str)):
        return v
    try:
        import numpy as np
        if isinstance(v, np.generic):
            v = v.item()
    except Exception:
        pass
    if isinstance(v, float):
        return float(f"{v:.12g}")
    return v


def _plain(obj):
    """Dataclasses, tuples and numpy values -> dict / list / number / string."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {k: _plain(v) for k, v in dataclasses.asdict(obj).items()}
    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_plain(v) for v in obj]
    v = _num(obj)
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return str(v)


def _yes(v):
    """'y' / 'n' / True / False / None -> True / False / None."""
    if v is None:
        return None
    if isinstance(v, str):
        return v.strip().lower() in ("y", "yes", "true", "1")
    return bool(v)


def id_spec(ids, full):
    """[1, 2, 3, 5] -> '1-3, 5';  the whole range -> 'all';  one number -> the number."""
    ids = sorted(set(int(i) for i in ids))
    if ids == sorted(full):
        return "all"
    if len(ids) == 1:
        return ids[0]
    parts, a, b = [], ids[0], ids[0]
    for x in ids[1:]:
        if x == b + 1:
            b = x
            continue
        parts.append(f"{a}" if a == b else f"{a}-{b}")
        a = b = x
    parts.append(f"{a}" if a == b else f"{a}-{b}")
    return ", ".join(parts)


# ----------------------------------------------------------------------------------------
# element and node numbering of ARCOPY (framekit.geometry)
# ----------------------------------------------------------------------------------------
def column_id(nb, storey, line):
    return (storey - 1) * (nb + 1) + line


def beam_id(nf, nb, floor, bay):
    return nf * (nb + 1) + (floor - 1) * nb + bay


def node_id(nb, floor, line):
    return floor * (nb + 1) + line


def position_of(kind, ident, nf, nb):
    """(level, position) of an element or node: beams (floor, bay), columns (storey, line), nodes (floor, line)."""
    ncol = nf * (nb + 1)
    if kind == "nodes":
        return (ident - 1) // (nb + 1), (ident - 1) % (nb + 1) + 1
    if kind == "columns":
        return (ident - 1) // (nb + 1) + 1, (ident - 1) % (nb + 1) + 1
    k = ident - ncol - 1
    return k // nb + 1, k % nb + 1


def level_range(kind, nf):
    return list(range(0, nf + 1)) if kind == "nodes" else list(range(1, nf + 1))


def position_range(kind, nb):
    return list(range(1, nb + 1)) if kind == "beams" else list(range(1, nb + 2))


def expand_positions(kind, levels, positions, nf, nb):
    """Element (or node) numbers of the rows 'levels x positions', floor by floor, left to right."""
    out = []
    for lv in levels:
        for p in positions:
            if kind == "beams":
                out.append(beam_id(nf, nb, lv, p))
            elif kind == "columns":
                out.append(column_id(nb, lv, p))
            else:
                out.append(node_id(nb, lv, p))
    return out


# ----------------------------------------------------------------------------------------
# inputs of a run -> one dictionary
# ----------------------------------------------------------------------------------------
def _heights(g):
    """Interstorey heights of a Geometry (also of runs made before the storey heights existed)."""
    hs = getattr(g, "storey_heights", None)
    return list(hs) if hs else [g.floor_height] * int(g.num_floors)


def _section(sec, with_type=False):
    out = {"type": "column" if str(getattr(sec, "section_role", "beam")).lower() == "column" else "beam"} \
        if with_type else {}
    out.update({
        "b_mm": _num(sec.b_mm),
        "h_mm": _num(sec.h_mm),
        "cover_mm": _num(sec.cover_mm),
        "top_bars": {"number": int(sec.n_top), "diameter_mm": _num(sec.phi_top_mm)},
        "bottom_bars": {"number": int(sec.n_bot), "diameter_mm": _num(sec.phi_bot_mm)},
        "side_bars": {"number_left": int(getattr(sec, "n_left", 0) or 0),
                      "number_right": int(getattr(sec, "n_right", 0) or 0),
                      "diameter_mm": _num(getattr(sec, "phi_side_mm", None))},
        "stirrups": {"diameter_mm": _num(sec.stirrup_phi_mm), "spacing_mm": _num(sec.stirrup_spacing_mm),
                     "spacing_critical_mm": _num(getattr(sec, "stirrup_spacing_critical_mm", None)),
                     "legs": int(sec.stirrup_legs)},
    })
    for kind in ("concrete", "steel"):                  # own materials (None = the default concrete / steel)
        if getattr(sec, kind, None):
            out[kind] = getattr(sec, kind)
    return out


def position_blocks(kind, ids, nf, nb):
    """Element numbers -> [(levels, positions), ...]: one rectangle when possible, otherwise one row per
    level (consecutive positions together)."""
    pos = [position_of(kind, i, nf, nb) for i in ids]
    levels = sorted({p[0] for p in pos})
    posits = sorted({p[1] for p in pos})
    if sorted(expand_positions(kind, levels, posits, nf, nb)) == sorted(ids):
        return [(levels, posits)]
    out = []
    for lv in levels:
        out.append(([lv], sorted(p[1] for p in pos if p[0] == lv)))
    return out


def _sections(ns, nf, nb):
    """Sections part of the project file: default sections, library and members with another section."""
    from framekit.frame_sections import builtin_sections, default_frame_sections, section_type
    fs = ns.get("frame_sections") or default_frame_sections(ns["column_sec"], ns["beam_sec"])
    lib, notes = fs["library"], fs.get("notes") or {}
    builtin = builtin_sections()
    elements = ns.get("elements") or {}
    members = {int(e): n for e, n in (fs.get("members") or {}).items()}
    defaults = {"beam": fs["default_beam"], "column": fs["default_column"]}
    used = set(defaults.values()) | set(members.values())
    # library: the sections of the file (and of this run), then the built-in ones; the built-in sections
    # that are not used and not changed are written only in the Excel file (as a list to choose from)
    entries = []
    order = [defaults["beam"], defaults["column"]]
    order += [n for n in lib if n not in order and n not in builtin]
    order += [n for n in builtin if n not in order]
    for name in order:
        sec = lib.get(name)
        same = name in builtin and (sec is None or sec == builtin[name][0])
        same_geometry = name in builtin and (sec is None or
                                             dataclasses.replace(sec, concrete=None, steel=None) == builtin[name][0])
        if sec is None:
            sec = builtin[name][0]
        if same:
            note = "built-in: " + builtin[name][1]
        elif same_geometry:
            note = "built-in: " + builtin[name][1] + " (own materials)"
        else:
            note = notes.get(name) or ""
            if note.startswith("built-in"):
                note = "changed in this file"
            if not note and name in defaults.values():
                note = "section of this model"
        entries.append((name, sec, note, same, name in used))
    rows = []
    for kind, et in (("columns", "column"), ("beams", "beam")):
        by_name = {}
        for eid in sorted(members):
            if eid in elements and elements[eid][2] == et and members[eid] != defaults[et]:
                by_name.setdefault(members[eid], []).append(eid)
        for name, ids in by_name.items():
            lk, pk = POSITION_KEYS[kind]
            for levels, posits in position_blocks(kind, ids, nf, nb):
                rows.append({"member": et, lk: id_spec(levels, level_range(kind, nf)),
                             pk: id_spec(posits, position_range(kind, nb)), "section": name})
    out = {"default_beam": defaults["beam"], "default_column": defaults["column"],
           "library": {name: _section(sec, with_type=True) for name, sec, _n, same, use in entries
                       if use or not same},
           "members": rows}
    out["_excel_library"] = [(name, _section(sec, with_type=True), note) for name, sec, note, _s, _u in entries]
    out["_member_names"] = {eid: name for eid, name in members.items()
                            if eid in elements and name != defaults[elements[eid][2]]}
    out["_types"] = {name: section_type(sec) for name, sec, _n, _s, _u in entries}
    return out


def _load_rows(loads, elements, nf, nb):
    """Loads of one case -> rows by position. Consecutive loads with the same type, direction and
    value are written together; the rows give back exactly the same loads, in the same order."""
    runs = []
    for L in loads:
        if L.element is not None:
            kind = "beams" if elements[L.element][2] == "beam" else "columns"
            ident = int(L.element)
        else:
            kind, ident = "nodes", int(L.node)
        pos = _num(round(L.position * 100.0, 9)) if (L.load_type == "point" and L.element is not None
                                                      and L.position is not None) else None
        key = (L.load_type, L.direction, _num(L.value), _num(L.w1), _num(L.w2), kind, pos)
        if runs and runs[-1][0] == key:
            runs[-1][1].append(ident)
        else:
            runs.append((key, [ident]))

    def row(key, levels, positions):
        from framekit.load_direction import to_file
        ltype, axis, value, w1, w2, kind, pos = key
        if ltype == "triangular":                  # Z- (down), Z+ (up), X+ (right), X- (left) and the size
            direction, w1, w2 = to_file(axis, w1, w2)
            d = {"type": ltype, "direction": direction, "w1": _num(w1), "w2": _num(w2)}
        else:
            direction, value = to_file(axis, value)
            d = {"type": ltype, "direction": direction, "value": _num(value)}
            if pos is not None:                       # point load on a member: % of the span from the left end
                d["position"] = pos
        lk, pk = POSITION_KEYS[kind]
        d["applied_to"] = kind
        d[lk] = id_spec(levels, level_range(kind, nf))
        d[pk] = id_spec(positions, position_range(kind, nb))
        return d

    out = []
    for key, ids in runs:
        kind = key[5]
        pos = [position_of(kind, i, nf, nb) for i in ids]
        levels = sorted({p[0] for p in pos})
        posits = sorted({p[1] for p in pos})
        if expand_positions(kind, levels, posits, nf, nb) == ids:          # one rectangle
            out.append(row(key, levels, posits))
            continue
        k = 0                                                              # one row per level, or per element
        while k < len(ids):
            lv = pos[k][0]
            j = k
            while j + 1 < len(ids) and pos[j + 1][0] == lv and pos[j + 1][1] > pos[j][1]:
                j += 1
            sub = [p[1] for p in pos[k:j + 1]]
            out.append(row(key, [lv], sub))
            k = j + 1
    return out


def _spectrum(p):
    p = dict(p)
    std = p.get("standard", "EC8")
    sp = {"standard": SPECTRUM_NAMES.get(std, std), "ag_g": _num(p["ag"] / G_STD)}
    if std == "NTC2008":
        keys = ("F0", "Tc_star", "soil_class", "topography", "damping_ratio")
    else:
        keys = ("soil_class", "spectrum_type", "damping_ratio", "importance_factor")
    for k in keys:
        if k in p:
            sp[k] = _num(p[k])
    sp["modal_combination"] = p.get("combo_method", "CQC")
    return sp


def _behaviour(q):
    out = {"q": _num(q.get("q"))}
    if q.get("ductility") is not None:
        out["ductility_class"] = q.get("ductility")
        out["regular_in_elevation"] = bool(q.get("regular_in_elevation"))
    return out


def _dls(d):
    return {"class": d.get("dls_class"), "nu": _num(d.get("nu"))}


def _no_none(d):
    return {k: v for k, v in d.items() if v is not None}


def _frame_materials(ns):
    """Materials by name of a run (also of runs made before they existed: one concrete and one steel)."""
    if ns.get("frame_materials"):
        return ns["frame_materials"]
    if ns.get("material") is None:
        return None
    from framekit.frame_materials import legacy_frame_materials
    ec2 = ns.get("ec2mat_input") or ns.get("ec2mat")
    wall = (ns.get("wall_E_MPa"), ns.get("wall_density")) if ns.get("wall_E_MPa") is not None else (None, None)
    return legacy_frame_materials(ns["material"], ec2, *wall)


def collect_inputs(ns, run_name=None):
    """All the inputs that exist in the workflow state `ns` (the variables saved by the checkpoints,
    or the variables of main.py). Parts that were not entered yet are left out."""
    def has(k):
        return k in ns and ns[k] is not None

    data = {
        "arcopy_project_file": FORMAT_VERSION,
        "project": {
            "name": run_name or ns.get("run_name") or "",
            "structure_type": ns.get("stype", "rc"),
            "written": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        },
    }
    nf = nb = None
    if has("geom"):
        g = ns["geom"]
        nb, nf = int(g.num_bays), int(g.num_floors)
        ncol = nf * (nb + 1)
        data["geometry"] = {
            "storey_heights_m": [_num(h) for h in _heights(g)],
            "bay_lengths_m": [_num(v) for v in g.bay_lengths],
            "numbering": {
                "nodes": f"1 to {(nf + 1) * (nb + 1)}, floor by floor from the base, left to right",
                "columns": f"elements 1 to {ncol}, storey by storey, left to right",
                "beams": f"elements {ncol + 1} to {ncol + nf * nb}, floor by floor, left to right",
            },
        }

    if "walls" in ns and ns["walls"] is not None:
        data["existing_walls"] = {
            "thickness_mm": _num(ns.get("wall_tw_mm", 200.0)),
            "E_MPa": _num(ns.get("wall_E_MPa", 30000.0)),
            "density_kg_m3": _num(ns.get("wall_density", 2500.0)),
            "panels": [{"storey": int(w.floor_top), "bay": int(w.bay_left)} for w in ns["walls"]],
        }
        _rebar = ns.get("wall_rebar") or {}
        if _rebar.get("vertical_bar_mm") is not None:          # the bars of the walls (framekit.wall_checks)
            for _k in ("vertical_bar_mm", "vertical_spacing_mm", "horizontal_bar_mm", "horizontal_spacing_mm",
                       "curtains", "cover_mm", "steel", "ties_per_m2", "tie_bar_mm"):
                _v = _rebar.get(_k)
                if _v is None and _k in ("ties_per_m2", "tie_bar_mm"):
                    continue
                data["existing_walls"][_k] = int(_v) if _k == "curtains" else (_v if _k == "steel" else _num(_v))

    if has("column_sec") and has("beam_sec"):
        data["sections"] = _sections(ns, nf, nb)

    fm = _frame_materials(ns)
    if fm is not None:
        data["materials"] = {
            "default_concrete": fm["default_concrete"], "default_steel": fm["default_steel"],
            "section_stiffness": ns.get("section_stiffness", "transformed"),
            "E_check_tolerance_pct": _num(fm.get("E_check_tolerance_pct", 10.0)),
            "concrete": [_no_none({"name": c.name, "kind": c.kind, "fck_MPa": _num(c.fck), "E_MPa": _num(c.E),
                                   "density_kg_m3": _num(c.density), "gamma_c": _num(c.gamma_c),
                                   "alpha_cc": _num(c.alpha_cc), "note": c.note or None})
                         for c in fm["concrete"].values()],
            "steel": [_no_none({"name": s.name, "kind": s.kind, "grade": s.grade or None, "fyk_MPa": _num(s.fyk),
                                "Es_MPa": _num(s.Es), "gamma_s": _num(s.gamma_s), "note": s.note or None})
                      for s in fm["steel"].values()],
        }
        if "existing_walls" in data:
            w = data["existing_walls"]
            data["existing_walls"] = {"thickness_mm": w["thickness_mm"], "concrete": fm.get("walls"),
                                      **{k: v for k, v in w.items() if k not in ("thickness_mm", "E_MPa",
                                                                                 "density_kg_m3", "panels")},
                                      "panels": w["panels"]}

    if has("code_info"):
        ci = ns["code_info"]
        cb = {"seismic_code": ci.get("code")}
        if ci.get("code") == "EN1998-3":
            cb["knowledge_level"] = ci.get("knowledge_level")
            cb["confidence_factor"] = _num(ci.get("CF"))
        data["code_basis"] = cb

    if has("combo_basis"):                         # the code of the load combinations with all its values
        data["combination_basis"] = _plain(ns["combo_basis"])

    if has("cases") and has("elements") and nf is not None:
        loads = {}
        for name, lst in ns["cases"].items():
            if name == "SW":
                continue
            if not lst and name in ("G", "Q", "W+", "W-"):
                continue
            loads[name] = _load_rows(lst, ns["elements"], nf, nb)
        data["loads"] = loads
        if ns.get("load_cases_info"):
            data["load_cases"] = {n: {k: _num(d[k]) if k == "value" else d[k]
                                      for k in ("kind", "category", "value", "direction", "description") if d.get(k) is not None}
                                  for n, d in ns["load_cases_info"].items()}
        data["load_groups"] = None
        if has("load_groups"):
            lg = ns["load_groups"]
            data["load_groups"] = {
                "groups": {n: {"type": g.get("type"), "members": list(g.get("members", []))}
                           for n, g in lg.get("groups", {}).items()},
                "live_load_group": lg.get("Q"),
                "seismic_mass_group": lg.get("mass"),
            }
            if not has("combo_basis"):            # with the code of the load combinations: psi2 of each category
                data["load_groups"]["psi_seismic_mass"] = _num(lg.get("psi_mass"))
        combos = ns.get("combos") or {}
        data["user_combinations"] = {n: {k: _num(v) for k, v in combos[n].get("factors", {}).items()}
                                     for n in (ns.get("_user_combos") or []) if n in combos}

    # ---- analysis settings (asked step by step during the run)
    an = {}
    if has("cases"):
        an["sections_along_members"] = {"beam": ns.get("n_sections_beam"), "column": ns.get("n_sections_column")}
    if "run_checks" in ns:
        an["ec2_checks"] = _yes(ns["run_checks"])
    if "run_dynamics" in ns:
        md = {"run": _yes(ns["run_dynamics"])}
        if md["run"]:
            for key, var in (("modes", "nmodes"), ("cracked_stiffness_factor", "crack_factor"),
                             ("extra_mass_per_floor_kg", "extra_mass_floor"), ("rigid_diaphragm", "use_diaphragm")):
                if var in ns:
                    md[key] = _num(ns[var])
            if not has("load_groups") and not has("combo_basis") and "psi_mass_Q" in ns:
                md["psi_live_load_mass"] = _num(ns["psi_mass_Q"])
        an["modal"] = md
    if "run_rsa" in ns:
        rs = {"run": _yes(ns["run_rsa"])}
        if rs["run"]:
            if has("rsa_params"):
                rs["spectrum"] = _spectrum(ns["rsa_params"])
            if has("q_info"):
                rs["behaviour_factor"] = _behaviour(ns["q_info"])
            if has("dls"):
                rs["damage_limitation"] = _dls(ns["dls"])
        an["response_spectrum"] = rs
    if "run_th" in ns:
        th = {"run": _yes(ns["run_th"])}
        if th["run"] and has("th_params"):
            p = ns["th_params"]
            th["records"] = [{"file": r.get("file_path"), "dt_s": _num(r.get("dt")),
                              "scale_factor": _num(r.get("scale_factor")), "unit": r.get("accel_unit")}
                             for r in p.get("records", [])]
            th["damping_ratio"] = _num(p.get("damping_ratio"))
            th["rayleigh_mode_i"] = p.get("mode_i")
            th["rayleigh_mode_j"] = p.get("mode_j")
            th["analysis_dt_s"] = _num(p.get("dt_analysis"))
        an["time_history"] = th
    if "run_perf_summary" in ns:
        an["performance_summary"] = _yes(ns["run_perf_summary"])
    if an:
        data["analysis"] = an

    # ---- retrofit settings
    if "run_retrofit_opt" in ns:
        rt = {"run": _yes(ns["run_retrofit_opt"])}
        if rt["run"] and "search_method" in ns:
            rt["search_method"] = SEARCH_METHODS.get(ns["search_method"], ns["search_method"])
            if ns["search_method"] == 2 and "smart_budget" in ns:
                rt["bayesian_budget"] = _num(ns["smart_budget"])
            if ns["search_method"] == 1 and "max_global_candidates" in ns:
                mg = ns["max_global_candidates"]
                rt["screening_layouts"] = "all" if mg is None else int(mg)
            w = {}
            if "max_walls_per_layout" in ns:
                w["max_segments_per_layout"] = int(ns["max_walls_per_layout"])
            if "wall_thicknesses" in ns:
                w["thicknesses_mm"] = [_num(t) for t in ns["wall_thicknesses"]]
            if fm is not None:
                w["concrete"] = fm.get("new_walls")
            rt["walls"] = w
            j = {}
            if "max_jacket_t" in ns:
                j["max_thickness_mm"] = _num(ns["max_jacket_t"])
            if "max_jacket_dim_ratio" in ns:
                j["max_dimension_ratio"] = _num(ns["max_jacket_dim_ratio"])
            if fm is not None:
                j["concrete"], j["steel"] = fm.get("jacket_concrete"), fm.get("jacket_steel")
            rt["jacketing"] = j
            if "seismic_settings" in ns:
                ss = ns["seismic_settings"]
                sa = {"include": ss is not None}
                if ss is not None:
                    prev = ns.get("seis_settings")
                    same = prev is not None and dict(prev) == dict(ss)
                    if prev is not None:
                        sa["same_as_response_spectrum"] = same
                    if not same:
                        sa["spectrum"] = _spectrum(ss["rsa_params"])
                        sa["behaviour_factor"] = _behaviour(ss)
                        sa["damage_limitation"] = _dls(ss)
                        sa["cracked_stiffness_factor"] = _num(ss.get("stiffness_factor"))
                rt["seismic_action"] = sa
            if has("retrofit_cost_parameters"):
                rt["unit_costs"] = _plain(ns["retrofit_cost_parameters"])
        if "make_report" in ns:
            rt["report"] = _yes(ns["make_report"])
        data["retrofit"] = rt

    # ---- optional figures shown during the run (all figures are also saved in the run folder)
    fig = {}
    for key, var in (("plot_sections", "plot_sections_now"), ("ec2_table", "show_table"),
                     ("ec2_utilization_map", "show_structure_map")):
        if var in ns:
            fig[key] = _yes(ns[var])
    if "opt" in ns and str(ns["opt"]) in NVM_OPTIONS:
        fig["nvm_diagrams"] = NVM_OPTIONS[str(ns["opt"])]
        if str(ns["opt"]) == "1" and ns.get("nvm_combination"):
            fig["nvm_combination"] = ns["nvm_combination"]
    for key, var in (("mode_shapes_floor", "plot_floor_shapes"), ("mode_shapes_structure", "plot_struct_modes"),
                     ("spectrum", "plot_spectrum_now"), ("time_history_plots", "show_th_plots"),
                     ("jacketed_sections", "plot_jacketed_sections_now")):
        if var in ns:
            fig[key] = _yes(ns[var])
    if fig:
        data["figures"] = fig
    return data


# ----------------------------------------------------------------------------------------
# YAML (written by hand, so that comments and a fixed order are kept)
# ----------------------------------------------------------------------------------------
HEADER = """\
# ============================================================================
#  ARCOPY project file
#  All the inputs of one run; no results. Edit it and start a new run with it:
#      python main.py <this file>       (or type the file name at the first
#                                        question of main.py in Spyder)
#  Units: frame lengths in m, sections and bars in mm, forces in kN,
#         distributed loads in kN/m, stresses in MPa, masses in kg.
#  A value that is missing is asked in the console.
# ============================================================================
"""

COMMENTS = {
    ("geometry",): "Frame geometry. Bases are fixed. The number of storeys is the number of interstorey heights.",
    ("geometry", "numbering"): "Information only: numbers given by the program.",
    ("existing_walls",): "RC wall panels that already exist in the frame (one panel = one storey of one bay).",
    ("sections",): "Sections of the members. Every beam has the default beam section and every column the default\n"
                   "column section, except the members listed in members. The library holds the sections by name\n"
                   "(dimensions in mm); a name that is not in the library is taken from the built-in sections\n"
                   "B1-B10 (beams) and C1-C10 (columns). Bars on the top and bottom faces include the corner bars;\n"
                   "side bars are the intermediate bars of the left and right faces.",
    ("sections", "members"): "Members with another section, by position: beams by floors and bays, columns by storeys\n"
                             "and column lines (1 = left). Use all, one number, a range 1-3 or a list 1, 3.\n"
                             "A later row replaces an earlier one for the same member.",
    ("materials",): "Materials by name: every concrete and every reinforcing steel of the project. The sections\n"
                    "(sections > library > concrete / steel), the existing walls (existing_walls > concrete / steel)\n"
                    "and the retrofit (retrofit > jacketing / walls) use them by name; an empty name means the default one.\n"
                    "E and density are used in the analysis, fck and fyk in the Eurocode 2 checks.\n"
                    "kind: existing (with EN1998-3: mean values from tests, divided by the confidence factor) or new\n"
                    "(added by the retrofit: characteristic values, no confidence factor).",
    ("materials", "concrete"): "name, kind, fck_MPa, E_MPa (analysis), density_kg_m3, gamma_c, alpha_cc, note",
    ("materials", "steel"): "name, kind, grade (information), fyk_MPa, Es_MPa, gamma_s, note",
    ("code_basis",): "Seismic code: new building or existing building.",
    ("loads",): "Load cases. The self-weight (SW) is computed by the program and is not listed.\n"
                "Direction: Z- (down), Z+ (up), X+ (right) or X- (left); the value (w1, w2) is the size of the load, 0 or more.\n"
                "uniform = kN/m on beams or columns; point = kN on nodes, or on a beam or a column at its position along the span (position, % of the span); triangular = kN/m from w1 (start) to w2 (end).\n"
                "Position: beams by floors and bays; columns by storeys and column lines (1 = left);\n"
                "nodes by floors (0 = base) and column lines. Use all, one number, a range 1-3 or a list 1, 3.\n"
                "Position (point load on a beam or a column): % of the span from the left end of a beam, from the bottom of a column (0 to 100).",
    ("load_cases",): "What each load case of the sheet Loads is: G1 = permanent structural, G2 = permanent non-structural,\n"
                     "Q = variable with its category (A, B, C, D, E, F, G, H; I and K in NTC 2018; snow_nordic,\n"
                     "snow_high, snow_low): the category gives its psi (sheet Design data). Value and Direction: the size\n"
                     "of the uniform load on the beams it is given to (kN/m) and its direction, Z- (down), Z+ (up), X+ or X-,\n"
                     "as the step Loads of the web page (information: the loads themselves are the rows of the sheet Loads).\n"
                     "Cases not listed: G is G2, W+ and W- are the wind, any other case is Q of category A.",
    ("load_groups",): "Groups of load cases: Linear Add, Range Add or Envelope (null = no group). With the code of the load\n"
                      "combinations (sheet Design data) the groups are optional and hold variable loads only.",
    ("user_combinations",): "Combinations added to the automatic ones: name (starting with ULS_ or SLS_)\n"
                            "and factors of load cases or groups.",
    ("analysis",): "What is analysed and with which settings.",
    ("analysis", "time_history", "records"): "Acceleration files (path absolute, or relative to the folder of this file).",
    ("retrofit",): "Retrofit optimization: new shear walls and concrete jacketing.",
    ("retrofit", "unit_costs"): "Unit costs in EUR.",
    ("figures",): "Figures shown during the run (all figures are also saved in the run folder).",
}


def _scalar(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    s = str(v)
    plain_ok = s and all(c.isalnum() or c in "_-./+ ()" for c in s) and s[0] not in "-+ " and s[-1] != " " \
        and s.lower() not in ("null", "true", "false", "yes", "no", "on", "off", "y", "n", "~") \
        and not s.replace(".", "", 1).replace("-", "", 1).isdigit()
    if plain_ok:
        return s
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _flow(v):
    if isinstance(v, dict):
        return "{" + ", ".join(f"{_scalar(k)}: {_flow(x)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(_flow(x) for x in v) + "]"
    return _scalar(v)


def _is_simple(v):
    return not isinstance(v, (dict, list))


def _emit(d, lines, indent, path):
    pad = "  " * indent
    for k, v in d.items():
        if isinstance(k, str) and k.startswith("_"):          # internal (Excel only)
            continue
        p = path + (k,)
        if p in COMMENTS:
            if indent == 0:
                lines.append("")
            for c in COMMENTS[p].split("\n"):
                lines.append(f"{pad}# {c}")
        key = _scalar(k)
        note = NOTES.get(".".join(str(x) for x in p))
        tail = f"    # {note}" if note else ""
        if isinstance(v, dict):
            if not v:
                lines.append(f"{pad}{key}: {{}}")
            elif all(_is_simple(x) for x in v.values()) and len(v) <= 4 and indent >= 2:
                lines.append(f"{pad}{key}: {_flow(v)}")
            else:
                lines.append(f"{pad}{key}:")
                _emit(v, lines, indent + 1, p)
        elif isinstance(v, list):
            if not v or all(_is_simple(x) for x in v):
                lines.append(f"{pad}{key}: {_flow(v)}{tail}")
            else:
                lines.append(f"{pad}{key}:")
                for item in v:
                    lines.append(f"{pad}  - {_flow(item)}")
        else:
            lines.append(f"{pad}{key}: {_scalar(v)}{tail}")


def to_yaml(data):
    lines = []
    _emit(data, lines, 0, ())
    return HEADER + "\n".join(lines).lstrip("\n") + "\n"


def write_yaml(data, path):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(to_yaml(data))
    os.replace(tmp, path)


# ----------------------------------------------------------------------------------------
# Excel (the same content, one sheet per part)
# ----------------------------------------------------------------------------------------
def _flatten(d, prefix=""):
    """Nested dictionary -> rows (parameter path, value). Lists of numbers become '150; 200'."""
    rows = []
    for k, v in d.items():
        name = f"{prefix}{k}"
        if isinstance(v, dict):
            rows += _flatten(v, name + ".")
        elif isinstance(v, list):
            if all(_is_simple(x) for x in v):
                rows.append((name, "; ".join(_scalar(x) for x in v)))
            else:
                for i, item in enumerate(v, 1):
                    rows += _flatten(item, f"{name}[{i}].") if isinstance(item, dict) else [(f"{name}[{i}]", _flow(item))]
        else:
            rows.append((name, v))
    return rows


SHEET_PREFIX = {"Materials": "materials.", "Analysis": "analysis.", "Retrofit": "retrofit.", "Figures": "figures."}
HELP = (
    "ARCOPY project file: all the inputs of one run, no results.\n"
    "Edit the values (white cells) and start a new run with this file:\n"
    "    python main.py <this file>.xlsx     or, in Spyder, type the file name at the first question of main.py.\n"
    "Add or delete rows in the tables (storeys, bays, walls, sections, loads, groups, combinations) as needed. "
    "A missing value is asked in the console.\n"
    "Units: frame lengths in m, sections and bars in mm, forces in kN, distributed loads in kN/m, stresses in MPa, masses in kg."
)


LIBRARY_COLUMNS = [            # Excel column of the sheet Section library -> key of the section
    ("Name", None), ("Type", "type"), ("b (mm)", "b_mm"), ("h (mm)", "h_mm"), ("Cover (mm)", "cover_mm"),
    ("Top bars", "top_bars.number"), ("Top Ø (mm)", "top_bars.diameter_mm"),
    ("Bottom bars", "bottom_bars.number"), ("Bottom Ø (mm)", "bottom_bars.diameter_mm"),
    ("Side bars left", "side_bars.number_left"), ("Side bars right", "side_bars.number_right"),
    ("Side Ø (mm)", "side_bars.diameter_mm"), ("Stirrup Ø (mm)", "stirrups.diameter_mm"),
    ("Stirrup spacing (mm)", "stirrups.spacing_mm"), ("Spacing in critical zones (mm)", "stirrups.spacing_critical_mm"),
    ("Stirrup legs", "stirrups.legs"), ("Concrete", "concrete"), ("Steel", "steel"), ("Note", None),
]
MEMBER_COLUMNS = ["Member", "Floor / storey", "Bay / column line", "Element (information)",
                  "Section (empty = default)", "Section used (information)", "Type (information)",
                  "Dimension b × h, mm (information)", "Note"]
SECTION_KV = {"default beam section": "default_beam", "default column section": "default_column"}


def _excel_sections(wb, data, new_sheet, header, put, dropdown, finish, note_font):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.workbook.defined_name import DefinedName
    from openpyxl.worksheet.datavalidation import DataValidation
    sec = data["sections"]
    g = data["geometry"]
    nf, nb = len(g["storey_heights_m"]), len(g["bay_lengths_m"])

    # ---- Section library
    ws = new_sheet("Section library",
                   "All the RC sections that can be used in the frame, by name (the names are used in the sheet Sections).\n"
                   "The first rows are the sections of this model, then the built-in sections of ARCOPY (beams B1-B10, "
                   "columns C1-C10).\n"
                   "To define a section by hand, add a row with a new name, its type and its data (mm). Bars on the top and "
                   "bottom faces include the corner bars;\n"
                   "side bars are the intermediate bars of the left and right faces (columns). An empty critical-zone "
                   "spacing means the same spacing as elsewhere.\n"
                   "Concrete and Steel: names of the sheet Materials (choose them from the list); empty = the default "
                   "concrete and steel of the sheet Materials.")
    header(ws, [c for c, _k in LIBRARY_COLUMNS])
    ws.row_dimensions[ws._r - 1].height = 44
    for j in range(1, len(LIBRARY_COLUMNS) + 1):
        ws.cell(row=ws._r - 1, column=j).alignment = Alignment(wrap_text=True, vertical="center")
    first = ws._r
    for name, d, note in sec["_excel_library"]:
        flat = dict(_flatten(d))
        vals = [name] + [flat.get(k) for _c, k in LIBRARY_COLUMNS[1:-1]] + [note]
        r = put(ws, vals)
        ws.cell(row=r, column=len(LIBRARY_COLUMNS)).font = note_font
    last = first + max(199, len(sec["_excel_library"]) + 100)
    dropdown(ws, f"B{first}:B{last}", ["beam", "column"])
    for j, names in ((len(LIBRARY_COLUMNS) - 2, "ConcreteNames"), (len(LIBRARY_COLUMNS) - 1, "SteelNames")):
        if names in wb.defined_names:
            dv = DataValidation(type="list", formula1=f"={names}", allow_blank=True)
            ws.add_data_validation(dv)
            col = get_column_letter(j)
            dv.add(f"{col}{first}:{col}{last}")
    wb.defined_names["SectionNames"] = DefinedName("SectionNames", attr_text=f"'Section library'!$A${first}:$A${last}")
    ws.freeze_panes = ws.cell(row=first, column=2)
    finish(ws)
    for j, w in enumerate([14, 8, 8, 8, 9, 8, 9, 9, 10, 9, 9, 9, 9, 10, 12, 8, 13, 13, 46], 1):
        ws.column_dimensions[get_column_letter(j)].width = w

    # ---- Sections: defaults and the section of each member
    ws = new_sheet("Sections",
                   "Section of each member. Every beam has the default beam section and every column the default column "
                   "section,\n"
                   "except the members with a name in the column Section (choose it from the list: the names of the sheet "
                   "Section library).\n"
                   "Members are given by position: beams by floor and bay, columns by storey and column line (1 = left). "
                   "A position can also be\n"
                   "all, a range (1-3) or a list (1, 3). A later row replaces an earlier one for the same member; a member "
                   "that is not listed takes the default section.\n"
                   "The grey columns show the section that each member will use, its type (RECT: rectangular RC) and its "
                   "dimension b × h (information).")
    header(ws, ["Parameter", "Section", "Note"])
    r_beam = put(ws, ["default beam section", sec["default_beam"], NOTES["sections.default_beam"]])
    r_col = put(ws, ["default column section", sec["default_column"], NOTES["sections.default_column"]])
    for r in (r_beam, r_col):
        ws.cell(row=r, column=3).font = note_font
        dv = DataValidation(type="list", formula1="=SectionNames", allow_blank=False)
        ws.add_data_validation(dv)
        dv.add(f"B{r}")
    ws._r += 1
    header(ws, MEMBER_COLUMNS)
    t0 = ws._r
    names = sec.get("_member_names") or {}
    mark = PatternFill("solid", fgColor="FFF2CC")
    grey = PatternFill("solid", fgColor="EDEDED")
    rows = [("column", s, c, column_id(nb, s, c)) for s in range(1, nf + 1) for c in range(1, nb + 2)]
    rows += [("beam", f, b, beam_id(nf, nb, f, b)) for f in range(1, nf + 1) for b in range(1, nb + 1)]
    for kind, lv, ps, eid in rows:
        r = put(ws, [kind, lv, ps, eid, names.get(eid), None, None, None, None], text_cols=(2, 3))
        ws.cell(row=r, column=4).font = Font(color="808080")
        lib = "'Section library'!$A:$D"                # name, type, b (mm), h (mm)
        for j, f in ((6, f'=IF(E{r}="",IF(A{r}="beam",$B${r_beam},$B${r_col}),E{r})'),
                     (7, f'=IF(F{r}="","","RECT")'),
                     (8, f'=IFERROR(VLOOKUP(F{r},{lib},3,FALSE)&" × "&VLOOKUP(F{r},{lib},4,FALSE),"")')):
            c = ws.cell(row=r, column=j, value=f)
            c.fill, c.font = grey, Font(color="404040")
        if eid in names:
            for j in range(1, 10):
                if j not in (6, 7, 8):
                    ws.cell(row=r, column=j).fill = mark
    t1 = ws._r - 1
    for r in range(ws._r, t1 + 200):                   # empty rows ready for more rows: text cells for positions
        for j in (2, 3):
            ws.cell(row=r, column=j).number_format = "@"
    dv = DataValidation(type="list", formula1="=SectionNames", allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"E{t0}:E{t1 + 200}")
    dropdown(ws, f"A{t0}:A{t1 + 200}", ["beam", "column"])
    ws.freeze_panes = ws.cell(row=t0, column=1)
    finish(ws)
    for c, w in zip("ABCDEFGHI", (24, 14, 18, 20, 22, 22, 12, 22, 30)):
        ws.column_dimensions[c].width = w


def _excel_combination_basis(ws, cbasis, header, put, dropdown, note_font):
    """Sheet Design data: the tables of the code of the load combinations (psi, gamma, ASCE 7 combinations)."""
    from framekit.combination_basis import CODES, full_basis, category_label
    b = full_basis(cbasis)
    c = CODES["codes"][b["code"]]
    ws._r += 1
    ws.cell(row=ws._r, column=1, value=f"{c['title']}: psi0, psi1, psi2 ({c['psi_clause']}). Empty = no value "
                                        f"(case by case). Change a value here; another code needs its own table "
                                        f"(write the file again from the web page or the console).").font = note_font
    ws._r += 1
    header(ws, ["Category", "psi0", "psi1", "psi2", "Note"])
    for k in c["psi_rows"]:
        p = b["psi"].get(k)
        r = put(ws, [k] + (list(p) if p else [None, None, None]) + [category_label(b["code"], k)])
        ws.cell(row=r, column=5).font = note_font
    if c["gamma_sets"]:
        ws._r += 1
        ws.cell(row=ws._r, column=1, value=f"Partial factors gamma ({c['gamma_clause']}): ARCOPY uses the set "
                                            f"{c['gamma_set_used']}. G1 = permanent structural, G2 = permanent "
                                            f"non-structural, Q = variable.").font = note_font
        ws._r += 1
        header(ws, ["Set", "Action", "Favourable", "Unfavourable", "Note"])
        for st in c["gamma_sets"]:
            for act in ("G1", "G2", "Q"):
                g = b["gamma"][st][act]
                put(ws, [st, act, g[0], g[1], "used by ARCOPY" if st == c["gamma_set_used"] else ""])
    if "asce" in b:
        ws._r += 1
        ws.cell(row=ws._r, column=1, value=f"Combinations ({c['combination_clause']}): factors of D (self-weight, G1, "
                                            f"G2), L, Lr, S and W; empty = 0. Kind: strength (ULS) or service "
                                            f"(SLS).").font = note_font
        ws._r += 1
        header(ws, ["ASCE combination", "Kind", "Label", "D", "L", "Lr", "S", "W"])
        first = ws._r
        for part, kind in (("combinations", "strength"), ("service", "service")):
            for r in b["asce"][part]:
                put(ws, [r["id"], kind, r.get("label", "")] + [r.get(t) for t in ("D", "L", "Lr", "S", "W")],
                    text_cols=(1,))
        dropdown(ws, f"B{first}:B{first + 60}", ["strength", "service"])


def write_excel(data, path):
    from openpyxl import Workbook
    from framekit.excel_frame_drawing import add_frame_drawing, add_point_labels
    from framekit.excel_materials import write_materials_sheet
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    wb.remove(wb.active)
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="1F4E79")
    note_font = Font(italic=True, color="595959")
    info_font = Font(color="808080")

    def new_sheet(title, note=None):
        ws = wb.create_sheet(title)
        ws._r = 1
        for line in (note or "").split("\n"):
            if line:
                ws.cell(row=ws._r, column=1, value=line).font = note_font
                ws._r += 1
        ws._r += 1 if note else 0
        ws._widths = {}
        return ws

    def width(ws, j, v):
        ws._widths[j] = max(ws._widths.get(j, 10), min(len(str(v)) + 2, 60) if v is not None else 10)

    def header(ws, cols):
        for j, h in enumerate(cols, 1):
            c = ws.cell(row=ws._r, column=j, value=h)
            c.font, c.fill = head_font, head_fill
            width(ws, j, h)
        ws._r += 1

    def put(ws, values, text_cols=(), info=False):
        for j, v in enumerate(values, 1):
            if isinstance(v, bool):
                v = "yes" if v else "no"
            c = ws.cell(row=ws._r, column=j, value=v)
            c.alignment = Alignment(horizontal="left", vertical="top")
            if j in text_cols:
                c.number_format = "@"
            if info:
                c.font = info_font
            width(ws, j, v)
        ws._r += 1
        return ws._r - 1

    def dropdown(ws, cells, choices):
        dv = DataValidation(type="list", formula1='"' + ",".join(choices) + '"', allow_blank=True)
        dv.error, dv.errorTitle = "Choose a value from the list.", "ARCOPY"
        ws.add_data_validation(dv)
        dv.add(cells)

    def kv_block(ws, rows, prefix):
        header(ws, ["Parameter", "Value", "Note"])
        for name, v in rows:
            full = prefix + name
            note = NOTES.get(full.split("[")[0] if "[" not in full else full, "")
            r = put(ws, [name, v, note])
            ws.cell(row=r, column=3).font = note_font
            last = name.split(".")[-1].split("[")[0]
            if last in CHOICES:
                dropdown(ws, f"B{r}", CHOICES[last])
            elif isinstance(v, bool):
                dropdown(ws, f"B{r}", ["yes", "no"])

    def finish(ws):
        for j, w in ws._widths.items():
            ws.column_dimensions[get_column_letter(j)].width = w

    # --- Design data (name of the project, seismic code, knowledge level)
    ws = new_sheet("Design data", HELP + "\nThis sheet: the name of the project, the seismic code with its knowledge level "
                                         "and the code of the load combinations with its tables (the step Design data "
                                         "of the web page).")
    rows = [(k, v) for k, v in data.get("project", {}).items()]
    rows += [(f"code_basis.{k}", v) for k, v in data.get("code_basis", {}).items()]
    cbasis = data.get("combination_basis")
    if cbasis:
        rows += [("combination_basis.code", cbasis.get("code")), ("combination_basis.tables_of", cbasis.get("code"))]
    kv_block(ws, rows, "project.")
    for r in range(1, ws.max_row + 1):          # notes of the code_basis and combination_basis rows
        name = ws.cell(row=r, column=1).value
        if isinstance(name, str) and name.startswith(("code_basis.", "combination_basis.")):
            ws.cell(row=r, column=3, value=NOTES.get(name, "")).font = note_font
    if cbasis:
        _excel_combination_basis(ws, cbasis, header, put, dropdown, note_font)
    ws.column_dimensions["A"].width = 30
    finish(ws)

    # --- Geometry
    if "geometry" in data:
        g = data["geometry"]
        ws = new_sheet("Geometry", "Frame geometry. Bases are fixed.\n"
                                   "One row per storey (from the ground storey up) and one row per bay (from the left).\n"
                                   "Add or delete rows to change the number of storeys or bays; number them 1, 2, 3 ... "
                                   "without gaps.\n"
                                   "The nodes and the members are numbered by the program: the drawing on the right and "
                                   "the sheet Nodes and elements show the numbers and follow the changes made here.")
        hs = g["storey_heights_m"]
        drawing_at = f"E{ws._r}"
        header(ws, ["Storey", "Interstorey height (m)", "Note"])
        for i, h in enumerate(hs, 1):
            put(ws, [i, h, "ground storey" if i == 1 else ("top storey" if i == len(hs) else "")])
        ws._r += 1
        header(ws, ["Bay", "Span (m)", "Note"])
        nbay = len(g["bay_lengths_m"])
        for i, L in enumerate(g["bay_lengths_m"], 1):
            put(ws, [i, L, "left bay" if i == 1 else ("right bay" if i == nbay else "")])
        finish(ws)
        ws.column_dimensions["A"].width = 12
        ws.column_dimensions["B"].width = 22
        ws.column_dimensions["C"].width = 18

    # --- Materials: concretes and steels by name (after Nodes and elements, which is added at the end)
    if "materials" in data:
        mat = data["materials"]
        if isinstance(mat.get("concrete"), list):
            write_materials_sheet(wb, mat)
        else:                                       # one concrete and one steel (earlier format)
            ws = new_sheet("Materials", COMMENTS[("materials",)])
            kv_block(ws, _flatten(mat), "materials.")
            finish(ws)

    def name_list(ws, key, names):
        """Drop-down list of the material names on the value cell of parameter `key`."""
        if names not in wb.defined_names:
            return
        for r in range(1, ws.max_row + 1):
            if ws.cell(row=r, column=1).value == key:
                dv = DataValidation(type="list", formula1=f"={names}", allow_blank=True)
                ws.add_data_validation(dv)
                dv.add(f"B{r}")

    # --- Existing walls
    if "existing_walls" in data:
        w = data["existing_walls"]
        ws = new_sheet("Existing walls", "RC wall panels that already exist in the frame: one row per panel (storey, bay).\n"
                                         "Leave the table empty if there is none.")
        from framekit.wall_checks import WALL_REINFORCEMENT_KEYS
        rows = [(k, v) for k, v in w.items() if k != "panels"]
        rows += [(k, None) for k in WALL_REINFORCEMENT_KEYS if k not in w]     # bars not known: empty rows to fill
        kv_block(ws, rows, "existing_walls.")
        name_list(ws, "concrete", "ConcreteNames")
        name_list(ws, "steel", "SteelNames")
        ws._r += 1
        header(ws, ["Storey", "Bay"])
        for p in w.get("panels", []):
            put(ws, [p["storey"], p["bay"]])
        finish(ws)

    # --- Sections: the library of sections and the section of each member
    if "sections" in data and "geometry" in data:
        _excel_sections(wb, data, new_sheet, header, put, dropdown, finish, note_font)

    # --- Load cases (the loads defined in the step Loads: what each case is)
    if data.get("load_cases") is not None or data.get("combination_basis"):
        ws = new_sheet("Load cases", COMMENTS[("load_cases",)])
        header(ws, ["Load", "Kind", "Category", "Value (kN/m)", "Direction", "Description"])
        first = ws._r
        for n, d in (data.get("load_cases") or {}).items():
            put(ws, [n, d.get("kind"), d.get("category"), d.get("value"), d.get("direction"), d.get("description")],
                text_cols=(1,))
        last = first + 100
        from framekit.combination_basis import CATEGORY_KEYS, CODES
        cb = data.get("combination_basis") or {}
        cats = [r for r in CODES["codes"][cb["code"]]["psi_rows"] if r not in ("wind", "thermal")] \
            if cb.get("code") in CODES["codes"] else CATEGORY_KEYS      # the categories of the code's table
        dropdown(ws, f"B{first}:B{last}", ["G1", "G2", "Q"])
        dropdown(ws, f"C{first}:C{last}", cats)
        dropdown(ws, f"E{first}:E{last}", DIRECTIONS)
        finish(ws)

    # --- Loads
    if "loads" in data:
        ws = new_sheet("Loads", COMMENTS[("loads",)])
        cols = ["Load case", "Type", "Direction", "Value", "w1", "w2", "Applied to", "Floors / storeys", "Bays / lines",
                "Position (% of the span, point load on a member)"]
        header(ws, cols)
        first = ws._r
        for case, rows in data["loads"].items():
            if not rows:
                put(ws, [case, "none"])
            for L in rows:
                lk, pk = POSITION_KEYS[L["applied_to"]]
                put(ws, [case, L["type"], L["direction"], L.get("value"), L.get("w1"), L.get("w2"),
                         L["applied_to"], L[lk], L[pk], L.get("position")], text_cols=(8, 9))
        last = first + 300
        for r in range(ws._r, last):              # empty rows ready for new loads: text cells for positions
            for j in (8, 9):
                ws.cell(row=r, column=j).number_format = "@"
        dropdown(ws, f"B{first}:B{last}", LOAD_TYPES + ["none"])
        dropdown(ws, f"C{first}:C{last}", DIRECTIONS)
        dropdown(ws, f"G{first}:G{last}", APPLIED_TO)
        ws._widths[8] = ws._widths[9] = 18
        finish(ws)

    # --- Load groups
    if "load_groups" in data:
        lg = data["load_groups"] or {"groups": {}, "live_load_group": None, "seismic_mass_group": None,
                                     "psi_seismic_mass": 0.3}
        ws = new_sheet("Load groups", COMMENTS[("load_groups",)] + " Load cases separated by ;\n"
                       "Groups are needed only with live load cases (cases other than G, Q, W+ and W-).")
        header(ws, ["Group", "Type", "Load cases"])
        first = ws._r
        for n, g in lg["groups"].items():
            put(ws, [n, g["type"], "; ".join(g["members"])], text_cols=(3,))
        dropdown(ws, f"B{first}:B{first + 50}", GROUP_TYPES)
        ws._r += 1
        kv_block(ws, [(k, v) for k, v in lg.items() if k != "groups"], "load_groups.")
        finish(ws)

    # --- User combinations
    if "user_combinations" in data:
        ws = new_sheet("User combinations", COMMENTS[("user_combinations",)].replace("\n", " ")
                       + "\nOne row per factor. Leave the table empty if there is none.")
        header(ws, ["Combination", "Load case or group", "Factor"])
        for n, f in data["user_combinations"].items():
            for item, v in f.items():
                put(ws, [n, item, v])
        finish(ws)

    for title, part in (("Analysis", "analysis"), ("Retrofit", "retrofit"), ("Figures", "figures")):
        if part in data:
            ws = new_sheet(title, COMMENTS.get((part,)))
            kv_block(ws, _flatten(data[part]), part + ".")
            if part == "retrofit":
                for key, names in (("walls.concrete", "ConcreteNames"), ("jacketing.concrete", "ConcreteNames"),
                                   ("jacketing.steel", "SteelNames")):
                    name_list(ws, key, names)
            ws.column_dimensions["A"].width = 46
            finish(ws)
            ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width, 30)
    # --- Nodes and elements (after Geometry) and the same live drawing of the frame on the sheet Geometry
    if "geometry" in data:
        add_frame_drawing(wb, geometry_anchor=drawing_at)
    tmp = path + ".tmp.xlsx"
    wb.save(tmp)
    if "geometry" in data:
        add_point_labels(tmp)
    os.replace(tmp, path)


# ----------------------------------------------------------------------------------------
# entry points
# ----------------------------------------------------------------------------------------
def write_project_files(ns, folder, run_name, quiet=False):
    """Writes project_<run name>.yaml and .xlsx in `folder`. Never stops the run: a problem is only printed."""
    try:
        data = collect_inputs(ns, run_name)
        base = os.path.join(folder, f"project_{run_name}")
        write_yaml(data, base + ".yaml")
        try:
            write_excel(data, base + ".xlsx")
        except PermissionError:
            print(f"[project file] {os.path.basename(base)}.xlsx is open in Excel and was not updated.")
        except ImportError:
            print(f"[project file] {os.path.basename(base)}.xlsx not written: the package openpyxl is not installed "
                  f"(in the Spyder console: %pip install openpyxl, then restart the kernel). The .yaml file is written.")
        if not quiet:
            print(f"[project file] inputs written to {os.path.basename(base)}.yaml and .xlsx")
        return base + ".yaml"
    except Exception as exc:                                  # the project file must never break an analysis
        print(f"[project file] not written ({type(exc).__name__}: {exc})")
        return None


def export_run(run_dir):
    """Project files of an existing run, made from its last saved step."""
    run_dir = os.path.abspath(run_dir)
    snaps = sorted(glob.glob(os.path.join(run_dir, "_checkpoints", "step_*.pkl")))
    if not snaps:
        raise FileNotFoundError(f"No saved step found in {os.path.join(run_dir, '_checkpoints')}")
    with open(snaps[-1], "rb") as f:
        state = pickle.load(f)
    return write_project_files(state, run_dir, os.path.basename(run_dir.rstrip("/\\")))
