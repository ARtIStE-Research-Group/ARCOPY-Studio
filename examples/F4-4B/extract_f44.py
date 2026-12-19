"""Extract the exact OpenSees models (baseline and retrofitted) of an ARCOPY Studio run into one JSON for SAP2000.

Everything is read from the run's _checkpoints and re-built with the engine's own functions; the OpenSees calls
(node / element) are recorded, so the member properties A, E, I are those the solver really used.

Use:  python extract_f44.py RUN_FOLDER [OUT.json]
      RUN_FOLDER is the folder of a run of F4-4B.json (python main.py examples/F4-4B/F4-4B.json --out RUN_FOLDER).
      The program folder is two levels above this file (set ARCOPY_STUDIO to use another one).
      Writes f44_sap_data.json and f44_sap_data_arcopy_ref.json next to this file (or next to OUT.json).
"""
import copy
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.environ.get("ARCOPY_STUDIO", os.path.normpath(os.path.join(HERE, "..", "..")))
if len(sys.argv) < 2:
    sys.exit("Use: python extract_f44.py RUN_FOLDER [OUT.json]   (the folder of a run of F4-4B.json)")
RUN = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "f44_sap_data.json")
sys.path.insert(0, STUDIO + "/frame_app")
import openseespy.opensees as ops                                                       # noqa: E402
from framekit.opensees_model import ops_build_model, ops_apply_combo_loads, ops_run_static  # noqa: E402
from framekit import retrofit_optimizer as RO                                           # noqa: E402
from framekit.ec8_seismic import design_spectrum, floor_masses_from_combos              # noqa: E402
from framekit.time_history import (load_acceleration_record, convert_accel_to_mps2,    # noqa: E402
                                   compute_rayleigh_coefficients_from_periods)
from framekit.dynamics import ops_assign_floor_masses, ops_run_eigen_and_print_and_plot  # noqa: E402
from framekit.data_models import Load                                                   # noqa: E402

CK = RUN + "/_checkpoints/"
ld = lambda n: pickle.load(open(CK + n + ".pkl", "rb"))                                 # noqa: E731
st, md, rs, th, rsel = ld("step_03_static"), ld("step_06_modal"), ld("step_07_rsa"), ld("step_08_th"), ld("step_11_retrofit_select")

# ----------------------------------------------------------------------------------------------- recorder
REC = {"cur": None}
_orig = {k: getattr(ops, k) for k in ("wipe", "node", "element", "fix")}


def _wipe(*a, **k):
    REC["cur"] = {"nodes": {}, "elements": {}, "fix": []}
    return _orig["wipe"](*a, **k)


def _node(tag, x, y, *a, **k):
    REC["cur"]["nodes"][int(tag)] = (float(x), float(y))
    return _orig["node"](tag, x, y, *a, **k)


def _element(typ, tag, ni, nj, A, E, I, tr, *a, **k):
    REC["cur"]["elements"][int(tag)] = dict(ni=int(ni), nj=int(nj), A=float(A), E=float(E), I=float(I), tr=int(tr))
    return _orig["element"](typ, tag, ni, nj, A, E, I, tr, *a, **k)


def _fix(tag, *a, **k):
    REC["cur"]["fix"].append(int(tag))
    return _orig["fix"](tag, *a, **k)


ops.wipe, ops.node, ops.element, ops.fix = _wipe, _node, _element, _fix

nodes, elements, geom = st["nodes"], st["elements"], st["geom"]
Ec, Es, csec, bsec = st["Ec_Pa"], st["Es_Pa"], st["column_sec"], st["beam_sec"]
# global state that main.py sets before the analyses (per-member sections and materials, section stiffness)
from framekit.frame_sections import apply_frame_sections                                 # noqa: E402
from framekit.frame_materials import set_frame_materials                                 # noqa: E402
from framekit.opensees_model import set_section_stiffness                                # noqa: E402
set_section_stiffness(st.get("section_stiffness", "transformed") if isinstance(st.get("section_stiffness"), str) else "transformed")
apply_frame_sections(st["frame_sections"], elements)
set_frame_materials(st["frame_materials"], st["code_info"])


def snap(kf, walls=None, tw=200.0, Ew=30e9, esec=None):
    ops_build_model(nodes, elements, Ec, Es, csec, bsec, geom=geom, use_rigid_diaphragm=False, walls=walls,
                    wall_tw_mm=tw, wall_E_Pa=Ew, element_sections=esec, stiffness_factor=kf)
    r = copy.deepcopy(REC["cur"])
    mem = []
    for eid, e in sorted(r["elements"].items()):
        kind = elements[eid][2] if eid in elements else "brace"
        mem.append(dict(id=eid, ni=e["ni"], nj=e["nj"], kind=kind, A=e["A"], E=e["E"], I=e["I"]))
    return mem


def load_rows(loads):
    rows = []
    for L in loads:
        if L.load_type == "uniform":
            rows.append(["u", int(L.element), L.direction, float(L.value)])
        elif L.load_type == "point":
            rows.append(["p", int(L.node), L.direction, float(L.value)])
        else:
            raise RuntimeError("triangular load not supported in the SAP export: " + L.load_type)
    return rows


def net(loads):
    """net effect per (type, id, direction) to compare load lists"""
    d = {}
    for r in load_rows(loads):
        k = (r[0], r[1], r[2])
        d[k] = d.get(k, 0.0) + r[3]
    return d


def same(a, b, tol=1e-9):
    ka = set(a) | set(b)
    return max((abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in ka), default=0.0) <= tol


def masses_to_joint_floor(fm):
    return {str(k): float(v) / 1000.0 for k, v in fm.items()}      # kg -> t (kN, m, s)


def spectrum(rp, q):
    per = [float(t) for t in md["periods"]]                               # the periods of the existing frame are grid points
    T = np.unique(np.round(np.concatenate([np.arange(0.0, 0.5, 0.01), np.arange(0.5, 4.0001, 0.05), per]), 10))
    return T.tolist(), [float(v) for v in design_spectrum(T, rp, q)]


# ----------------------------------------------------------------------------------------------- common
data = {"nodes": {str(n): [float(x), float(y)] for n, (x, y) in nodes.items()},
        "storey_height": float(geom.floor_height), "num_floors": int(geom.num_floors)}
rp = rs["rsa_params"]
q = float(rs["q_beh"])
data["spectrum_T"], data["spectrum_Sd"] = spectrum(rp, q)
data["q"] = q
data["rsa_params"] = {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in rp.items()}

# ----------------------------------------------------------------------------------------------- BASE state
cases = st["cases"]
combos0 = st["combos"]
names0 = [c for c in combos0]
base = {"label": "baseline (existing frame)"}
base["members_static"] = snap(1.0)
crack = float(md["crack_factor"])
base["crack"] = crack
base["members_seis"] = snap(crack)
base["patterns"] = {k: load_rows(v) for k, v in cases.items()}
base["combos"] = {c: [[k, float(f)] for k, f in combos0[c]["factors"].items()] for c in names0}
# check: factor reconstruction equals the engine's combo load list
bad = 0
for c in names0:
    tot = {}
    for k, f in combos0[c]["factors"].items():
        for kk, vv in net(cases[k]).items():
            tot[kk] = tot.get(kk, 0.0) + f * vv
    if not same(tot, net(combos0[c]["loads"]), 1e-7):
        bad += 1
        print("MISMATCH combo", c)
print("baseline combos:", len(names0), "mismatches:", bad)
base["floor_mass_t"] = masses_to_joint_floor(md["floor_masses"])
base["n_modes"] = int(md["nmodes"])
base["mass_loads_combo"] = "SLS_quasi_perm"
data["base"] = base

# time history (baseline model, seismic stiffness)
tp = th["th_params"]
rec = tp["records"][0]
acc = convert_accel_to_mps2(load_acceleration_record(rec["file_path"]), rec["accel_unit"]) * float(rec["scale_factor"])
ops_build_model(nodes, elements, Ec, Es, csec, bsec, geom=geom, use_rigid_diaphragm=False, walls=None,
                stiffness_factor=crack)
ops_assign_floor_masses(nodes, geom, md["floor_masses"], master_nodes=None)
periods_th, _ = ops_run_eigen_and_print_and_plot(geom, nodes, elements, num_modes=int(md["nmodes"]), ref_grid_x=0,
                                                 normalize=True, plot_floor_shapes=False, plot_structure_each_mode=False)
a0, a1 = compute_rayleigh_coefficients_from_periods(periods=np.asarray(periods_th), damping_ratio=tp["damping_ratio"],
                                                    mode_i=tp["mode_i"], mode_j=tp["mode_j"])
data["th"] = {"name": rec["name"], "dt": float(rec["dt"]), "accel_mps2": acc.tolist(), "xi": float(tp["damping_ratio"]),
              "mode_i": int(tp["mode_i"]), "mode_j": int(tp["mode_j"]), "a0": float(a0), "a1": float(a1),
              "periods_openseespy": [float(t) for t in periods_th], "n_points": int(len(acc))}
print("TH points", len(acc), "dt", rec["dt"], "a0 a1", a0, a1, "T", periods_th)

# ----------------------------------------------------------------------------------------------- RETROFIT state
sel = rsel["global_opt_df"].iloc[0]
cand = sel["_candidate"]
esec = sel["_element_sections"]
kw = rsel["retrofit_kwargs"]
ss = rsel["seismic_settings"]
trial_walls = list(sel["_walls"])
tw, Ew = float(cand.wall_tw_mm), float(cand.wall_E_Pa)
print("candidate", cand.candidate_id, "walls", len(trial_walls), "tw", tw, "Ew", Ew, "sections", len(esec))

combos_cand = RO._combos_with_extra_self_weight(
    combos0, elements=elements, column_sec=csec, beam_sec=bsec, nodes=nodes, geom=geom,
    new_walls=list(getattr(cand, "walls", []) or []), wall_tw_mm=tw, wall_density_kgm3=kw["wall_density_kgm3"])
combos_it = RO._combos_with_extra_self_weight(
    combos_cand, elements=elements, column_sec=csec, beam_sec=bsec, element_sections=esec,
    concrete_density_kgm3=kw["concrete_density_kgm3"])
ev = RO._seismic_eval(ss, nodes=nodes, elements=elements, geom=geom, combos=combos_it, combo_names=names0,
                      Ec_Pa=Ec, Es_Pa=Es, column_sec=csec, beam_sec=bsec, walls=trial_walls, wall_tw_mm=tw,
                      wall_E_Pa=Ew, element_sections=esec, ops_build_model=ops_build_model)
print("LFM: T1 %.4f  Fb %.3f kN  dls %.3f  theta %.4f amp %.3f" % (ev["T1"], ev["Fb_kN"], ev["dls_utilization"],
                                                                  ev["theta_max"], ev["theta_amplification"]))
combos_f, names_f = ev["combos"], ev["combo_names"]

ret = {"label": "retrofitted (%s)" % cand.candidate_id, "candidate_id": cand.candidate_id,
       "walls": [dict(bay_left=w.bay_left, bay_right=w.bay_right, floor_bot=w.floor_bot, floor_top=w.floor_top)
                 for w in trial_walls],
       "wall_tw_mm": tw, "wall_E_Pa": Ew, "jacketed_ids": []}
from framekit.frame_sections import existing_section                                       # noqa: E402
dims = {}
for e, s_ in esec.items():
    ex = existing_section(int(e), elements[int(e)][2], csec, bsec)
    d_new = (RO._section_b_mm(s_), RO._section_h_mm(s_))
    d_old = (RO._section_b_mm(ex), RO._section_h_mm(ex))
    dims[int(e)] = [d_old[0], d_old[1], d_new[0], d_new[1]]
    if d_new != d_old:
        ret["jacketed_ids"].append(int(e))
ret["jacketed_ids"].sort()
ret["section_dims_mm"] = dims
print("jacketed members:", len(ret["jacketed_ids"]), ret["jacketed_ids"])
ret["members_static"] = snap(1.0, trial_walls, tw, Ew, esec)
ret["crack"] = float(ss.get("stiffness_factor", 0.5))
ret["members_seis"] = snap(ret["crack"], trial_walls, tw, Ew, esec)

# patterns: base cases + SWX (extra self weight of jackets and walls) + E (lateral force)
extra = list(combos_it["ULS_W+_leading"]["loads"])
f_sw = float(combos_it["ULS_W+_leading"]["factors"]["SW"])
SWX = RO._combos_with_extra_self_weight(
    {"X": {"loads": [], "factors": {"SW": 1.0}}}, elements=elements, column_sec=csec, beam_sec=bsec, nodes=nodes,
    geom=geom, new_walls=list(getattr(cand, "walls", []) or []), wall_tw_mm=tw,
    wall_density_kgm3=kw["wall_density_kgm3"])["X"]["loads"]
SWX += RO._combos_with_extra_self_weight(
    {"X": {"loads": [], "factors": {"SW": 1.0}}}, elements=elements, column_sec=csec, beam_sec=bsec,
    element_sections=esec, concrete_density_kgm3=kw["concrete_density_kgm3"])["X"]["loads"]
pats = {k: v for k, v in cases.items()}
pats["SWX"] = SWX
pats["E"] = ev["E_loads"]
ret["patterns"] = {k: load_rows(v) for k, v in pats.items()}
cdef, bad = {}, 0
for c in names_f:
    fac = dict(combos_f[c]["factors"])
    items = [[k, float(f)] for k, f in fac.items()]
    if "SW" in fac:
        items.append(["SWX", float(fac["SW"])])
    cdef[c] = items
    tot = {}
    for k, f in items:
        for kk, vv in net(pats[k]).items():
            tot[kk] = tot.get(kk, 0.0) + f * vv
    if not same(tot, net(combos_f[c]["loads"]), 1e-7):
        bad += 1
        print("MISMATCH retrofit combo", c)
ret["combos"] = cdef
ret["combo_names_ec2"] = [c for c in names_f if str(c).startswith(("ULS", "SEIS"))]
print("retrofit combos:", len(names_f), "mismatches:", bad)
ret["floor_mass_t"] = masses_to_joint_floor(ev["floor_masses"])
ret["lfm"] = {"T1": float(ev["T1"]), "Fb_kN": float(ev["Fb_kN"]), "forces_kN": {str(k): float(v) for k, v in ev["forces_kN"].items()},
              "dls_utilization": float(ev["dls_utilization"]), "theta_max": float(ev["theta_max"])}
ret["n_modes"] = 3

# ---- replay the final EC2 assessment and compare with the engine's stored table
df_w, perf, fail = RO.run_ec2_member_assessment(
    nodes=nodes, elements=elements, geom=geom, combos=combos_f, combo_names=names_f, Ec_Pa=Ec, Es_Pa=Es,
    column_sec=csec, beam_sec=bsec, ec2mat=kw["ec2mat"], ops_build_model=ops_build_model,
    ops_apply_combo_loads=ops_apply_combo_loads, ops_run_static=ops_run_static, walls=trial_walls, wall_tw_mm=tw,
    wall_E_Pa=Ew, use_rigid_diaphragm=False, element_sections=esec)
stored = sel["_df_worst_final"]
col = [c for c in ("eta", "Static_EC2_Utilization", "Utilization") if c in df_w.columns][0]
print("replayed eta max %.4f   stored eta max %.4f" % (df_w[col].max(), stored[col].max() if col in stored else float("nan")))
try:
    m = df_w.set_index(df_w.columns[0])[col]
    s = stored.set_index(stored.columns[0])[col]
    print("max |eta replay - eta stored| =", float((m - s).abs().max()))
except Exception as exc:                                                         # noqa: BLE001
    print("compare failed", exc)
df_w.to_csv(os.path.join(os.path.dirname(os.path.abspath(OUT)), "replayed_worst_final.csv"), index=False)
data["retro"] = ret
json.dump(data, open(OUT, "w"))
print("written", OUT)


# ================================================================================================ ARCOPY reference results
from framekit.diagrams import _nvm_arrays_for_element                                        # noqa: E402
from framekit.dynamics import modal_participation_table                                      # noqa: E402

REF = OUT.replace(".json", "_arcopy_ref.json")
FREE = [n for n in nodes if nodes[n][1] > 0]
BASE = [n for n in nodes if abs(nodes[n][1]) < 1e-12]
NST = 11


def analyse(kf, loads, walls=None, tw_=200.0, Ew_=30e9, esec_=None):
    ops_build_model(nodes, elements, Ec, Es, csec, bsec, geom=geom, use_rigid_diaphragm=False, walls=walls,
                    wall_tw_mm=tw_, wall_E_Pa=Ew_, element_sections=esec_, stiffness_factor=kf)
    ops_apply_combo_loads(nodes, elements, loads)
    assert ops_run_static() == 0
    ops.reactions()
    f = {}
    for eid in elements:
        _, _, N, V, M, L, _, _ = _nvm_arrays_for_element(eid, elements, loads, nodes, npts=NST)
        f[eid] = [(N / 1000.0).tolist(), (V / 1000.0).tolist(), (M / 1000.0).tolist()]
    for bid in sorted(i for i in ops.getEleTags() if i not in elements):
        lf = ops.eleResponse(bid, "localForce")
        f[bid] = [[-lf[0] / 1000.0], [lf[1] / 1000.0], [lf[2] / 1000.0]]
    u = {n: [ops.nodeDisp(n, 1), ops.nodeDisp(n, 2), ops.nodeDisp(n, 3)] for n in nodes}
    r = {n: [x / 1000.0 for x in ops.nodeReaction(n)] for n in BASE}
    return {"f": f, "u": u, "r": r}


ref = {"base_static": {}, "retro_static": {}}
for k in cases:
    ref["base_static"][k] = analyse(1.0, cases[k])
for c in names0:
    ref["base_static"][c] = analyse(1.0, combos0[c]["loads"])
for k in pats:
    ref["retro_static"][k] = analyse(1.0, pats[k], trial_walls, tw, Ew, esec)
for c in names_f:
    ref["retro_static"][c] = analyse(1.0, combos_f[c]["loads"], trial_walls, tw, Ew, esec)
# E on the cracked (kf = 0.5) retrofitted model: lateral-force-method displacements
ref["retro_E_seis"] = analyse(ret["crack"], pats["E"], trial_walls, tw, Ew, esec)

# retrofitted model, modal (kf = 0.5, masses of the retrofitted frame)
ops_build_model(nodes, elements, Ec, Es, csec, bsec, geom=geom, use_rigid_diaphragm=False, walls=trial_walls,
                wall_tw_mm=tw, wall_E_Pa=Ew, element_sections=esec, stiffness_factor=ret["crack"])
ops_assign_floor_masses(nodes, geom, ev["floor_masses"], master_nodes=None)
per_r, _ = ops_run_eigen_and_print_and_plot(geom, nodes, elements, num_modes=3, ref_grid_x=0, normalize=True,
                                            plot_floor_shapes=False, plot_structure_each_mode=False)
dfp = modal_participation_table(geom, ev["floor_masses"], len(per_r))
ref["retro_modal"] = {"periods": [float(t) for t in per_r], "mass_ratio": [float(v) for v in dfp.Mass_ratio],
                      "shape_ux": {str(k + 1): {str(n): float(ops.nodeEigenvector(n, k + 1, 1)) for n in FREE}
                                   for k in range(len(per_r))}}

# baseline dynamic results as stored by the Studio run itself
rr = rs["rsa_results"]
mp_ = rs["df_modal_part"]
ref["base_modal_rsa"] = {
    "periods": [float(t) for t in rr["periods"]], "mass_ratio": [float(v) for v in mp_.Mass_ratio],
    "base_shear_kN": float(rr["base_shear"]) / 1000.0,
    "ux_mm": {str(n): float(rr["node_displacements"][n][0]) * 1e3 for n in FREE},
    "elem_abs": {str(e): [float(x) / 1000.0 for x in np.abs(np.asarray(rr["element_forces"][e], float))] for e in elements},
    "shape_ux": {str(k): {str(n): float(rr["modal_node_disp"][k][n][0]) for n in FREE} for k in rr["modal_node_disp"]},
    "story_drifts_m": {k: float(v) for k, v in rr.get("story_drifts_design_spectrum", rr["story_drifts"]).items()}}
r0 = list(th["batch_th"]["results_by_record"].values())[0]
ref["base_th"] = {"time": r0["time"].tolist(), "roof_disp_m": r0["roof_disp_history"].tolist(),
                  "base_shear_kN": (r0["base_shear_history"] / 1000.0).tolist(),
                  "peak_story_drift_m": {k: float(v) for k, v in r0["peak_story_drifts"].items()},
                  "peak_node_disp_m": {str(n): [float(x) for x in v] for n, v in r0["peak_node_displacements"].items()},
                  "peak_elem_abs": {str(e): [float(x) / 1000.0 for x in v] for e, v in r0["peak_element_forces"].items()},
                  "rayleigh": [float(r0["rayleigh_a0"]), float(r0["rayleigh_a1"])],
                  "story_nodes": [[a_, int(b_), int(c_)] for a_, b_, c_ in __import__("framekit.time_history", fromlist=["x"])._get_story_nodes_from_nodes(nodes)], "roof_node": int(max(nodes, key=lambda n_: (nodes[n_][1], nodes[n_][0])))}
json.dump(ref, open(REF, "w"))
print("reference written", REF)
