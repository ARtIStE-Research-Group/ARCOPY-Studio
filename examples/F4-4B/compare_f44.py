"""ARCOPY Studio (OpenSees) vs SAP2000 for the 4-storey 4-bay frame F4-4B, existing and retrofitted.

Inputs : f44_sap_data.json, f44_sap_data_arcopy_ref.json (written by extract_f44.py) and the SAP2000 tables exported by
         sap_build_f44.py (f44_results/<model>/results_*/*.csv)
Output : prints a summary and writes summary.json, static_pairs.csv in the output folder.
Signs (plane frame X-Z in SAP2000, x-y in ARCOPY): beams N = P, V = -V2, M = M3; columns N = P, V = V2, M = -M3;
         joints ux = U1, uy = U3, rz = -R2; supports Rx = F1, Ry = F3, Mz = -M2.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SAPDIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "f44_results")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "comparison")
os.makedirs(OUT, exist_ok=True)
D = json.load(open(os.path.join(HERE, "f44_sap_data.json")))
R = json.load(open(os.path.join(HERE, "f44_sap_data_arcopy_ref.json")))
nodes = {int(k): v for k, v in D["nodes"].items()}
FREE = [n for n in nodes if nodes[n][1] > 1e-9]
BASE = [n for n in nodes if abs(nodes[n][1]) < 1e-9]
NST = 11
SUMMARY = {}


def rd(model, sub, table):
    f = os.path.join(SAPDIR, model, sub, table + ".csv")
    return pd.read_csv(f) if os.path.exists(f) else None


def num(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


# ------------------------------------------------------------------------------------------------ static
def static(model, S, ref):
    ef = rd(model, "results_static", "Element_Forces___Frames")
    jd = rd(model, "results_static", "Joint_Displacements")
    jr = rd(model, "results_static", "Joint_Reactions")
    if ef is None or jd is None or jr is None:
        print(f"{model}: static tables missing")
        return None
    ef = num(ef, ["Station", "P", "V2", "M3"])
    jd = num(jd, ["U1", "U3", "R2"])
    jr = num(jr, ["F1", "F3", "M2"])
    members = {m["id"]: m for m in S["members_static"]}
    length = {}
    for eid, m in members.items():
        (x1, z1), (x2, z2) = nodes[m["ni"]], nodes[m["nj"]]
        length[eid] = float(np.hypot(x2 - x1, z2 - z1))
    ef["i"] = np.rint(ef.Station / ef.Frame.map(length) * (NST - 1)).astype(int)
    rows = []
    for case, rr in ref.items():
        e_c = ef[ef.OutputCase == case].set_index(["Frame", "i"])
        j_c = jd[jd.OutputCase == case].set_index("Joint")
        r_c = jr[jr.OutputCase == case].set_index("Joint")
        if len(e_c) == 0:
            continue
        for eid, m in members.items():
            kind = m["kind"]
            f = rr["f"][str(eid)]
            if kind == "brace":
                rows.append((case, "N", f"E{eid}", kind, 0, f[0][0], float(e_c.loc[(eid, 0)].P)))
                continue
            sv, sm = (1.0, -1.0) if kind == "column" else (-1.0, 1.0)
            d = e_c.loc[eid].reindex(range(NST))
            s = np.vstack([d.P.values, sv * d.V2.values, sm * d.M3.values])
            for q, qn in enumerate("NVM"):
                for i in range(NST):
                    rows.append((case, qn, f"E{eid}", kind, i, f[q][i], s[q, i]))
        for n in FREE:
            d = j_c.loc[n]
            for q, (nm, v) in enumerate((("ux", d.U1), ("uy", d.U3), ("rz", -d.R2))):
                rows.append((case, nm, f"J{n}", "joint", 0, rr["u"][str(n)][q] * 1e3, v * 1e3))
        for n in BASE:
            d = r_c.loc[n]
            for q, (nm, v) in enumerate((("Rx", d.F1), ("Ry", d.F3), ("Mz", -d.M2))):
                rows.append((case, nm, f"J{n}", "support", 0, rr["r"][str(n)][q], v))
    P = pd.DataFrame(rows, columns=["case", "quantity", "item", "etype", "station", "arcopy", "sap2000"])
    P["diff"] = P.arcopy - P.sap2000
    P.to_csv(os.path.join(OUT, f"{model}_pairs.csv"), index=False)
    st = {}
    for q, g in P.groupby("quantity"):
        scale = max(g.arcopy.abs().max(), 1e-12)
        st[q] = {"n": int(len(g)), "max_abs_diff": float(g["diff"].abs().max()), "max_abs_value": float(scale),
                 "max_diff_over_max_value": float(g["diff"].abs().max() / scale)}
    SUMMARY[model] = {"cases": int(P.case.nunique()), "values": int(len(P)), "by_quantity": st}
    print(f"\n{model}: {P.case.nunique()} cases/combinations, {len(P)} values compared")
    for q in ("N", "V", "M", "ux", "uy", "rz", "Rx", "Ry", "Mz"):
        if q in st:
            print(f"  {q:3s} max|diff| = {st[q]['max_abs_diff']:.3e}  (largest value {st[q]['max_abs_value']:.4g}; ratio {st[q]['max_diff_over_max_value']:.2e})")
    return P


# ------------------------------------------------------------------------------------------------ modal
def modal(model, ref_periods, ref_mass, ref_shapes):
    mp = rd(model, "results_seismic", "Modal_Participating_Mass_Ratios")
    jd = rd(model, "results_seismic", "Joint_Displacements")
    if mp is None or jd is None:
        print(f"{model}: modal tables missing")
        return
    mp = num(mp, ["Period", "UX", "StepNum"])
    jd = num(jd, ["U1", "StepNum"])
    jm = jd[jd.OutputCase == "MODAL"].set_index(["StepNum", "Joint"])
    rows = []
    for k in range(1, len(ref_periods) + 1):
        s = mp[mp.StepNum == k].iloc[0]
        phi_s = np.array([jm.loc[(k, n)].U1 for n in FREE])
        phi_a = np.array([ref_shapes[str(k)][str(n)] for n in FREE])
        mac = float(np.dot(phi_a, phi_s) ** 2 / (np.dot(phi_a, phi_a) * np.dot(phi_s, phi_s)))
        rows.append((k, ref_periods[k - 1], float(s.Period), ref_mass[k - 1], float(s.UX), mac))
    M = pd.DataFrame(rows, columns=["mode", "T_arcopy", "T_sap2000", "mass_arcopy", "mass_sap2000", "MAC"])
    M["T_rel_diff"] = M.T_sap2000 / M.T_arcopy - 1.0
    M.to_csv(os.path.join(OUT, f"{model}_modal.csv"), index=False)
    SUMMARY[model + "_modal"] = M.to_dict(orient="list")
    print(f"\n{model} modal:")
    print(M.to_string(index=False, float_format=lambda v: f"{v:.6g}"))


# ------------------------------------------------------------------------------------------------ RSA
def rsa(model, ref):
    br = rd(model, "results_seismic", "Base_Reactions")
    jd = rd(model, "results_seismic", "Joint_Displacements")
    ef = rd(model, "results_seismic", "Element_Forces___Frames")
    if br is None or jd is None or ef is None:
        print(f"{model}: RSA tables missing")
        return
    br, jd, ef = num(br, ["GlobalFX"]), num(jd, ["U1"]), num(ef, ["Station", "P", "V2", "M3"])
    V = float(br[br.OutputCase == "RSA_X"].GlobalFX.abs().max())
    j = jd[jd.OutputCase == "RSA_X"].set_index("Joint")
    du = max(abs(abs(j.loc[n].U1) * 1e3 - abs(ref["ux_mm"][str(n)])) for n in FREE)
    members = {m["id"]: m for m in D["base"]["members_seis"] if m["kind"] != "brace"}
    length = {e: float(np.hypot(nodes[m["nj"]][0] - nodes[m["ni"]][0], nodes[m["nj"]][1] - nodes[m["ni"]][1])) for e, m in members.items()}
    e_r = ef[ef.OutputCase == "RSA_X"].copy()
    e_r["i"] = np.rint(e_r.Station / e_r.Frame.map(length) * (NST - 1)).astype(int)
    e_r = e_r.set_index(["Frame", "i"])
    worst = 0.0
    scale = 0.0
    for eid in members:
        a = np.array(ref["elem_abs"][str(eid)])                       # |N|,|V|,|M| at i, then at j
        s = np.array([abs(e_r.loc[(eid, 0)].P), abs(e_r.loc[(eid, 0)].V2), abs(e_r.loc[(eid, 0)].M3),
                      abs(e_r.loc[(eid, NST - 1)].P), abs(e_r.loc[(eid, NST - 1)].V2), abs(e_r.loc[(eid, NST - 1)].M3)])
        worst = max(worst, float(np.max(np.abs(a - s))))
        scale = max(scale, float(a.max()))
    SUMMARY[model + "_rsa"] = {"base_shear_arcopy_kN": ref["base_shear_kN"], "base_shear_sap2000_kN": V,
                               "ux_max_diff_mm": float(du), "member_force_max_diff": worst, "member_force_max_value": scale}
    print(f"\n{model} response spectrum RSA_X: base shear ARCOPY {ref['base_shear_kN']:.3f} kN, SAP2000 {V:.3f} kN "
          f"(diff {V / ref['base_shear_kN'] - 1:+.2e}); max |dux| = {du:.3e} mm; member end forces max |diff| = {worst:.3e} (largest {scale:.1f})")


# ------------------------------------------------------------------------------------------------ time history
def th(model, ref):
    js = rd(model, "results_th_steps", "Joint_Displacements")
    bs = rd(model, "results_th_steps", "Base_Reactions")
    ee = rd(model, "results_th_env", "Element_Forces___Frames")
    if js is None:
        print(f"{model}: time-history step table missing")
        return
    js = num(js, ["U1", "U3", "StepNum", "Time"])
    js = js[js.OutputCase == "TH_ELC"]
    print(f"\n{model} time history: {len(js)} joint-displacement rows, {js.Joint.nunique()} joints")
    steps = sorted(js.StepNum.unique()) if "StepNum" in js.columns else []
    # series per joint
    ser = {n: js[js.Joint == n].sort_values("StepNum").U1.values for n in js.Joint.unique()}
    roof = ref["roof_node"]
    a = np.array(ref["roof_disp_m"])
    best = None
    for lag in (0, 1):
        s = ser[roof][lag:lag + len(a)]
        m = min(len(s), len(a))
        err = float(np.max(np.abs(s[:m] - a[:m])))
        if best is None or err < best[1]:
            best = (lag, err, m)
    lag, err, m = best
    peak_a = float(np.max(np.abs(a)))
    peak_s = float(np.max(np.abs(ser[roof])))
    out = {"roof_peak_arcopy_m": peak_a, "roof_peak_sap2000_m": peak_s, "roof_history_max_diff_m": err,
           "roof_history_max_diff_pct_of_peak": 100 * err / peak_a, "alignment_lag_steps": lag, "steps_compared": m}
    # storey drifts (left column line), peak node displacements
    drifts = {}
    for name, nb, nt in ref["story_nodes"]:
        sb = ser.get(nb, np.zeros_like(ser[nt]))        # support joints may be missing in the table (zero)
        stt = ser.get(nt, np.zeros_like(sb))
        k = min(len(sb), len(stt))
        drifts[name] = (float(np.max(np.abs(stt[:k] - sb[:k]))), ref["peak_story_drift_m"][name])
    out["peak_story_drift_sap_vs_arcopy_m"] = drifts
    out["peak_node_ux_max_diff_m"] = float(max(abs(np.max(np.abs(ser[n])) - ref["peak_node_disp_m"][str(n)][0]) for n in FREE if str(n) in ref["peak_node_disp_m"]))
    if bs is not None:
        bs = num(bs, ["GlobalFX", "StepNum"])
        b = bs[bs.OutputCase == "TH_ELC"].sort_values("StepNum").GlobalFX.values
        va = np.array(ref["base_shear_kN"])
        mm = min(len(b) - lag, len(va))
        sgn = 1.0 if np.corrcoef(b[lag:lag + mm], va[:mm])[0, 1] > 0 else -1.0
        out["base_shear_peak_arcopy_kN"] = float(np.max(np.abs(va)))
        out["base_shear_peak_sap2000_kN"] = float(np.max(np.abs(b)))
        out["base_shear_history_max_diff_kN"] = float(np.max(np.abs(sgn * b[lag:lag + mm] - va[:mm])))
        out["base_shear_sign_factor"] = sgn
    if ee is not None:
        ee = num(ee, ["Station", "P", "V2", "M3"])
        e_t = ee[ee.OutputCase == "TH_ELC"].copy()
        members = {m_["id"]: m_ for m_ in D["base"]["members_seis"] if m_["kind"] != "brace"}
        length = {e: float(np.hypot(nodes[m_["nj"]][0] - nodes[m_["ni"]][0], nodes[m_["nj"]][1] - nodes[m_["ni"]][1])) for e, m_ in members.items()}
        e_t["i"] = np.rint(e_t.Station / e_t.Frame.map(length) * (NST - 1)).astype(int)
        worst, scale = 0.0, 0.0
        for eid in members:
            g0 = e_t[(e_t.Frame == eid) & (e_t.i == 0)]
            g1 = e_t[(e_t.Frame == eid) & (e_t.i == NST - 1)]
            s = np.array([g0.P.abs().max(), g0.V2.abs().max(), g0.M3.abs().max(), g1.P.abs().max(), g1.V2.abs().max(), g1.M3.abs().max()])
            a_ = np.array(ref["peak_elem_abs"][str(eid)])
            worst = max(worst, float(np.max(np.abs(a_ - s))))
            scale = max(scale, float(a_.max()))
        out["peak_member_force_max_diff"] = worst
        out["peak_member_force_largest"] = scale
    SUMMARY[model + "_th"] = out
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    static("base_static", D["base"], R["base_static"])
    modal("base_seismic", R["base_modal_rsa"]["periods"], R["base_modal_rsa"]["mass_ratio"], R["base_modal_rsa"]["shape_ux"])
    rsa("base_seismic", R["base_modal_rsa"])
    th("base_seismic", R["base_th"])
    static("retro_static", D["retro"], R["retro_static"])
    modal("retro_seismic", R["retro_modal"]["periods"], R["retro_modal"]["mass_ratio"], R["retro_modal"]["shape_ux"])
    # retrofitted frame: displacements under the EC8 lateral forces (cracked model)
    jd = rd("retro_seismic", "results_seismic", "Joint_Displacements")
    if jd is not None:
        jd = num(jd, ["U1", "U3", "R2"])
        j = jd[jd.OutputCase == "E"].set_index("Joint")
        ref = R["retro_E_seis"]["u"]
        dmax = max(abs(j.loc[n].U1 * 1e3 - ref[str(n)][0] * 1e3) for n in FREE)
        SUMMARY["retro_E_cracked_ux_max_diff_mm"] = float(dmax)
        print(f"\nretro_seismic, pattern E on the cracked model: max |dux| = {dmax:.3e} mm (largest ux {max(abs(ref[str(n)][0]) for n in FREE) * 1e3:.3f} mm)")
    json.dump(SUMMARY, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    print("\nwritten", os.path.join(OUT, "summary.json"))
