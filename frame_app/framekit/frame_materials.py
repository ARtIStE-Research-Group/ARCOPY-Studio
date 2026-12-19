"""Materials of the frame by name: concrete and reinforcing steel.

A project can have several concretes and several steels. Every section of the library can have its own
concrete and its own steel (RCSection.concrete / RCSection.steel, None = the default material); the
existing walls have one concrete; the retrofit has the concrete and the steel of the jackets and the
concrete of the new walls.

The materials of a run are kept in the run state as a plain dictionary (see make_frame_materials):

    {"concrete": {name: Concrete}, "steel": {name: Steel},
     "default_concrete": name, "default_steel": name,
     "walls": name or None,                 # existing walls (None: default concrete)
     "new_walls": name or None,             # new walls of the retrofit (None: as the existing walls)
     "jacket_concrete": name or None,       # jackets (None: the materials of the jacketed member)
     "jacket_steel": name or None,
     "wall_steel": name or None,            # bars of the existing walls, project files only (None: default steel;
                                            # the run takes it from existing_walls.steel, framekit.wall_checks)
     "E_check_tolerance_pct": 10.0}         # information (Excel colours)

It is set once per run with set_frame_materials(). The routines that need the material of a member ask
it here with the member's section (ec2mat_for, member_Ec_Pa, member_Es_Pa, member_density ...).

Existing and new materials. With EN 1998-3 the strengths of the existing materials are mean values
from tests and are divided by the confidence factor CF; the materials added by the retrofit (kind
"new") are not. A jacketed member is computed with the concrete of the jacket over the whole section
(EN 1998-3, Annex A: monolithic member, concrete properties of the jacket over the full section); its
existing bars keep their steel and the jacket bars have the steel of the jacket.

A frame whose members all have the default materials (every run started from the console and every
project file of the earlier formats) is computed exactly as before: the functions below then return
the values that the caller passes (the run's own E, density and EC2 strengths).
"""
import copy
from dataclasses import dataclass

KINDS = ("existing", "new")
DEFAULT_CONCRETE_NAME = "CONCRETE"
DEFAULT_STEEL_NAME = "STEEL"
WALL_CONCRETE_NAME = "WALL_CONCRETE"
ES_DEFAULT_MPA = 200000.0


@dataclass
class Concrete:
    name: str
    kind: str = "existing"
    fck: float | None = None          # MPa; existing material with EN 1998-3: mean value fcm
    E: float = 30000.0                # MPa, used in the analysis
    density: float = 2500.0           # kg/m3
    gamma_c: float = 1.5
    alpha_cc: float = 0.85
    note: str = ""

    def ecm_ec2(self, code="EN1998-1"):
        """Ecm of EN 1992-1-1 Table 3.1 [MPa] for the strength given (information)."""
        if self.fck is None:
            return None
        fcm = self.fck if (code == "EN1998-3" and self.kind == "existing") else self.fck + 8.0
        return 22000.0 * (fcm / 10.0) ** 0.3


@dataclass
class Steel:
    name: str
    kind: str = "existing"
    grade: str = ""
    fyk: float | None = None          # MPa; existing material with EN 1998-3: mean value
    Es: float = ES_DEFAULT_MPA        # MPa
    gamma_s: float = 1.15
    note: str = ""


_ACTIVE = {"state": None, "CF": 1.0, "code": "EN1998-1", "cache": {}}


# ----------------------------------------------------------------------------------------------
# the materials of a run
# ----------------------------------------------------------------------------------------------
def make_frame_materials(concrete, steel, default_concrete, default_steel, walls=None, new_walls=None,
                         jacket_concrete=None, jacket_steel=None, tolerance_pct=10.0):
    return {"concrete": {c.name: c for c in concrete}, "steel": {s.name: s for s in steel},
            "default_concrete": default_concrete, "default_steel": default_steel,
            "walls": walls, "new_walls": new_walls, "jacket_concrete": jacket_concrete,
            "jacket_steel": jacket_steel, "E_check_tolerance_pct": float(tolerance_pct)}


def legacy_frame_materials(material, ec2mat_input=None, wall_E_MPa=None, wall_density=None):
    """One concrete and one steel (console input, project files of the earlier formats). The existing walls
    get their own concrete only when their E or density differ from the frame's."""
    c = Concrete(DEFAULT_CONCRETE_NAME, "existing", None, float(material.E), float(material.density))
    s = Steel(DEFAULT_STEEL_NAME, "existing")
    if ec2mat_input is not None:
        c.fck, c.gamma_c, c.alpha_cc = float(ec2mat_input.fck), float(ec2mat_input.gamma_c), float(ec2mat_input.alpha_cc)
        s.fyk, s.gamma_s = float(ec2mat_input.fyk), float(ec2mat_input.gamma_s)
    concretes, walls = [c], None
    if wall_E_MPa is not None and (float(wall_E_MPa) != c.E or float(wall_density) != c.density):
        concretes.append(Concrete(WALL_CONCRETE_NAME, "existing", None, float(wall_E_MPa), float(wall_density),
                                  note="walls (existing and new), as in the earlier version"))
        walls = WALL_CONCRETE_NAME
    return make_frame_materials(concretes, [s], c.name, s.name, walls=walls)


def set_frame_materials(fm, code_info=None):
    """Materials of this run (None: no materials, every member with the run's E and EC2 strengths)."""
    _ACTIVE["state"] = fm or None
    ci = code_info or {}
    _ACTIVE["code"] = ci.get("code") or "EN1998-1"
    cf = ci.get("CF") if _ACTIVE["code"] == "EN1998-3" else 1.0
    _ACTIVE["CF"] = float(cf) if cf else 1.0
    _ACTIVE["cache"] = {}


def get_frame_materials():
    return _ACTIVE["state"]


def materials_signature():
    """Changes when the materials of the run change (key of the cached analyses)."""
    st = _ACTIVE["state"]
    if not st:
        return None
    return (tuple(sorted((n, c.kind, c.fck, c.E, c.density, c.gamma_c, c.alpha_cc) for n, c in st["concrete"].items())),
            tuple(sorted((n, s.kind, s.fyk, s.Es, s.gamma_s) for n, s in st["steel"].items())),
            st["default_concrete"], st["default_steel"], st.get("walls"), st.get("new_walls"),
            st.get("jacket_concrete"), st.get("jacket_steel"), _ACTIVE["CF"])


def concrete(name):
    st = _ACTIVE["state"]
    return st["concrete"][name] if st else None


def steel(name):
    st = _ACTIVE["state"]
    return st["steel"][name] if st else None


def default_concrete():
    st = _ACTIVE["state"]
    return st["concrete"][st["default_concrete"]] if st else None


def default_steel():
    st = _ACTIVE["state"]
    return st["steel"][st["default_steel"]] if st else None


# ----------------------------------------------------------------------------------------------
# material of a section
# ----------------------------------------------------------------------------------------------
def is_jacketed(sec):
    try:
        return float(getattr(sec, "jacket_t_mm", 0.0) or 0.0) > 0.0
    except (TypeError, ValueError):
        return False


def section_material_names(sec):
    """(concrete, steel, jacket concrete, jacket steel) names of a section, defaults resolved. For a section
    without jacket the jacket names are those of the section."""
    st = _ACTIVE["state"]
    c = getattr(sec, "concrete", None) or st["default_concrete"]
    s = getattr(sec, "steel", None) or st["default_steel"]
    if is_jacketed(sec):
        jc = getattr(sec, "jacket_concrete", None) or st.get("jacket_concrete") or c
        js = getattr(sec, "jacket_steel", None) or st.get("jacket_steel") or s
    else:
        jc, js = c, s
    return c, s, jc, js


def _uses_defaults(sec):
    st = _ACTIVE["state"]
    c, s, jc, js = section_material_names(sec)
    return c == st["default_concrete"] and s == st["default_steel"] and jc == c and js == s


def section_concrete(sec):
    """Concrete of the section in the analysis and the checks: the jacket concrete for a jacketed section."""
    if not _ACTIVE["state"]:
        return None
    return concrete(section_material_names(sec)[2])


def core_concrete(sec):
    """Concrete of the existing member (the core of a jacketed section)."""
    if not _ACTIVE["state"]:
        return None
    return concrete(section_material_names(sec)[0])


def _cf(kind):
    return _ACTIVE["CF"] if kind == "existing" else 1.0


def _div(v, cf):
    return float(v) if cf == 1.0 else float(v) / float(cf)


def design_basis_strengths(c, s):
    """(fck, fyk) used in the checks: existing materials divided by the confidence factor (EN 1998-3)."""
    return _div(c.fck, _cf(c.kind)), _div(s.fyk, _cf(s.kind))


def ec2mat_for(sec, mat):
    """EC2 strengths of a section. mat: the run's strengths (default materials, CF applied), returned as it
    is when the section has the default materials."""
    st = _ACTIVE["state"]
    if st is None or mat is None or sec is None or _uses_defaults(sec):
        return mat
    c, s, jc, js = section_material_names(sec)
    key = (c, s, jc, js)
    cache = _ACTIVE["cache"]
    if key in cache:
        return cache[key]
    from framekit.data_models import EC2MaterialStrengths
    cc, ss = st["concrete"][jc], st["steel"][s]          # jacketed: jacket concrete over the whole section
    missing = [n for n, v in ((cc.name, cc.fck), (ss.name, ss.fyk)) if v is None]
    if missing:
        raise ValueError(f"material {missing[0]}: the strength (fck or fyk) is needed for the Eurocode 2 checks")
    fck, fyk = design_basis_strengths(cc, ss)
    m = EC2MaterialStrengths(fck=fck, fyk=fyk, gamma_c=float(cc.gamma_c), gamma_s=float(ss.gamma_s),
                             alpha_cc=float(cc.alpha_cc), Es=float(ss.Es))
    if js != s:
        sj = st["steel"][js]
        if sj.fyk is None:
            raise ValueError(f"material {sj.name}: the strength fyk is needed for the Eurocode 2 checks")
        m.fyk_j = _div(sj.fyk, _cf(sj.kind))
        m.gamma_s_j = float(sj.gamma_s)
        m.Es_j = float(sj.Es)
    cache[key] = m
    return m


def member_Ec_Pa(sec, Ec_Pa):
    """E of the concrete of a member [Pa]; Ec_Pa (the run's E) for the default concrete."""
    st = _ACTIVE["state"]
    if st is None or sec is None:
        return Ec_Pa
    c = section_material_names(sec)[2]
    if c == st["default_concrete"]:
        return Ec_Pa
    return st["concrete"][c].E * 1e6


def member_Es_Pa(sec, Es_Pa):
    """(Es of the existing bars, Es of the jacket bars or None) [Pa]; Es_Pa for the default steel."""
    st = _ACTIVE["state"]
    if st is None or sec is None:
        return Es_Pa, None
    _c, s, _jc, js = section_material_names(sec)
    es = Es_Pa if s == st["default_steel"] else st["steel"][s].Es * 1e6
    ej = None if js == s else (Es_Pa if js == st["default_steel"] else st["steel"][js].Es * 1e6)
    return es, ej


def member_weight_kN_m(sec, density, area_m2, g):
    """Self-weight of a member [kN/m]: density·g·A with the run's density for the default concrete; a
    jacketed section with another jacket concrete weighs core and jacket with their own densities."""
    st = _ACTIVE["state"]
    if st is None or sec is None:
        return density * g * area_m2 / 1000.0
    c, _s, jc, _js = section_material_names(sec)
    rho_c = density if c == st["default_concrete"] else st["concrete"][c].density
    rho_j = density if jc == st["default_concrete"] else st["concrete"][jc].density
    if rho_c == rho_j:
        return rho_c * g * area_m2 / 1000.0
    t = float(getattr(sec, "jacket_t_mm", 0.0) or 0.0)
    core = max(float(sec.b_mm) - 2 * t, 0.0) * max(float(sec.h_mm) - 2 * t, 0.0) * 1e-6
    return (rho_c * core + rho_j * (area_m2 - core)) * g / 1000.0


def jacket_density(base_sec, density):
    """Density of the jacket concrete added around base_sec; the run's density for the default concrete."""
    st = _ACTIVE["state"]
    if st is None:
        return density
    c = getattr(base_sec, "concrete", None) or st["default_concrete"]
    jc = st.get("jacket_concrete") or c
    return density if jc == st["default_concrete"] else st["concrete"][jc].density


def new_wall_material():
    """(E [Pa], density) of the new walls of the retrofit, or None when they are as the existing walls."""
    st = _ACTIVE["state"]
    if st is None or not st.get("new_walls") or st.get("new_walls") == (st.get("walls") or st["default_concrete"]):
        return None
    c = st["concrete"][st["new_walls"]]
    return c.E * 1e6, c.density


def wall_concrete_name():
    st = _ACTIVE["state"]
    return (st.get("walls") or st["default_concrete"]) if st else None


# ----------------------------------------------------------------------------------------------
# text
# ----------------------------------------------------------------------------------------------
def uses_of_materials(fs=None):
    """{material name: [what uses it]} for the report and the console."""
    st = _ACTIVE["state"]
    if not st:
        return {}
    out = {n: [] for n in list(st["concrete"]) + list(st["steel"])}
    lib = (fs or {}).get("library", {})
    for name, sec in lib.items():
        c = getattr(sec, "concrete", None) or st["default_concrete"]
        s = getattr(sec, "steel", None) or st["default_steel"]
        out.setdefault(c, []).append(f"section {name}")
        out.setdefault(s, []).append(f"section {name}")
    out.setdefault(st.get("walls") or st["default_concrete"], []).append("existing walls")
    out.setdefault(st.get("new_walls") or st.get("walls") or st["default_concrete"], []).append("new walls")
    if st.get("jacket_concrete"):
        out.setdefault(st["jacket_concrete"], []).append("jackets")
    if st.get("jacket_steel"):
        out.setdefault(st["jacket_steel"], []).append("jacket bars")
    if st.get("wall_steel"):
        out.setdefault(st["wall_steel"], []).append("bars of the existing walls")
    return out


def _kind_text(kind):
    """'existing building' or 'new': the words of the web page for the kind of a material."""
    return "existing building" if kind == "existing" else kind


def materials_table_rows(code="EN1998-1"):
    """Rows (list of dicts) of all the materials, for the report."""
    st = _ACTIVE["state"]
    if not st:
        return []
    rows = []
    for c in st["concrete"].values():
        e = c.ecm_ec2(code)
        rows.append({"Material": c.name, "Type": "concrete", "Existing building or new": _kind_text(c.kind),
                     "Strength (MPa)": c.fck, "E (MPa)": c.E,
                     "Ecm EC2 (MPa)": round(e) if e else None, "Density (kg/m3)": c.density,
                     "Partial factor": c.gamma_c, "Default": "yes" if c.name == st["default_concrete"] else ""})
    for s in st["steel"].values():
        rows.append({"Material": s.name, "Type": "steel" + (f" {s.grade}" if s.grade else ""),
                     "Existing building or new": _kind_text(s.kind), "Strength (MPa)": s.fyk, "E (MPa)": s.Es, "Ecm EC2 (MPa)": None,
                     "Density (kg/m3)": None, "Partial factor": s.gamma_s,
                     "Default": "yes" if s.name == st["default_steel"] else ""})
    return rows


def is_single_material():
    """True when the frame has one concrete and one steel (and the walls and the retrofit use them)."""
    st = _ACTIVE["state"]
    if not st:
        return True
    return len(st["concrete"]) == 1 and len(st["steel"]) == 1 and not st.get("jacket_concrete") \
        and not st.get("jacket_steel") and not st.get("new_walls")


def print_frame_materials(code_info=None):
    st = _ACTIVE["state"]
    if not st or is_single_material():
        return
    code = (code_info or {}).get("code", "EN1998-1")
    print("\nMaterials of the frame:")
    for c in st["concrete"].values():
        e = c.ecm_ec2(code)
        print(f"  concrete {c.name:14s} {c.kind:8s} fck {c.fck if c.fck is not None else '-':>6} MPa, "
              f"E {c.E:g} MPa" + (f" (EC2 {e:.0f} MPa)" if e else "") + f", density {c.density:g} kg/m3"
              + ("  [default]" if c.name == st["default_concrete"] else ""))
    for s in st["steel"].values():
        print(f"  steel    {s.name:14s} {s.kind:8s} fyk {s.fyk if s.fyk is not None else '-':>6} MPa, Es {s.Es:g} MPa"
              + (f", {s.grade}" if s.grade else "") + ("  [default]" if s.name == st["default_steel"] else ""))
    w = st.get("walls") or st["default_concrete"]
    print(f"  existing walls: {w}; new walls: {st.get('new_walls') or w}; jackets: "
          f"{st.get('jacket_concrete') or 'concrete of the member'} / {st.get('jacket_steel') or 'steel of the member'}")


def copy_frame_materials(fm):
    return copy.deepcopy(fm)
