"""Builds the 4-storey 4-bay frame F4-4B in SAP2000 and exports the results that are compared with ARCOPY Studio.

All data come from `f44_sap_data.json` (same folder), written from the ARCOPY Studio run: nodes, members with the
exact A, E and I that OpenSees used (existing frame and retrofitted frame), loads, combinations, floor masses,
design spectrum and ground-motion record. Nothing is typed by hand.

Four models are built and run:
  base_static    existing frame, I x 1.0   : load patterns SW, G, Q, W+, W- and the 15 combinations
  base_seismic   existing frame, I x 0.5   : MODAL (3 modes), RSA_X (design spectrum, CQC 5 %),
                                             TH_ELC (linear direct integration, Newmark 0.5/0.25, Rayleigh damping)
  retro_static   retrofitted frame, I x 1.0 : patterns + SWX (extra self weight) + E (EC8 lateral forces), 17 combinations
  retro_seismic  retrofitted frame, I x 0.5 : MODAL (3 modes) and the static pattern E (lateral-force method)
Walls are the two diagonal braces per panel (A, E from ARCOPY, I = 1e-10), jackets are the member sections of ARCOPY.
Material weight and mass are zero: self weight is applied as explicit loads (as in ARCOPY) and the mass is the joint mass
of each floor in X (equal at the joints of the floor), as in ARCOPY.

How to run (Spyder): open this file and press Run (F5). SAP2000 opens, builds and runs the models and closes.
Output: f44_results/<model>/*.csv and f44_results/build_log.txt

SAP2000 is commercial software of Computers and Structures, Inc. (SAP2000 is a registered trademark of that company).
It is not part of ARCOPY and it is not distributed with it: this script needs your own licensed copy and the
SAP2000 programming interface (OAPI) installed on your computer. The model files that SAP2000 writes (.sdb, .$2k, .OUT,
.LOG and the others) are not published, because they can hold licence data; only the CSV tables are kept (see .gitignore).
"""
import csv
import json
import os
import sys
import time

try:
    import comtypes.client
except ImportError:
    sys.exit("The package comtypes is missing: run  pip install comtypes  in the Python environment")

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "f44_results")
D = json.load(open(os.path.join(HERE, "f44_sap_data.json"), encoding="utf-8"))
LOG = []


def call(label, fn, *args):
    """Calls an OAPI function, logs its return code and returns the full result."""
    try:
        res = fn(*args)
    except Exception as exc:                                   # noqa: BLE001
        LOG.append(f"ERROR {label}: {exc}")
        print(f"  ERROR {label}: {exc}")
        return None
    rc = res[-1] if isinstance(res, (list, tuple)) else res
    LOG.append(f"{'ok   ' if rc == 0 else 'FAIL '} {label} -> {rc}")
    if rc != 0:
        print(f"  FAIL {label} (return code {rc})")
    return res


def gcall(label, obj, name, *args):
    """Like call(), but looks the method up inside the try block (some OAPI versions lack some methods)."""
    try:
        fn = getattr(obj, name)
    except Exception as exc:                                   # noqa: BLE001
        LOG.append(f"      {label}: method {name} not available in this SAP2000 version ({exc})")
        print(f"  note {label}: {name} not available (skipped)")
        return None
    return call(label, fn, *args)


def first_ok(label, variants):
    """Tries several call variants (callables) until one returns code 0."""
    for k, fn in enumerate(variants):
        try:
            res = fn()
        except Exception as exc:                               # noqa: BLE001
            LOG.append(f"      {label} variant {k}: exception {exc}")
            continue
        rc = res[-1] if isinstance(res, (list, tuple)) else res
        LOG.append(f"{'ok   ' if rc == 0 else 'FAIL '} {label} variant {k} -> {rc}")
        if rc == 0:
            return res
    print(f"  FAIL {label}: no variant worked")
    return None


def start_sap():
    helper = comtypes.client.CreateObject("SAP2000v1.Helper")
    helper = helper.QueryInterface(comtypes.gen.SAP2000v1.cHelper)
    sap = helper.CreateObjectProgID("CSI.SAP2000.API.SapObject")
    sap.ApplicationStart()
    return sap


def aggregate(rows):
    """sums the load rows: uniform per (element, direction), point per node"""
    uni, pt = {}, {}
    for r in rows:
        if r[0] == "u":
            uni[(r[1], r[2])] = uni.get((r[1], r[2]), 0.0) + r[3]
        else:
            v = pt.setdefault(r[1], [0.0, 0.0])
            v[0 if r[2] == "horizontal" else 1] += r[3]
    return uni, pt


def build(m, S, seismic, with_th):
    members = S["members_seis"] if seismic else S["members_static"]
    nodes = D["nodes"]
    call("InitializeNewModel", m.InitializeNewModel, 6)                 # kN, m, C
    call("NewBlank", m.File.NewBlank)
    # one isotropic material per distinct E (weight and mass 0), one general section per distinct (A, I, E)
    mats, secs = {}, {}
    for mem in members:
        ek = round(mem["E"] / 1e3, 3)
        if ek not in mats:
            mats[ek] = f"E{len(mats) + 1}_{int(round(ek / 1e3))}MPa"
            call(f"SetMaterial {mats[ek]}", m.PropMaterial.SetMaterial, mats[ek], 2)
            call(f"SetMPIsotropic {mats[ek]}", m.PropMaterial.SetMPIsotropic, mats[ek], ek, 0.2, 1.0e-5)
            call(f"SetWeightAndMass {mats[ek]}", m.PropMaterial.SetWeightAndMass, mats[ek], 1, 0.0)
        sk = (round(mem["A"], 12), round(mem["I"], 16), ek)
        if sk not in secs:
            A, I = mem["A"], mem["I"]
            t3 = t2 = A ** 0.5                       # outline only for display: the analysis uses Area and I33
            secs[sk] = f"S{len(secs) + 1:03d}"
            call(f"SetGeneral {secs[sk]}", m.PropFrame.SetGeneral, secs[sk], mats[ek], t3, t2, A, 0.0, 0.0, I, I, I,
                 I / (t3 / 2), I / (t2 / 2), 1.5 * I / (t3 / 2), 1.5 * I / (t2 / 2), (I / A) ** 0.5, (I / A) ** 0.5)
    for nid, (x, z) in nodes.items():
        call(f"AddCartesian {nid}", m.PointObj.AddCartesian, float(x), 0.0, float(z), "", str(nid))
        if abs(z) < 1e-9:
            call(f"SetRestraint {nid}", m.PointObj.SetRestraint, str(nid), [True] * 6)
    for mem in members:
        sk = (round(mem["A"], 12), round(mem["I"], 16), round(mem["E"] / 1e3, 3))
        call(f"AddByPoint {mem['id']}", m.FrameObj.AddByPoint, str(mem["ni"]), str(mem["nj"]), "", secs[sk], str(mem["id"]))
        call(f"SetOutputStations {mem['id']}", m.FrameObj.SetOutputStations, str(mem["id"]), 2, 0.5, 11, False, False)
    call("SetActiveDOF", m.Analyze.SetActiveDOF, [True, False, True, False, True, False])     # plane frame XZ
    # load patterns: the default DEAD pattern becomes SW, self-weight multiplier 0 (weight comes as explicit loads)
    r1 = call("ChangeName DEAD->SW (pattern)", m.LoadPatterns.ChangeName, "DEAD", "SW")
    r2 = call("ChangeName DEAD->SW (case)", m.LoadCases.ChangeName, "DEAD", "SW")
    if r1 is None or r1 != 0 or r2 is None or r2 != 0:
        call("Add SW", m.LoadPatterns.Add, "SW", 1, 0.0, True)
    call("SetSelfWTMultiplier SW 0", m.LoadPatterns.SetSelfWTMultiplier, "SW", 0.0)
    ptype = {"G": 2, "Q": 3, "SWX": 2}
    for p in S["patterns"]:
        if p == "SW":
            continue
        call(f"Add {p}", m.LoadPatterns.Add, p, ptype.get(p, 8), 0.0, True)
    for p, rows in S["patterns"].items():
        uni, pt = aggregate(rows)
        for (eid, direction), v in uni.items():
            if direction == "vertical":      # global gravity direction 10, positive down
                call(f"Load {p} e{eid}", m.FrameObj.SetLoadDistributed, str(eid), p, 1, 10, 0.0, 1.0, -v, -v,
                     "Global", True, True)
            else:                            # global X
                call(f"Load {p} e{eid}", m.FrameObj.SetLoadDistributed, str(eid), p, 1, 4, 0.0, 1.0, v, v,
                     "Global", True, True)
        for nid, (fx, fz) in pt.items():
            call(f"Load {p} n{nid}", m.PointObj.SetLoadForce, str(nid), p, [fx, 0.0, fz, 0.0, 0.0, 0.0], True, "Global", 0)
    for name, items in S["combos"].items():
        call(f"Combo {name}", m.RespCombo.Add, name, 0)
        for cname, sf in items:
            call(f"Combo {name} + {cname}", m.RespCombo.SetCaseList, name, 0, cname, sf)
    if not seismic:
        return
    # mass as in ARCOPY: joint mass of each floor in X, equal at the joints of the floor; no element mass
    call("SetMassSource", m.SourceMass.SetMassSource, "ARCOPY_MASS", True, True, False, True, 1, ["G"], [0.0])
    for k, mass in S["floor_mass_t"].items():
        z = int(k) * D["storey_height"]
        joints = [nid for nid, (x, zz) in nodes.items() if abs(zz - z) < 1e-6]
        for nid in joints:
            call(f"SetMass {nid}", m.PointObj.SetMass, str(nid), [mass / len(joints), 0.0, 0.0, 0.0, 0.0, 0.0], 0, True, True)
    call("SetNumberModes", m.LoadCases.ModalEigen.SetNumberModes, "MODAL", S["n_modes"], 1)
    if not with_th:
        return
    # response spectrum RSA_X: design spectrum of ARCOPY (EC8, q), CQC, 5 %
    T, Sd = D["spectrum_T"], D["spectrum_Sd"]
    call("FuncRS.SetUser", m.Func.FuncRS.SetUser, "ARCOPY_SD", len(T), T, Sd, 0.05)
    rs = m.LoadCases.ResponseSpectrum
    call("RS SetCase", rs.SetCase, "RSA_X")
    call("RS SetModalCase", rs.SetModalCase, "RSA_X", "MODAL")
    if call("RS SetModalComb_1", rs.SetModalComb_1, "RSA_X", 1, 1.0, 0.0, 1, 0.0) is None:
        call("RS SetModalComb", rs.SetModalComb, "RSA_X", 1, 1.0, 0.0, 0.0)
    call("RS SetDirComb", rs.SetDirComb, "RSA_X", 1, 0.0)
    call("RS SetLoads", rs.SetLoads, "RSA_X", 1, ["U1"], ["ARCOPY_SD"], [1.0], ["Global"], [0.0])
    call("RS SetDampConstant", rs.SetDampConstant, "RSA_X", 0.05)
    # linear direct-integration time history TH_ELC: record in m/s2, Newmark 0.5/0.25, Rayleigh damping coefficients
    th = D["th"]
    n = th["n_points"]
    tt = [i * th["dt"] for i in range(n)]
    call("FuncTH.SetUser", m.Func.FuncTH.SetUser, "ELC", n, tt, th["accel_mps2"])
    h = m.LoadCases.DirHistLinear
    call("TH SetCase", h.SetCase, "TH_ELC")
    gcall("TH SetMotionType", h, "SetMotionType", "TH_ELC", 1)
    gcall("TH SetLoads", h, "SetLoads", "TH_ELC", 1, ["Accel"], ["U1"], ["ELC"], [1.0], [1.0], [0.0], ["Global"], [0.0])
    gcall("TH SetTimeStep", h, "SetTimeStep", "TH_ELC", n, th["dt"])
    first_ok("TH SetDampProportional", [lambda: h.SetDampProportional("TH_ELC", 1, th["a0"], th["a1"], 0.0, 0.0, 0.0, 0.0),
                                        lambda: h.SetDampProportional("TH_ELC", 1, th["a0"], th["a1"], 0.0, 0.0, 0.0, 0.0, 0.0)])
    first_ok("TH SetTimeIntegration", [lambda: h.SetTimeIntegration("TH_ELC", 1, 0.0, 0.25, 0.5, 0.0, 0.0),
                                       lambda: h.SetTimeIntegration("TH_ELC", 1, 0.0, 0.25, 0.5, 0.0)])
    gcall("TH SetInitialCase", h, "SetInitialCase", "TH_ELC", "")


def export(m, outdir, tables, cases, combos):
    os.makedirs(outdir, exist_ok=True)
    call("SetLoadCasesSelectedForDisplay", m.DatabaseTables.SetLoadCasesSelectedForDisplay, cases)
    call("SetLoadCombinationsSelectedForDisplay", m.DatabaseTables.SetLoadCombinationsSelectedForDisplay, combos)
    for key in tables:
        res = call(f"Table {key}", m.DatabaseTables.GetTableForDisplayArray, key, [], "", 0, [], 0, [])
        if res is None or res[-1] != 0:
            continue
        fields, nrec, data = list(res[-4]), int(res[-3]), list(res[-2])
        n = len(fields)
        fname = "".join(c if c.isalnum() else "_" for c in key) + ".csv"
        with open(os.path.join(outdir, fname), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(fields)
            for i in range(nrec):
                w.writerow(data[i * n:(i + 1) * n])
        LOG.append(f"      {key}: {nrec} rows")


def hist_option(m, mode):
    """1 = envelopes, 2 = step by step for the direct-integration history results"""
    t = m.DatabaseTables
    first_ok(f"DirectHist option {mode}", [
        lambda: t.SetOutputOptionsForDisplay(False, 0.0, 0.0, 0.0, True, 1, 3, True, 1, 1, 1, 1, 1, mode, 1),
        lambda: t.SetTableOutputOptionsForDisplay(0.0, 0.0, 0.0, True, 1, 3, True, 1, 1, 1, mode, 1, 1, 1),
        lambda: m.Results.Setup.SetOptionDirectHist(mode)])


def run_model(m, key, S, seismic, with_th):
    LOG.append(f"===== {key} =====")
    print(f"Building {key} ...")
    build(m, S, seismic, with_th)
    folder = os.path.join(OUT, key)
    os.makedirs(folder, exist_ok=True)
    call("Save", m.File.Save, os.path.join(folder, f"{key}.sdb"))
    call("SetRunCaseFlag all", m.Analyze.SetRunCaseFlag, "", True, True)
    print("  running ...")
    call("RunAnalysis", m.Analyze.RunAnalysis)
    m.SetPresentUnits(6)
    pats = list(S["patterns"])
    if not seismic:
        export(m, os.path.join(folder, "results_static"),
               ["Joint Displacements", "Joint Reactions", "Element Forces - Frames", "Base Reactions"],
               pats, list(S["combos"]))
        return
    cases = ["MODAL"] + (["RSA_X"] if with_th else []) + (["E"] if "E" in S["patterns"] else [])
    export(m, os.path.join(folder, "results_seismic"),
           ["Modal Periods And Frequencies", "Modal Participating Mass Ratios", "Joint Displacements", "Base Reactions",
            "Element Forces - Frames", "Assembled Joint Masses"], cases, [])
    export(m, os.path.join(folder, "model_check"),
           ["Mass Source", "Frame Section Properties 01 - General", "Combination Definitions"], [], [])
    if with_th:
        hist_option(m, 2)                                                   # step by step
        export(m, os.path.join(folder, "results_th_steps"), ["Joint Displacements", "Base Reactions"], ["TH_ELC"], [])
        hist_option(m, 1)                                                   # envelopes (max / min)
        export(m, os.path.join(folder, "results_th_env"), ["Joint Displacements", "Base Reactions", "Element Forces - Frames"],
               ["TH_ELC"], [])
        h = m.LoadCases.DirHistLinear
        try:
            LOG.append("      TH damping read back: " + str(h.GetDampProportional("TH_ELC", 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)))
            LOG.append("      TH integration read back: " + str(h.GetTimeIntegration("TH_ELC", 0, 0.0, 0.0, 0.0, 0.0, 0.0)))
        except Exception as exc:                                              # noqa: BLE001
            LOG.append(f"      read back failed: {exc}")


def main():
    os.makedirs(OUT, exist_ok=True)
    sap = start_sap()
    m = sap.SapModel
    t0 = time.time()
    try:
        run_model(m, "base_static", D["base"], False, False)
        run_model(m, "base_seismic", D["base"], True, True)
        run_model(m, "retro_static", D["retro"], False, False)
        run_model(m, "retro_seismic", D["retro"], True, False)
    finally:
        with open(os.path.join(OUT, "build_log.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(LOG))
        sap.ApplicationExit(False)
    n_fail = sum(1 for line in LOG if line.startswith(("FAIL", "ERROR")))
    print(f"\nDone in {time.time() - t0:.0f} s, {n_fail} call(s) failed (see build_log.txt). Results in: {OUT}")


if __name__ == "__main__":
    main()
