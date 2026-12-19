"""Independent check of the model data: a small numpy direct-stiffness solver (Euler-Bernoulli plane frame) fed ONLY
with the JSON written for SAP2000 (members A,E,I, loads, combinations, masses, spectrum, record) is compared with the
OpenSees results of ARCOPY Studio (static, modal, response spectrum, linear time history)."""
import json, os, sys
import numpy as np
import scipy.linalg as sl

DJ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "f44_sap_data.json")
RJ = DJ.replace(".json", "_arcopy_ref.json")
D, R = json.load(open(DJ)), json.load(open(RJ))
nodes = {int(k): tuple(v) for k, v in D["nodes"].items()}
nid = sorted(nodes)
idx = {n: i for i, n in enumerate(nid)}
ndof = 3 * len(nid)
H = D["storey_height"]


def stiff(S, key):
    K = np.zeros((ndof, ndof))
    els = {}
    for m in S[key]:
        i, j = idx[m["ni"]], idx[m["nj"]]
        xi, zi = nodes[m["ni"]]
        xj, zj = nodes[m["nj"]]
        L = np.hypot(xj - xi, zj - zi)
        c, s = (xj - xi) / L, (zj - zi) / L
        A, E, I = m["A"], m["E"] / 1000.0, m["I"]     # E in kPa (kN, m)
        a, b, cc = E * A / L, 12 * E * I / L**3, 6 * E * I / L**2
        d, e = 4 * E * I / L, 2 * E * I / L
        kl = np.array([[a, 0, 0, -a, 0, 0], [0, b, cc, 0, -b, cc], [0, cc, d, 0, -cc, e],
                       [-a, 0, 0, a, 0, 0], [0, -b, -cc, 0, b, -cc], [0, cc, e, 0, -cc, d]])
        T = np.zeros((6, 6))
        rot = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        T[:3, :3] = rot
        T[3:, 3:] = rot
        kg = T.T @ kl @ T
        dofs = [3 * i + k for k in range(3)] + [3 * j + k for k in range(3)]
        K[np.ix_(dofs, dofs)] += kg
        els[m["id"]] = (dofs, L, c, s, T, kl)
    return K, els


def load_vec(rows, els, scale=1.0):
    F = np.zeros(ndof)
    for r in rows:
        if r[0] == "p":
            F[3 * idx[r[1]] + (0 if r[2] == "horizontal" else 1)] += scale * r[3]
        else:
            dofs, L, c, s, T, kl = els[r[1]]
            qx, qy = (0.0, r[3]) if r[2] == "vertical" else (r[3], 0.0)
            wx, wy = c * qx + s * qy, -s * qx + c * qy
            fl = np.array([wx * L / 2, wy * L / 2, wy * L**2 / 12, wx * L / 2, wy * L / 2, -wy * L**2 / 12]) * scale
            F[dofs] += T.T @ fl
    return F


def run_state(name, S, ref):
    K, els = stiff(S, "members_static")
    fixed = [3 * idx[n] + k for n in nid if abs(nodes[n][1]) < 1e-12 for k in range(3)]
    free = [d for d in range(ndof) if d not in fixed]
    worst_u = worst_r = 0.0
    for case, rr in ref.items():
        if case in S["patterns"]:
            F = load_vec(S["patterns"][case], els)
        else:
            F = np.zeros(ndof)
            for pname, f in S["combos"][case]:
                F += load_vec(S["patterns"][pname], els, f)
        u = np.zeros(ndof)
        u[free] = np.linalg.solve(K[np.ix_(free, free)], F[free])
        Rt = K @ u - F
        for n in nid:
            ua = np.array(rr["u"][str(n)]) if str(n) in rr["u"] else None
            if ua is not None:
                worst_u = max(worst_u, np.max(np.abs(ua[:2] - u[3 * idx[n]:3 * idx[n] + 2])) * 1e3,
                              abs(ua[2] - u[3 * idx[n] + 2]) * 1e3)
        for n in rr["r"]:
            ra = np.array(rr["r"][n])
            worst_r = max(worst_r, np.max(np.abs(ra - Rt[3 * idx[int(n)]:3 * idx[int(n)] + 3])))
    print(f"{name}: {len(ref)} cases/combinations | max |du| = {worst_u:.2e} mm(mrad) | max |dR| = {worst_r:.2e} kN(kNm)")


run_state("baseline static", D["base"], R["base_static"])
run_state("retrofitted static", D["retro"], R["retro_static"])


def modal(S, key="members_seis", nm=3):
    K, els = stiff(S, key)
    M = np.zeros(ndof)
    for k, mass in S["floor_mass_t"].items():
        jn = [n for n in nid if abs(nodes[n][1] - int(k) * H) < 1e-6]
        for n in jn:
            M[3 * idx[n]] += mass / len(jn)
    fixed = [3 * idx[n] + k for n in nid if abs(nodes[n][1]) < 1e-12 for k in range(3)]
    free = np.array([d for d in range(ndof) if d not in fixed])
    Kf, Mf = K[np.ix_(free, free)], np.diag(M[free])
    a = np.where(Mf.diagonal() > 0)[0]
    b = np.where(Mf.diagonal() == 0)[0]
    Ks = Kf[np.ix_(a, a)] - Kf[np.ix_(a, b)] @ np.linalg.solve(Kf[np.ix_(b, b)], Kf[np.ix_(b, a)])
    w2, ph = sl.eigh(Ks, Mf[np.ix_(a, a)])
    w = np.sqrt(w2[:nm])
    phi = np.zeros((len(free), nm))
    kk = -np.linalg.solve(Kf[np.ix_(b, b)], Kf[np.ix_(b, a)])
    for q in range(nm):
        phi[a, q] = ph[:, q]
        phi[b, q] = kk @ ph[:, q]
    full = np.zeros((ndof, nm))
    full[free] = phi
    iota = np.zeros(ndof)
    iota[0::3] = 1.0
    Mfull = np.diag(M)
    gam = np.array([full[:, q] @ Mfull @ iota / (full[:, q] @ Mfull @ full[:, q]) for q in range(nm)])
    meff = np.array([(full[:, q] @ Mfull @ iota) ** 2 / (full[:, q] @ Mfull @ full[:, q]) for q in range(nm)]) / (iota @ Mfull @ iota)
    return 2 * np.pi / w, w, full, gam, meff, K, Mfull, free


T, w, full, gam, meff, K, Mfull, free = modal(D["base"])
rm = R["base_modal_rsa"]
print("baseline periods  indep:", np.round(T, 5), " ARCOPY:", np.round(rm["periods"], 5),
      " max rel diff %.2e" % np.max(np.abs(T / np.array(rm["periods"]) - 1)))
print("mass ratios       indep:", np.round(meff, 4), " ARCOPY:", np.round(rm["mass_ratio"], 4))
# RSA CQC 5 %
Ts, Sd = np.array(D["spectrum_T"]), np.array(D["spectrum_Sd"])
Sa = np.interp(T, Ts, Sd)
xi = 0.05
def cqc(wi, wj):
    r = wj / wi
    return 8 * xi**2 * (1 + r) * r**1.5 / ((1 - r**2) ** 2 + 4 * xi**2 * r * (1 + r) ** 2)
modal_u = np.array([gam[q] * Sa[q] / w[q] ** 2 * full[:, q] for q in range(3)])
rho = np.array([[cqc(w[i], w[j]) if i != j else 1.0 for j in range(3)] for i in range(3)])
def comb(vals):
    return np.sqrt(np.einsum("i...,ij,j...->...", vals, rho, vals))
Vb = comb(np.array([gam[q] * Sa[q] / w[q] ** 2 * (full[:, q] @ K[:, :]) for q in range(3)])[:, :])  # placeholder (not used)
# base shear = sum over modes of Gamma_i * Sa_i * (phi^T M iota)
mod_V = np.array([gam[q] * Sa[q] * (full[:, q] @ Mfull @ np.ones(ndof) * 0 + full[:, q] @ Mfull @ np.where(np.arange(ndof) % 3 == 0, 1.0, 0.0)) for q in range(3)])
V_cqc = np.sqrt(mod_V @ rho @ mod_V)
print("RSA base shear    indep: %.3f kN   ARCOPY: %.3f kN   diff %.2e" % (V_cqc, rm["base_shear_kN"], V_cqc / rm["base_shear_kN"] - 1))
ux = comb(modal_u[:, 0::3])
ref_ux = np.array([rm["ux_mm"][str(n)] for n in nid]) if False else None
dd = max(abs(ux[idx[n]] * 1e3 - rm["ux_mm"][str(n)]) for n in nid if str(n) in rm["ux_mm"])
print("RSA ux (all joints) max |diff| = %.2e mm" % dd)

# linear time history, Newmark 0.5/0.25, Rayleigh a0 a1
th = D["th"]
a0, a1 = th["a0"], th["a1"]
Kc = K
C = a0 * Mfull + a1 * Kc
acc = np.array(th["accel_mps2"])
dt = th["dt"]
n = th["n_points"]
fixed = np.array([d for d in range(ndof) if d not in free])
fr = np.array(free)
Kf, Mf, Cf = Kc[np.ix_(fr, fr)], Mfull[np.ix_(fr, fr)], C[np.ix_(fr, fr)]
iota_f = np.where(fr % 3 == 0, 1.0, 0.0)
beta, gamma = 0.25, 0.5
u = np.zeros(len(fr)); v = np.zeros(len(fr))
pf = lambda t: -Mf @ iota_f * (np.interp(t, np.arange(n) * dt, acc, right=0.0))
a = np.linalg.solve(Mf + 1e-30 * np.eye(len(fr)), pf(0.0) - Cf @ v - Kf @ u) if False else np.zeros(len(fr))
Keff = Kf + gamma / (beta * dt) * Cf + Mf / (beta * dt**2)
roof = max(nid, key=lambda n_: (nodes[n_][1], nodes[n_][0]))
rd = idx[roof] * 3
pos = {d: i for i, d in enumerate(fr)}
hist = []
# initial acceleration: M a0 = p0 - C v0 - K u0 with p0 = 0 (record starts at t=0 with a value, which OpenSees also ignores at rest)
for k in range(1, n + 1):
    t = k * dt
    p = pf(t)
    rhs = p + Mf @ (u / (beta * dt**2) + v / (beta * dt) + (1 / (2 * beta) - 1) * a) \
        + Cf @ (gamma / (beta * dt) * u + (gamma / beta - 1) * v + dt * (gamma / (2 * beta) - 1) * a)
    un = np.linalg.solve(Keff, rhs)
    an = (un - u) / (beta * dt**2) - v / (beta * dt) - (1 / (2 * beta) - 1) * a
    vn = v + dt * ((1 - gamma) * a + gamma * an)
    u, v, a = un, vn, an
    hist.append(u[pos[rd]])
hist = np.array(hist)
ref_h = np.array(R["base_th"]["roof_disp_m"])
m = min(len(hist), len(ref_h))
print("TH roof displacement: peak indep %.5f m, ARCOPY %.5f m; max |diff| over history %.2e m (%.3f %% of peak)"
      % (np.max(np.abs(hist[:m])), np.max(np.abs(ref_h)), np.max(np.abs(hist[:m] - ref_h[:m])),
         100 * np.max(np.abs(hist[:m] - ref_h[:m])) / np.max(np.abs(ref_h))))
