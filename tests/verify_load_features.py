"""
ARCOPY 2.0.0 verification of the load features added on 17 December 2026:
  A) point load on a member, position as a percentage of the span (closed-form hand values, equilibrium, mass),
  B) the variable load Q of two or more live load cases is a Range Add (pattern loading): the envelope of the
     combination equals the explicit enumeration of every load pattern,
  C) the roof snow SNOW takes psi0, psi1, psi2 of the chosen code (EN 1990, NTC 2018, ASCE/SEI 7-22),
  D) the project file: a point load with its position, written and read back.
Run:  python tests/verify_load_features.py
"""
import itertools
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "frame_app"))

import openseespy.opensees as ops
from framekit.data_models import Geometry, Material, Load
from framekit.geometry import generate_nodes, generate_elements
from framekit.section_library import RCSection, COLUMN_PRESETS, BEAM_PRESETS
from framekit.loads import compute_self_weight
from framekit.opensees_model import ops_build_model, ops_apply_combo_loads, ops_run_static
from framekit.dynamics import compute_floor_masses_kg_from_line_loads
from framekit.diagrams import _nvm_arrays_for_element, nvm_envelope_for_combo
from framekit.point_loads import register_stations
from framekit.constants import G_STD as g

RESULTS = []


def check(name, value, expected, rtol=1e-3, atol=1e-9):
    ok = abs(value - expected) <= max(atol, rtol * abs(expected))
    RESULTS.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name:72s} code = {value:14.6f}   expected = {expected:14.6f}")


def section(d, **kw):
    d = dict(d)
    d.pop("label", None)
    d.update(kw)
    return RCSection(**d)


def solve(nodes, elems, loads, col, beam, geom):
    ops_build_model(nodes, elems, 30e9, 200e9, col, beam, geom=geom)
    ops_apply_combo_loads(nodes, elems, loads)
    assert ops_run_static() == 0
    ops.reactions()


# ------------------------------------------------------------
# A) point load on a member, position in % of the span from the left
# ------------------------------------------------------------
g1 = Geometry(1, 3.0, 1, [6.0])
n1, e1 = generate_nodes(g1), generate_elements(g1)
stiff = section(COLUMN_PRESETS[2], b_mm=2000, h_mm=2000)        # near-rigid columns: the beam is fixed at both ends
bm = section(BEAM_PRESETS[2], b_mm=300, h_mm=500)
bid = [e for e, v in e1.items() if v[2] == "beam"][0]
L, P = 6.0, 100.0

for pct in (25.0, 50.0):
    a = pct / 100.0 * L
    b = L - a
    loads = [Load("point", -P, element=bid, direction="vertical", position=pct / 100.0)]
    register_stations(loads)
    solve(n1, e1, loads, stiff, bm, g1)
    xg, yg, N, V, M, Lb, c, s = _nvm_arrays_for_element(bid, e1, loads, n1, npts=61)
    x = np.hypot(xg - xg[0], yg - yg[0])
    k = int(np.argmin(abs(x - a)))                                # the section just after the load
    tag = f"point load {P:g} kN at {pct:g} % of a 6 m fixed-end span"
    check(f"{tag}: total vertical reaction [kN]", sum(ops.nodeReaction(n, 2) for n in (1, 2)) / 1000, P)
    check(f"{tag}: left end moment (hogging -) [kNm]", M[0] / 1000, -P * a * b**2 / L**2, rtol=0.03)
    check(f"{tag}: right end moment [kNm]", M[-1] / 1000, -P * a**2 * b / L**2, rtol=0.03)
    # moment under the load of a fixed-end beam: 2 P a^2 b^2 / L^3 (sagging)
    check(f"{tag}: moment under the load, sagging [kNm]", M[k] / 1000, 2 * P * a**2 * b**2 / L**3, rtol=0.03)
    jump = V[k] - V[k - 1]
    check(f"{tag}: the shear steps by the load [kN]", jump / 1000, -P, rtol=1e-9)
    check(f"{tag}: the moment has no jump under the load [kNm]", (M[k] - M[k - 1]) / 1000, 0.0, atol=1e-6)
    check(f"{tag}: the sections include the load position [m]", float(x[k]), a, rtol=1e-9)

# the same load placed at the end of the span is a load on the node
loads0 = [Load("point", -P, element=bid, direction="vertical", position=0.0)]
solve(n1, e1, loads0, stiff, bm, g1)
check("point load at 0 %: acts on the left node, the left support takes it all [kN]",
      ops.nodeReaction(1, 2) / 1000, P, rtol=0.01)

# a horizontal point load at the top of a column (75 % from the bottom): shear and moment of the column
col_id = [e for e, v in e1.items() if v[2] == "column"][0]
hl = [Load("point", 10.0, element=col_id, direction="horizontal", position=0.75)]
register_stations(hl)
solve(n1, e1, hl, stiff, bm, g1)
check("horizontal point load 10 kN on a column: sum of base shears [kN]",
      -sum(ops.nodeReaction(n, 1) for n in (1, 2)) / 1000, 10.0)

# seismic mass: the load is shared between the end nodes by its position (floor beam: both nodes on the floor)
gm = Geometry(2, 3.0, 1, [6.0])
nm, em = generate_nodes(gm), generate_elements(gm)
b1 = [e for e, v in em.items() if v[2] == "beam"][0]
fm = compute_floor_masses_kg_from_line_loads(gm, nm, em, [Load("point", -40.0, element=b1, direction="vertical",
                                                                position=0.3)])
check("mass of a point load 40 kN on a floor beam [kg]", fm[1], 40e3 / g)
c1 = [e for e, v in em.items() if v[2] == "column" and nm[v[0]][1] == 0.0][0]       # ground-storey column
fm = compute_floor_masses_kg_from_line_loads(gm, nm, em, [Load("point", -40.0, element=c1, direction="vertical",
                                                                position=0.25)])
check("mass of a point load 40 kN at 25 % of a column: the 25 % at the top node goes to floor 1 [kg]",
      fm[1], 0.25 * 40e3 / g)

# ------------------------------------------------------------
# B) Q = Range Add of the live load cases: envelope = enumeration of the load patterns
# ------------------------------------------------------------
from framekit.combination_basis import (default_basis, auto_live_groups, build_basis_combinations, live_cases, CODES,
                                         SNOW_CASE)
from framekit.combinations import combine_loadcases
from framekit.loads import get_beam_id_at

g2 = Geometry(2, 3.0, 2, [5.0, 5.0])
n2, e2 = generate_nodes(g2), generate_elements(g2)
col2 = section(COLUMN_PRESETS[2], b_mm=400, h_mm=400)
beam2 = section(BEAM_PRESETS[2], b_mm=300, h_mm=500)
mat = Material("C", 30000, 2500)
beam_at = lambda fl, ba: get_beam_id_at(n2, e2, g2, fl, ba)
uni = lambda q, eid: Load("uniform", -q, element=eid, direction="vertical")
cases = {"SW": compute_self_weight(e2, mat, beam2, col2),
         "G": [uni(20.0, e) for e in (beam_at(1, 1), beam_at(1, 2), beam_at(2, 1), beam_at(2, 2))]
              + [Load("point", -40.0, element=beam_at(1, 2), direction="vertical", position=0.3)],
         "Q": [], "W+": [], "W-": [],
         "live01": [uni(10.0, beam_at(1, 1))], "live02": [uni(10.0, beam_at(1, 2))],
         "live03": [uni(10.0, beam_at(2, 1))], "live04": [uni(10.0, beam_at(2, 2))],
         SNOW_CASE: [uni(1.5, beam_at(2, 1)), uni(1.5, beam_at(2, 2))]}
register_stations(cases)
lci = {c: {"kind": "Q", "category": "A"} for c in ("live01", "live02", "live03", "live04")}
lci["G"] = {"kind": "G2"}
lci[SNOW_CASE] = {"kind": "Q", "category": "snow_low"}
basis = default_basis("EN1990")
check("live load cases found (not the snow)", float(len(live_cases(cases, lci))), 4.0)
lg = auto_live_groups(cases, lci)
check("automatic group Q_LIVE is a Range Add of the 4 live cases",
      float(lg["groups"]["Q_LIVE"]["type"] == "Range Add" and len(lg["groups"]["Q_LIVE"]["members"]) == 4), 1.0)
combos = build_basis_combinations(cases, basis, lci, lg)
c_q = combos["ULS_Q_leading"]
fq = c_q["loads"].terms
want = {"SW": 1.35, "G": 1.35, "Q_LIVE": 1.5, SNOW_CASE: 0.75}
check("ULS_Q_leading = 1.35 SW + 1.35 G + 1.5 Q_LIVE + 0.75 SNOW (EN 1990, snow psi0 = 0.5)",
      float(all(abs(dict((i, f) for f, i in fq).get(k, 0) - v) < 1e-12 for k, v in want.items()) and len(fq) == 4), 1.0)
c_s = combos["ULS_S_leading"]
want_s = {"SW": 1.35, "G": 1.35, SNOW_CASE: 1.5, "Q_LIVE": 1.05}
check("ULS_S_leading = 1.35 SW + 1.35 G + 1.5 SNOW + 1.05 Q_LIVE (live psi0 = 0.7)",
      float(all(abs(dict((i, f) for f, i in c_s["loads"].terms).get(k, 0) - v) < 1e-12 for k, v in want_s.items())), 1.0)

col_s, beam_s = col2, beam2
env = nvm_envelope_for_combo(n2, e2, c_q["loads"], 30e9, 200e9, col_s, beam_s, g2, ops_build_model,
                             ops_apply_combo_loads, ops_run_static, npts=21)
names = ["live01", "live02", "live03", "live04"]
Mmax = {e: None for e in e2}
Mmin = {e: None for e in e2}
for r in range(len(names) + 1):                              # every load pattern: 16 explicit combinations
    for subset in itertools.combinations(names, r):
        f = {"SW": 1.35, "G": 1.35, SNOW_CASE: 0.75, **{n: 1.5 for n in subset}}
        loads = combine_loadcases(cases, f)
        ops_build_model(n2, e2, 30e9, 200e9, col_s, beam_s, geom=g2)
        ops_apply_combo_loads(n2, e2, loads)
        assert ops_run_static() == 0
        for e in e2:
            Mx = _nvm_arrays_for_element(e, e2, loads, n2, npts=21)[4]
            Mmax[e] = Mx if Mmax[e] is None else np.maximum(Mmax[e], Mx)
            Mmin[e] = Mx if Mmin[e] is None else np.minimum(Mmin[e], Mx)
dmax = max(float(np.max(np.abs(env[e][4][0] - Mmax[e]))) for e in e2)
dmin = max(float(np.max(np.abs(env[e][4][1] - Mmin[e]))) for e in e2)
n_sec = len(env[beam_at(1, 2)][4][0])
print(f"       sections along the beam with the point load: {n_sec} (21 equally spaced + 2 at the load)")
check("Range Add vs 16 explicit patterns: largest difference of M max [N m]", dmax, 0.0, atol=1e-6)
check("Range Add vs 16 explicit patterns: largest difference of M min [N m]", dmin, 0.0, atol=1e-6)
lin = {"SW": 1.35, "G": 1.35, SNOW_CASE: 0.75, **{n: 1.5 for n in names}}       # all cases together (Linear Add)
ops_build_model(n2, e2, 30e9, 200e9, col_s, beam_s, geom=g2)
ll = combine_loadcases(cases, lin)
ops_apply_combo_loads(n2, e2, ll)
assert ops_run_static() == 0
Mlin = {e: _nvm_arrays_for_element(e, e2, ll, n2, npts=21)[4] for e in e2}
gap = max(float(np.max(env[e][4][0] - Mlin[e])) for e in e2)
check("pattern loading gives larger sagging moments than the sum of all cases [kNm]", float(gap > 1.0), 1.0)

# ------------------------------------------------------------
# C) snow: psi of the chosen code
# ------------------------------------------------------------
cs = {"SW": [Load("uniform", -1.0, element=1, direction="vertical")], "G": [Load("uniform", -5.0, element=1, direction="vertical")],
      "live": [Load("uniform", -2.0, element=1, direction="vertical")], "SNOW": [Load("uniform", -1.0, element=1, direction="vertical")],
      "W+": [], "W-": []}
for code, cat, p in (("EN1990", "snow_low", (0.5, 0.2, 0.0)), ("EN1990", "snow_high", (0.7, 0.5, 0.2)),
                     ("NTC2018", "snow_low", (0.5, 0.2, 0.0)), ("NTC2018", "snow_high", (0.7, 0.5, 0.2))):
    lc = {"live": {"kind": "Q", "category": "A"}, "SNOW": {"kind": "Q", "category": cat}, "G": {"kind": "G2"}}
    cb = build_basis_combinations(cs, default_basis(code), lc, None)
    f = lambda name: {k: v for k, v in cb[name]["factors"].items()}
    lead = f("ULS_Q_leading")
    check(f"{code} {cat}: snow accompanying a live-load leading ULS, 1.5 x psi0", lead["SNOW"], 1.5 * p[0])
    check(f"{code} {cat}: snow leading, 1.5", f("ULS_S_leading")["SNOW"], 1.5)
    check(f"{code} {cat}: SLS frequent, snow leading: psi1", f("SLS_frequent_S_leading")["SNOW"], p[1])
    check(f"{code} {cat}: quasi-permanent (seismic mass): psi2 of the snow", cb["SLS_quasi_perm"]["factors"].get("SNOW", 0.0), p[2])
lc = {"live": {"kind": "Q", "category": "A"}, "SNOW": {"kind": "Q", "category": "snow_low"}, "G": {"kind": "G2"}}
ca = build_basis_combinations(cs, default_basis("ASCE7-22"), lc, None)
snow_rows = [n for n, v in ca.items() if "SNOW" in v["factors"]]
check("ASCE 7-22: the snow enters the combinations as S (some combinations carry it)", float(len(snow_rows) > 0), 1.0)

# ------------------------------------------------------------
# D) project file: a point load with its position
# ------------------------------------------------------------
from framekit.project_file import _load_rows
rows = _load_rows([Load("point", -40.0, element=beam_at(1, 2), direction="vertical", position=0.3),
                   Load("point", -40.0, element=beam_at(2, 2), direction="vertical", position=0.3)], e2, 2, 2)
ok = len(rows) >= 1 and all(r.get("position") == 30 and r["applied_to"] == "beams" for r in rows)
check("project file rows of point loads on beams carry position 30 (% of the span)", float(ok), 1.0)

print("\n" + ("ALL CHECKS PASSED" if all(RESULTS) else f"{RESULTS.count(False)} CHECK(S) FAILED") + f"  ({len(RESULTS)} checks)")
sys.exit(0 if all(RESULTS) else 1)
