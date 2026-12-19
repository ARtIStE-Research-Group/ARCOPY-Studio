"""Section of every member of the existing frame.

All columns have the default column section and all beams the default beam section (the two
sections asked at the start of the run: column_sec and beam_sec), except the members that a
project file gives another section. These members are kept in a map

    element id -> RCSection

that is set once per run with apply_frame_sections(). Every routine that needs the existing section
of a member takes it from existing_section() (or section_of(), which first looks in the map of the
retrofitted sections), so that a member keeps its own section in the analyses, the Eurocode checks,
the jackets, the costs, the figures and the reports.

With an empty map (the default, and every run started from the console) all members have the
section of their type, exactly as in the earlier versions.

The sections of a run are stored in the run state as a plain dictionary (see make_frame_sections):

    {"library": {name: RCSection}, "default_beam": name, "default_column": name,
     "members": {element id: name}}            # members: only those that differ from the default
"""
DEFAULT_NAMES = {"beam": "BEAM_MODEL", "column": "COLUMN_MODEL"}

_MAP = {}                                    # element id -> RCSection (members with another section)
_NAMES = {}                                  # element id -> section name
_DEFAULT_NAMES = dict(DEFAULT_NAMES)         # names of the two default sections


# ----------------------------------------------------------------------------------------------
# the sections of a run
# ----------------------------------------------------------------------------------------------
def make_frame_sections(column_sec, beam_sec, library=None, default_beam=None, default_column=None,
                        members=None):
    """Dictionary with all the sections of a run (see the module text)."""
    lib = dict(library or {})
    db = default_beam or DEFAULT_NAMES["beam"]
    dc = default_column or DEFAULT_NAMES["column"]
    lib.setdefault(db, beam_sec)
    lib.setdefault(dc, column_sec)
    out = {"library": lib, "default_beam": db, "default_column": dc, "members": {}}
    for eid, name in (members or {}).items():
        out["members"][int(eid)] = str(name)
    return out


def default_frame_sections(column_sec, beam_sec):
    """One section for all columns and one for all beams (console input)."""
    return make_frame_sections(column_sec, beam_sec)


def apply_frame_sections(fs, elements=None):
    """Set the member map of this run from the dictionary of make_frame_sections (None = no map)."""
    if not fs:
        set_member_section_map({}, {}, None)
        return
    lib = fs["library"]
    defaults = {"beam": fs["default_beam"], "column": fs["default_column"]}
    sections, names = {}, {}
    for eid, name in (fs.get("members") or {}).items():
        eid = int(eid)
        if elements is not None:
            etype = elements[eid][2]
            if name == defaults[etype]:
                continue
        sections[eid] = lib[name]
        names[eid] = name
    set_member_section_map(sections, names, defaults)


def set_member_section_map(sections=None, names=None, default_names=None):
    _MAP.clear()
    _MAP.update({int(k): v for k, v in (sections or {}).items()})
    _NAMES.clear()
    _NAMES.update({int(k): str(v) for k, v in (names or {}).items()})
    _DEFAULT_NAMES.clear()
    _DEFAULT_NAMES.update(default_names or DEFAULT_NAMES)


def get_member_section_map():
    return dict(_MAP)


def has_member_sections():
    """True when some members do not have the default section of their type."""
    return bool(_MAP)


# ----------------------------------------------------------------------------------------------
# section of one member
# ----------------------------------------------------------------------------------------------
def _is_column(etype):
    return str(etype).strip().lower() == "column"


def existing_section(eid, etype, column_sec, beam_sec):
    """Section of the existing (not retrofitted) member."""
    sec = _MAP.get(int(eid))
    if sec is not None:
        return sec
    return column_sec if _is_column(etype) else beam_sec


def section_of(eid, etype, column_sec, beam_sec, element_sections=None):
    """Section used in the analysis: the retrofitted section when the member is in element_sections,
    otherwise the existing section."""
    if element_sections:
        sec = element_sections.get(int(eid))
        if sec is not None:
            return sec
    return existing_section(eid, etype, column_sec, beam_sec)


def existing_section_name(eid, etype):
    """Name of the existing section of a member (BEAM_MODEL / COLUMN_MODEL for the defaults of a
    console run)."""
    name = _NAMES.get(int(eid))
    if name:
        return name
    return _DEFAULT_NAMES["column" if _is_column(etype) else "beam"]


def existing_sections_of(elements, column_sec, beam_sec):
    """{element id: existing section} for all members."""
    return {int(e): existing_section(e, t, column_sec, beam_sec) for e, (_i, _j, t) in elements.items()}


def sections_in_use(elements, column_sec, beam_sec):
    """Sections of the existing frame, in order: default beam, default column, then the others by name.
    Returns a list of dicts {name, type, section, members (element ids), default (bool)}."""
    groups = {}
    for eid, (_i, _j, etype) in sorted(elements.items()):
        et = "column" if _is_column(etype) else "beam"
        name = existing_section_name(eid, et)
        g = groups.setdefault((et, name), {"name": name, "type": et, "members": [],
                                           "section": existing_section(eid, et, column_sec, beam_sec),
                                           "default": name == _DEFAULT_NAMES[et]})
        g["members"].append(int(eid))
    order = sorted(groups.values(), key=lambda g: (not g["default"], g["type"] != "beam", _natural(g["name"])))
    return order


def _natural(name):
    import re
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", str(name))]


# ----------------------------------------------------------------------------------------------
# built-in sections (presets of framekit.section_library): B1-B10 for beams, C1-C10 for columns
# ----------------------------------------------------------------------------------------------
def builtin_sections():
    """{name: (RCSection, description)} of the presets, in order (B1 ... B10, C1 ... C10)."""
    from framekit.section_library import BEAM_PRESETS, COLUMN_PRESETS, RCSection
    out = {}
    for presets, role in ((BEAM_PRESETS, "beam"), (COLUMN_PRESETS, "column")):
        for p in presets:
            d = dict(p)
            label = d.pop("label", "")
            name, _, text = label.partition(" ")
            d["section_role"] = role
            out[name] = (RCSection(**d), text.strip())
    return out


def section_type(sec):
    return "column" if str(getattr(sec, "section_role", "beam")).lower() == "column" else "beam"


def members_text(ids):
    """[1, 2, 3, 7] -> '1-3, 7'."""
    ids = sorted(set(int(i) for i in ids))
    if not ids:
        return ""
    parts, a, b = [], ids[0], ids[0]
    for x in ids[1:]:
        if x == b + 1:
            b = x
            continue
        parts.append(f"{a}" if a == b else f"{a}-{b}")
        a = b = x
    parts.append(f"{a}" if a == b else f"{a}-{b}")
    return ", ".join(parts)


def section_size_text(sec):
    return f"{float(sec.b_mm):.0f}×{float(sec.h_mm):.0f}"


def print_frame_sections(elements, column_sec, beam_sec):
    """Console summary of the sections used by the members."""
    print("\nSections of the members:")
    for g in sections_in_use(elements, column_sec, beam_sec):
        s = g["section"]
        kind = g["type"] + ("s" if len(g["members"]) != 1 else "")
        tag = f"default {g['type']}" if g["default"] else f"{len(g['members'])} {kind}"
        print(f"  {g['name']:<14s} {section_size_text(s):>9s} mm  ({tag}): members {members_text(g['members'])}")
