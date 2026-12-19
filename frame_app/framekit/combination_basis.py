"""Load combinations from the code chosen in Design data: EN 1990, NTC 2018 or ASCE/SEI 7-22.

The tables of each code (psi of the variable loads, partial factors gamma, the ASCE 7 combinations) are in
combination_codes.json, the same file the web page shows (web/build.py puts it in the page). A project file can
change any value (combination_basis.psi, .gamma, .asce); what it leaves out is the code's value.

What each load case is comes from load_cases (the loads defined in the step Loads): G1 = permanent structural,
G2 = permanent non-structural, Q = variable with its category (A, B, ... H, I, K, snow). The self-weight SW is G1.
Cases not listed there: G = G2, W+ and W- = wind, any other case (Q, live01 ...) = Q of category A.

Roof snow: the case SNOW (a uniform load on the roof beams) is a variable load with a snow category of the code's
table (snow_low up to 1000 m of altitude, snow_high above, snow_nordic in the Nordic countries of EN 1990); its psi0,
psi1 and psi2 are the code's. It is a variable action of its own: leading in turn (ULS_S_leading) and accompanying with
psi0, and in the seismic mass with psi2.

Live loads: two or more live load cases (Q, not snow) are combined by default as pattern loading, the group Q_LIVE =
Range Add of the cases, and this group is the variable action Q. The seismic mass uses all the cases together
(Q_LIVE_SEISM = Linear Add) with psi2 of their category. A project file or the console can define other groups.

A project file without combination_basis keeps the fixed Eurocode set of the earlier versions
(combinations.build_eurocode_combinations).
"""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WIND_CASES = ("W+", "W-")
KINDS = ("G1", "G2", "Q")
SNOW_CASE = "SNOW"                    # the roof snow load; its category is a snow row of the code's table
SNOW_DEFAULT_CATEGORY = "snow_low"    # altitude up to 1000 m (every code has this row)
AUTO_Q_GROUP = "Q_LIVE"               # Range Add of the live load cases = the action Q
AUTO_MASS_GROUP = "Q_LIVE_SEISM"      # Linear Add of the same cases = the live load of the seismic mass


def is_snow(category):
    """True for a snow category (snow_low, snow_high, snow_nordic)."""
    return str(category or "").split("+")[0].startswith("snow")


def codes():
    """The tables of the codes (combination_codes.json)."""
    with open(os.path.join(HERE, "combination_codes.json"), encoding="utf-8") as f:
        return json.load(f)


CODES = codes()
CODE_KEYS = list(CODES["codes"])
CATEGORY_KEYS = [c["key"] for c in CODES["categories"]]


def default_basis(code):
    """combination_basis with the code's own values."""
    c = CODES["codes"][code]
    out = {"code": code, "psi": copy.deepcopy(c["psi"]), "gamma": copy.deepcopy(c["gamma"])}
    if "asce" in c:
        out["asce"] = copy.deepcopy(c["asce"])
    return out


def full_basis(basis):
    """The project's combination_basis with every value: the code's value where the file has none."""
    if not basis:
        return None
    code = basis["code"]
    out = default_basis(code)
    for k, v in (basis.get("psi") or {}).items():
        if v is not None:                              # no value: the code's (none for NTC 2018 I and K)
            out["psi"][k] = [float(x) for x in v]
    for s, acts in (basis.get("gamma") or {}).items():
        for a, v in (acts or {}).items():
            out["gamma"].setdefault(s, {})[a] = [float(x) for x in v]
    if basis.get("asce"):
        a = basis["asce"]
        if a.get("combinations") is not None:
            out["asce"]["combinations"] = copy.deepcopy(a["combinations"])
        if a.get("service") is not None:
            out["asce"]["service"] = copy.deepcopy(a["service"])
    return out


def case_kinds(case_names, load_cases=None):
    """{case: {"kind": G1|G2|Q|W, "category": key or None}} for the cases of a run (SW included)."""
    load_cases = load_cases or {}
    out = {"SW": {"kind": "G1", "category": None}}
    for c in case_names:
        if c == "SW":
            continue
        if c in WIND_CASES:
            out[c] = {"kind": "W", "category": "wind"}
            continue
        d = load_cases.get(c) or {}
        kind = d.get("kind") or ("G2" if c == "G" else "Q")
        default_cat = SNOW_DEFAULT_CATEGORY if c == SNOW_CASE else "A"
        out[c] = {"kind": kind, "category": (d.get("category") or default_cat) if kind == "Q" else None}
    return out


def live_cases(case_dict, load_cases=None):
    """The live load cases (variable loads Q with loads, not snow), in the order of the cases."""
    kinds = case_kinds(list(case_dict), load_cases)
    return [c for c, k in kinds.items() if k["kind"] == "Q" and case_dict.get(c) and not is_snow(k["category"])]


def auto_live_groups(case_dict, load_cases=None):
    """The default load groups for two or more live load cases: Q = Range Add (pattern loading) of the cases and the
    seismic mass with all of them together. None for fewer than two live cases (a single case is one load)."""
    live = live_cases(case_dict, load_cases)
    if len(live) < 2:
        return None
    return {"groups": {AUTO_Q_GROUP: {"type": "Range Add", "members": list(live)},
                       AUTO_MASS_GROUP: {"type": "Linear Add", "members": list(live)}},
            "Q": AUTO_Q_GROUP, "mass": AUTO_MASS_GROUP, "psi_mass": 0.3, "automatic": True}


def category_label(code, key):
    c = CODES["codes"][code]
    return c.get("labels", {}).get(key) or next((x["label"] for x in CODES["categories"] if x["key"] == key),
                                                {"wind": "Wind", "thermal": "Temperature (non-fire)"}.get(key, key))


# -------------------------------------------------------------------------------------------------------------------
# combinations
# -------------------------------------------------------------------------------------------------------------------
def build_basis_combinations(case_dict, basis, load_cases=None, load_groups=None):
    """ULS and SLS combinations of the chosen code.

    EN 1990 and NTC 2018 (set STR / A1, expression 6.10 / 2.5.1): each variable action leading in turn, the others
    with psi0; with wind also the wind leading with the permanent actions favourable (gamma inf) and no gravity
    variable load. SLS characteristic, frequent (each action leading) and quasi-permanent. All Q cases of one
    category are one action; W+ and W- are the two directions of the wind (never together).
    ASCE 7-22: the strength combinations of the table (D = SW + G1 + G2, L, Lr, S, W), each with W+ and W-,
    and the service combinations. The quasi-permanent combination SW + G + sum psi2 Q is the seismic mass and the
    gravity part of the seismic combination in every code (ARCOPY's seismic analysis is EC8).
    """
    from framekit.combinations import make_combo
    b = full_basis(basis)
    code = b["code"]
    groups = (load_groups or {}).get("groups") or {}
    kinds = case_kinds([c for c in case_dict if case_dict.get(c) or c in groups], load_cases)

    perms = [c for c, k in kinds.items() if k["kind"] in ("G1", "G2") and (case_dict.get(c) or c == "SW")]
    winds = [w for w in WIND_CASES if case_dict.get(w)]

    # variable gravity actions: one per category ({category: [items]}); with load groups the group used as Q
    actions = {}
    if groups:
        from framekit.combinations import _all_members
        q = (load_groups or {}).get("Q")
        in_q = set()
        if q:
            cats = _group_categories(q, groups, kinds)
            actions[cats[0] if len(cats) == 1 else "+".join(cats)] = [q]
            in_q = set(_all_members(q, groups))
        for c, k in kinds.items():                     # variable loads outside the group Q (snow ...): their own actions
            if k["kind"] == "Q" and case_dict.get(c) and c not in in_q:
                actions.setdefault(k["category"], []).append(c)
    else:
        for c, k in kinds.items():
            if k["kind"] == "Q" and case_dict.get(c):
                actions.setdefault(k["category"], []).append(c)

    def psi(cat):
        if "+" in cat:                                 # a group with several categories: the largest psi
            rows = [b["psi"][x] for x in cat.split("+")]
            return [max(r[i] for r in rows) for i in range(3)]
        return b["psi"][cat]

    out = {}

    def add(name, items, note):
        items = {k: v for k, v in items.items() if abs(v) > 1e-15}
        out[name] = make_combo(case_dict, items, groups, note)

    def perm_items(which):                             # which = 1 (unfavourable) or 0 (favourable)
        return {c: b["gamma"][_set_used(code)][kinds[c]["kind"]][which] for c in perms}

    if code.startswith("ASCE"):
        _asce_combinations(b, kinds, perms, actions, winds, add)
    else:
        gq = b["gamma"][_set_used(code)]["Q"][1]
        n_snow = sum(1 for a in actions if is_snow(a))
        n_other = len(actions) - n_snow

        def lab(cat):                                   # Q (live loads), S (snow); the category when several share a letter
            if is_snow(cat):
                return "S" if n_snow == 1 else "S_" + cat.replace("snow_", "")
            return "Q" if n_other <= 1 else "Q_" + cat.replace("+", "_")
        wopts = winds or [None]
        if not actions and not winds:
            add("ULS_permanent", perm_items(1), "ULS: permanent actions only")
            add("SLS_char", {c: 1.0 for c in perms}, "SLS characteristic: permanent actions only")
        for wd in wopts:
            sfx = f"_{wd}" if wd else ""
            for cat, items in actions.items():          # a gravity variable action leading
                it = perm_items(1)
                _put(it, items, gq)
                for c2, i2 in actions.items():
                    if c2 != cat:
                        _put(it, i2, gq * psi(c2)[0])
                if wd:
                    it[wd] = gq * b["psi"]["wind"][0]
                add(f"ULS_{lab(cat)}_leading{sfx}", it,
                    f"ULS ({lab(cat)} leading{', ' + wd + ' accompanying' if wd else ''})")
            if wd:                                        # the wind leading, permanent unfavourable and favourable
                it = perm_items(1)
                it[wd] = gq
                for c2, i2 in actions.items():
                    _put(it, i2, gq * psi(c2)[0])
                add(f"ULS_{wd}_leading", it, f"ULS ({wd} leading)")
                it = perm_items(0)
                it[wd] = gq
                add(f"ULS_{wd}_leading_Gfav", it, f"ULS ({wd} leading, permanent actions favourable)")
            # SLS characteristic and frequent
            for cat, items in actions.items():
                one = len(actions) == 1
                it = {c: 1.0 for c in perms}
                _put(it, items, 1.0)
                for c2, i2 in actions.items():
                    if c2 != cat:
                        _put(it, i2, psi(c2)[0])
                if wd:
                    it[wd] = b["psi"]["wind"][0]
                add(("SLS_char" + sfx) if one else f"SLS_char_{lab(cat)}_leading{sfx}", it,
                    f"SLS characteristic ({lab(cat)} leading{', with ' + wd if wd else ''})")
                it = {c: 1.0 for c in perms}
                _put(it, items, psi(cat)[1])
                for c2, i2 in actions.items():
                    if c2 != cat:
                        _put(it, i2, psi(c2)[2])
                if wd:
                    it[wd] = b["psi"]["wind"][2]
                add(("SLS_frequent" + sfx) if one else f"SLS_frequent_{lab(cat)}_leading{sfx}", it,
                    f"SLS frequent ({lab(cat)} leading{', with ' + wd if wd else ''})")
            if wd:
                it = {c: 1.0 for c in perms}
                it[wd] = 1.0
                for c2, i2 in actions.items():
                    _put(it, i2, psi(c2)[0])
                add(f"SLS_char_{wd}_leading", it, f"SLS characteristic ({wd} leading)")
                it = {c: 1.0 for c in perms}
                it[wd] = b["psi"]["wind"][1]
                for c2, i2 in actions.items():
                    _put(it, i2, psi(c2)[2])
                add(f"SLS_frequent_{wd}_leading", it, f"SLS frequent ({wd} leading)")

    # quasi-permanent = seismic mass and gravity part of the seismic combination (EC8)
    qp = {c: 1.0 for c in perms}
    mass = (load_groups or {}).get("mass") if groups else None
    if groups:
        if mass:                                       # every member of the mass group with the psi2 of its category
            from framekit.combinations import _all_members    # (EN 1998-1 3.17, NTC 2018 2.5.7: sum of psi2,i Qk,i)
            for k, n in _all_members(mass, groups, 1.0).items():
                kk = kinds.get(k)
                if not kk or kk["kind"] != "Q":
                    continue
                p2 = (b["psi"].get(kk["category"]) or [0.0, 0.0, 0.0])[2]
                if p2 > 0:
                    qp[k] = qp.get(k, 0.0) + n * p2
        in_mass = set(_all_members(mass, groups, 1.0)) if mass else set()
        for cat, items in actions.items():             # the variable loads outside the groups (snow ...): psi2 of their category
            for c in items:
                if c in groups or c in in_mass:
                    continue
                p2 = (b["psi"].get(cat) or [0.0, 0.0, 0.0])[2]
                if p2 > 0:
                    qp[c] = qp.get(c, 0.0) + p2
    else:
        for cat, items in actions.items():
            _put(qp, items, psi(cat)[2])
    from framekit.combinations import combine_loadcases
    qp = {k: v for k, v in qp.items() if abs(v) > 1e-15}
    out["SLS_quasi_perm"] = {"loads": combine_loadcases(case_dict, qp), "factors": qp,
                             "note": "SLS quasi-permanent = seismic mass: permanent + psi2 x variable loads"}
    for g in groups:                                   # the groups themselves, to look at their results
        out[g] = make_combo(case_dict, {g: 1.0}, groups, f"Load group {g}: {groups[g]['type']}")
    return out


def _put(d, items, f):
    for c in items:
        d[c] = d.get(c, 0.0) + f


def _set_used(code):
    return CODES["codes"][code]["gamma_set_used"]


def _group_categories(item, groups, kinds):
    """Categories of the load cases in a group (sorted, at least one)."""
    from framekit.combinations import _all_members
    cats = sorted({kinds.get(c, {}).get("category") or "A" for c in _all_members(item, groups)
                   if kinds.get(c, {}).get("kind") == "Q"})
    return cats or ["A"]


def _asce_combinations(b, kinds, perms, actions, winds, add):
    """ASCE 7 combinations of the table: types D, L, Lr, S, W; absent types dropped, equal combinations once."""
    tmap = CODES["codes"][b["code"]]["type_of_category"]
    by_type = {"L": [], "Lr": [], "S": []}
    for cat, items in actions.items():
        t = tmap.get(cat.split("+")[0], "L")
        by_type[t].extend(items)
    seen = set()
    for part, prefix in (("combinations", "ULS_ASCE_"), ("service", "SLS_ASCE_")):
        for row in b["asce"].get(part) or []:
            wopts = winds if abs(float(row.get("W", 0) or 0)) > 1e-15 and winds else [None]
            for wd in wopts:
                it = {c: float(row.get("D", 0) or 0) for c in perms}
                for t in ("L", "Lr", "S"):
                    f = float(row.get(t, 0) or 0)
                    if abs(f) > 1e-15:
                        _put(it, by_type[t], f)
                if wd:
                    it[wd] = float(row["W"])
                key = (part, tuple(sorted((k, round(v, 9)) for k, v in it.items() if abs(v) > 1e-15)))
                if key in seen:
                    continue
                seen.add(key)
                name = prefix + str(row["id"]) + (f"_{wd}" if wd else "")
                add(name, it, f"ASCE 7 {row.get('label', row['id'])}" + (f" ({wd})" if wd else ""))


def summary_lines(basis, load_cases, case_names):
    """Lines that say what the combinations use (printed by ARCOPY)."""
    b = full_basis(basis)
    c = CODES["codes"][b["code"]]
    kinds = case_kinds(case_names, load_cases)
    out = [f"Load combinations: {c['title']}"]
    if not b["code"].startswith("ASCE"):
        g = b["gamma"][c["gamma_set_used"]]
        out.append(f"  partial factors ({c['gamma_set_used']}): G1 {g['G1'][1]:g} ({g['G1'][0]:g} favourable), "
                   f"G2 {g['G2'][1]:g} ({g['G2'][0]:g} favourable), Q {g['Q'][1]:g}")
    for name, k in kinds.items():
        if k["kind"] == "Q":
            p = b["psi"][k["category"]]
            out.append(f"  {name}: Q, {category_label(b['code'], k['category'])}: psi0 {p[0]:g}, psi1 {p[1]:g}, psi2 {p[2]:g}")
        elif k["kind"] in ("G1", "G2"):
            out.append(f"  {name}: {k['kind']}")
    return out


# -------------------------------------------------------------------------------------------------------------------
# checks and the seismic mass
# -------------------------------------------------------------------------------------------------------------------
class CategoryError(ValueError):
    pass


def check_categories(basis, load_cases, case_names):
    """Every variable load has a category of the table, with its three psi."""
    from framekit.project_read import ProjectFileError
    b = full_basis(basis)
    c = CODES["codes"][b["code"]]
    for name, k in case_kinds(case_names, load_cases).items():
        if k["kind"] != "Q":
            continue
        cat = k["category"]
        if cat not in c["psi_rows"]:
            raise ProjectFileError(f"load case {name}: the category {cat} is not in the table of {c['short']} "
                                   f"({', '.join(r for r in c['psi_rows'] if r not in ('wind', 'thermal'))}).")
        if b["psi"].get(cat) is None:
            raise ProjectFileError(f"load case {name}: {category_label(b['code'], cat)} has no psi in {c['short']} "
                                   f"(case by case): give its psi0, psi1, psi2 in Design data.")


def mass_psi2(basis, load_cases, case_names, load_groups=None):
    """The largest psi2 of the variable loads in the seismic mass (reported with the EC8 results)."""
    b = full_basis(basis)
    kinds = case_kinds(case_names, load_cases)
    cats = {k["category"] for k in kinds.values() if k["kind"] == "Q"}
    vals = [b["psi"][x][2] for x in cats if b["psi"].get(x)]
    return max(vals) if vals else 0.0


# -------------------------------------------------------------------------------------------------------------------
# console questions
# -------------------------------------------------------------------------------------------------------------------
def _ask_numbers(prompt, default, n, lo=0.0, hi=None):
    while True:
        raw = input(prompt).strip().replace(",", " ").split()
        if not raw:
            return default
        try:
            vals = [float(x) for x in raw]
        except ValueError:
            print(f"  Give {n} numbers separated by spaces, or Enter for the values in brackets.")
            continue
        if len(vals) != n or any(v < lo or (hi is not None and v > hi) for v in vals):
            print(f"  Give {n} numbers" + (f" between {lo:g} and {hi:g}" if hi is not None else f" of at least {lo:g}") + ".")
            continue
        return vals


def print_tables(basis):
    b = full_basis(basis)
    c = CODES["codes"][b["code"]]
    print(f"\n{c['title']}: psi0, psi1, psi2 ({c['psi_clause']})")
    for k in c["psi_rows"]:
        p = b["psi"].get(k)
        print(f"  {category_label(b['code'], k):<62s} " + ("case by case (no value)" if p is None else
                                                          "  ".join(f"{x:.2f}" for x in p)))
    if c["gamma_sets"]:
        print(f"Partial factors gamma, favourable / unfavourable ({c['gamma_clause']}); ARCOPY uses {c['gamma_set_used']}")
        for st in c["gamma_sets"]:
            g = b["gamma"][st]
            print(f"  {c['gamma_set_labels'][st]:<16s} G1 {g['G1'][0]:g}/{g['G1'][1]:g}   G2 {g['G2'][0]:g}/{g['G2'][1]:g}"
                  f"   Q {g['Q'][0]:g}/{g['Q'][1]:g}")
    if "asce" in b:
        print(f"Combinations ({c['combination_clause']}): factors of D, L, Lr, S, W")
        for part in ("combinations", "service"):
            for r in b["asce"][part]:
                print(f"  {'strength' if part == 'combinations' else 'service ':<8s} {r['id']:<4s} {r.get('label', '')}")


def ask_combination_basis():
    """Design data: the code of the load combinations and, if wanted, other values of its tables."""
    from framekit.input_helpers import ask_choice_def, ask_int_def
    print("\n--- Design data: load combinations ---")
    for i, k in enumerate(CODE_KEYS, 1):
        print(f"  {i}) {CODES['codes'][k]['title']}")
    code = CODE_KEYS[ask_int_def("Code of the load combinations [1]: ", default=1, min_val=1, max_val=len(CODE_KEYS)) - 1]
    b = default_basis(code)
    print_tables(b)
    c = CODES["codes"][code]
    if ask_choice_def("Change any value of these tables? (y/n) [n]: ", ["y", "n"], "n") == "y":
        print("  For each row: the values separated by spaces, or Enter to keep them.")
        for k in c["psi_rows"]:
            p = b["psi"].get(k)
            shown = "case by case" if p is None else " ".join(f"{x:g}" for x in p)
            v = _ask_numbers(f"  psi0 psi1 psi2, {category_label(code, k)} [{shown}]: ", p, 3, 0.0, 1.0)
            b["psi"][k] = v
        st = c["gamma_set_used"]                          # the set ARCOPY designs with (the others are not used)
        if st:
            for act in ("G1", "G2", "Q"):
                g = b["gamma"][st][act]
                b["gamma"][st][act] = _ask_numbers(f"  gamma {act} in {st}, favourable unfavourable [{g[0]:g} {g[1]:g}]: ",
                                                   g, 2, 0.0)
        if "asce" in b:
            for part in ("combinations", "service"):
                for r in b["asce"][part]:
                    cur = [float(r.get(t, 0) or 0) for t in ("D", "L", "Lr", "S", "W")]
                    v = _ask_numbers(f"  {part} {r['id']} ({r.get('label', '')}): D L Lr S W "
                                     f"[{' '.join(f'{x:g}' for x in cur)}]: ", cur, 5, -10.0)
                    for t, x in zip(("D", "L", "Lr", "S", "W"), v):
                        if abs(x) > 1e-15:
                            r[t] = x
                        else:
                            r.pop(t, None)
    return b


def ask_load_cases(cases, basis):
    """What each load case is (with the code of the load combinations only): G1, G2 or Q with its category."""
    from framekit.input_helpers import ask_choice_def
    if not basis:
        return {}
    c = CODES["codes"][basis["code"]]
    rows = [r for r in c["psi_rows"] if r not in ("wind", "thermal")]
    names = [n for n, v in cases.items() if v and n not in ("SW",) + WIND_CASES]
    if not names:
        return {}
    print("\n--- What each load case is (for the load combinations) ---")
    print("  G1 = permanent structural, G2 = permanent non-structural, Q = variable (its category gives its psi).")
    print("  Categories: " + "; ".join(f"{r} = {category_label(basis['code'], r)}" for r in rows))
    out = {}
    for n in names:
        d = case_kinds([n])[n]
        kind = ask_choice_def(f"  {n}: G1, G2 or Q [{d['kind']}]: ", ["g1", "g2", "q"], d["kind"].lower()).upper()
        item = {"kind": kind}
        if kind == "Q":
            got = ask_choice_def(f"  {n}: category [{d['category'] or 'A'}]: ", rows, d["category"] or "A")
            item["category"] = cat = next(r for r in rows if r.lower() == got)  # the row as the table writes it (A, snow_low)
            if basis["psi"].get(cat) is None:              # NTC 2018 I and K: case by case, the psi are given here
                basis["psi"][cat] = None
                while basis["psi"][cat] is None:
                    basis["psi"][cat] = _ask_numbers(f"  {category_label(basis['code'], cat)} has no psi in the code "
                                                     f"(case by case): psi0 psi1 psi2: ", None, 3, 0.0, 1.0)
        out[n] = item
    return out


def ask_load_groups_basis(cases, basis, load_cases):
    """Console, with the code of the load combinations. Two or more live load cases are combined as pattern loading
    by default (Q = Range Add of the cases; the seismic mass with all of them together); the groups can be changed.
    A single live load case, the snow and the wind are separate actions with the psi of the code."""
    from framekit.input_helpers import ask_choice_def
    from framekit.load_groups import ask_load_groups, print_load_groups
    live = live_cases(cases, load_cases)
    if len(live) < 2:
        return None
    auto = auto_live_groups(cases, load_cases)
    print("\n--- Live loads Q: pattern loading ---")
    print(f"  Q = Range Add of the live load cases {', '.join(live)}: each case counts only where it makes a result")
    print("  larger (pattern loading, as in SAP2000). The seismic mass uses all of them together with psi2 of their")
    print("  category. Snow and wind are separate variable actions, with the psi of the code.")
    print_load_groups(auto, psi_from_code=True)
    if ask_choice_def("Change the load groups? (y/n) [n]: ", ["y", "n"], "n") == "n":
        return auto
    groups_cases = {c: v for c, v in cases.items()
                    if c in live or c in WIND_CASES}      # snow is a separate action: not in the groups proposed here
    return ask_load_groups(groups_cases, psi_from_code=True)
