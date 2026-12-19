"""
Explained retrofit-selection report: why the selected strategy was chosen among the best five.

The main report (report_builder.export_retrofit_report_v2) summarizes the whole run. This
second Word file explains the decision only, in words built from the numbers of the run:

    1. The answer in short
    2. How ARCOPY chooses a strategy (feasibility, cost, ties)
    3. The five best strategies (table, layouts, costs)
    4. The selected strategy compared with each of the other four
    5. Cheaper strategies that were rejected, and jacketing without new walls
    6. What decides the choice (cost components, drift margin, gap, unit costs +/- 20 %)
    7. Checks of the selected strategy
    8. All evaluated strategies (figure)
    9. Limits of the choice

It reads the result files of the run folder (retrofit_global_optimization.csv,
smart_search_history.csv, retrofit_jacketing_member_report.csv, report/retrofit_report_data.xlsx)
and the saved state of the run (_checkpoints). Written automatically at the report step;
for an earlier run:   python explain_selection.py <run folder>
"""
import datetime
import glob
import os
import pickle
import re

import numpy as np
import pandas as pd

BLUE, ORANGE, GREY, DARK = "#2a78d6", "#eb6834", "#9a9893", "#2b2b2b"
REPORT_NAME = "retrofit_selection_explained.docx"


# ----------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------
def _f(v, d=0):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "–"
    if not np.isfinite(v):
        return "–"
    return f"{v:,.{d}f}"


def _num(v, default=np.nan):
    try:
        x = float(v)
        return x if np.isfinite(x) else default
    except (TypeError, ValueError):
        return default


def _yes(v):
    return str(v).strip().upper() in ("YES", "TRUE", "1")


def _ranges(ids):
    ids = sorted(set(int(i) for i in ids))
    if not ids:
        return "none"
    parts, a, b = [], ids[0], ids[0]
    for x in ids[1:]:
        if x == b + 1:
            b = x
            continue
        parts.append(f"{a}" if a == b else f"{a}–{b}")
        a = b = x
    parts.append(f"{a}" if a == b else f"{a}–{b}")
    return ", ".join(parts)


def _plural(n, word, plural=None):
    return f"{n} {word if n == 1 else (plural or word + 's')}"


def parse_walls(row):
    """Wall_Strategy_Key 'tw=150.000|B3-4:F0-1;B3-4:F1-2' -> (thickness, {bay: [storeys]})."""
    key = str(row.get("Wall_Strategy_Key", "") or "")
    t = re.search(r"tw=([\d.]+)", key)
    tw = float(t.group(1)) if t else _num(row.get("Wall_Thickness_mm"))
    bays = {}
    for b, f0, f1 in re.findall(r"B(\d+)-\d+:F(\d+)-(\d+)", key):
        bays.setdefault(int(b), set()).add(int(f1))
    return tw, {b: sorted(s) for b, s in sorted(bays.items())}


def walls_text(row, short=False):
    tw, bays = parse_walls(row)
    if not bays:
        return "no new wall"
    parts = []
    for b, st in bays.items():
        parts.append(f"bay {b}, storey {st[0]}" if len(st) == 1 else f"bay {b}, storeys {_ranges(st)}")
    if short:
        return "; ".join(parts) + f", {tw:g} mm"
    return ("a new wall in " if len(bays) == 1 else "new walls in ") + " and ".join(parts) + f", {tw:g} mm thick"


def wall_area(row, bays, heights):
    """m2 of new wall of a strategy (heights: one height per storey, or one height for all storeys)."""
    if bays is None or heights is None:
        return np.nan
    if not isinstance(heights, (list, tuple)):
        heights = [float(heights)] * 1000
    _, w = parse_walls(row)
    return float(sum(bays[b - 1] * heights[s - 1] for b, st in w.items() if 1 <= b <= len(bays)
                     for s in st if 1 <= s <= len(heights)))


def tie_rule(method):
    if method == "bayesian":
        return "With equal cost ARCOPY keeps the strategy that the search found first."
    return ("With equal cost ARCOPY prefers the smaller drift utilization, then the more constructible layout, then "
            "the smaller largest utilization; when these are equal too, the order of the search decides.")


def jacketed_ids(row):
    return [int(x) for x in re.findall(r"\d+", str(row.get("Jacketed_Members", "") or ""))]


def members_text(ids, nf, nb):
    ncol = nf * (nb + 1) if nf and nb else None
    if ncol is None:
        return f"{_plural(len(ids), 'member')} ({_ranges(ids)})"
    cols = [i for i in ids if i <= ncol]
    beams = [i for i in ids if i > ncol]
    parts = []
    if beams:
        parts.append(f"{_plural(len(beams), 'beam')} ({_ranges(beams)})")
    if cols:
        parts.append(f"{_plural(len(cols), 'column')} ({_ranges(cols)})")
    return " and ".join(parts) if parts else "no member"


def _mirror(row_a, row_b, bay_lengths):
    """True if the walls of b are the mirror image of those of a in a symmetric frame."""
    if bay_lengths is None:
        return False
    nb = len(bay_lengths)
    if any(abs(bay_lengths[i] - bay_lengths[nb - 1 - i]) > 1e-9 for i in range(nb)):
        return False
    ta, wa = parse_walls(row_a)
    tb, wb = parse_walls(row_b)
    if abs(_num(ta, 0) - _num(tb, 0)) > 1e-9 or not wa:
        return False
    return {nb + 1 - b: s for b, s in wa.items()} == wb and wa != wb


# ----------------------------------------------------------------------------------------
# data of the run
# ----------------------------------------------------------------------------------------
def _load_state(run_dir):
    snaps = sorted(glob.glob(os.path.join(run_dir, "_checkpoints", "step_*.pkl")))
    if not snaps:
        return {}
    try:
        with open(snaps[-1], "rb") as f:
            return pickle.load(f)
    except Exception as exc:                                      # pragma: no cover
        print(f"⚠ selection report: saved state not readable ({exc})")
        return {}


def _state_from_project_file(run_dir):
    """The few data the report needs, from project_<run>.yaml, when the saved state cannot be read."""
    import types
    files = sorted(glob.glob(os.path.join(run_dir, "project_*.yaml")))
    if not files:
        return {}
    try:
        import yaml
        d = yaml.safe_load(open(files[0], encoding="utf-8")) or {}
    except Exception:
        return {}
    g = d.get("geometry") or {}
    out = {}
    if g.get("bay_lengths_m"):
        if g.get("storey_heights_m"):                       # format 2
            hs = [float(h) for h in g["storey_heights_m"]]
        else:                                              # format 1
            hs = [float(g["storey_height_m"])] * int(g["storeys"])
        out["geom"] = types.SimpleNamespace(num_floors=len(hs), num_bays=len(g["bay_lengths_m"]),
                                            floor_height=hs[0] if len(set(hs)) == 1 else None, storey_heights=hs,
                                            bay_lengths=[float(b) for b in g["bay_lengths_m"]])
    secs = d.get("sections") or {}
    size = lambda s: types.SimpleNamespace(b_mm=float(s["b_mm"]), h_mm=float(s["h_mm"]))
    if "default_beam" in secs:                             # format 2: library, defaults and members
        from framekit.frame_sections import builtin_sections
        from framekit.project_file import expand_positions, level_range, position_range
        builtin = builtin_sections()
        lib = secs.get("library") or {}

        def by_name(name):
            if name in lib:
                return size(lib[name])
            return size(builtin[name][0].__dict__) if name in builtin else None
        out["beam_sec"], out["column_sec"] = by_name(secs["default_beam"]), by_name(secs["default_column"])
        geom = out.get("geom")
        members = {}
        for r in secs.get("members") or []:
            try:
                kind = str(r["member"]).rstrip("s") + "s"
                lk, pk = ("floors", "bays") if kind == "beams" else ("storeys", "lines")
                nf, nb = geom.num_floors, geom.num_bays
                from framekit.project_read import parse_ids
                lv = parse_ids(r[lk], level_range(kind, nf), "")
                ps = parse_ids(r[pk], position_range(kind, nb), "")
                for eid in expand_positions(kind, lv, ps, nf, nb):
                    members[eid] = by_name(r["section"])
            except Exception:
                continue
        out["_member_sizes"] = members
    else:                                                  # format 1
        for role in ("beam", "column"):
            sec = secs.get(role)
            if sec:
                out[f"{role}_sec"] = size(sec)
    rt = d.get("retrofit") or {}
    jk = rt.get("jacketing") or {}
    out["max_jacket_t"] = jk.get("max_thickness_mm")
    out["max_jacket_dim_ratio"] = jk.get("max_dimension_ratio")
    out["smart_budget"] = rt.get("bayesian_budget")
    dls = ((d.get("analysis") or {}).get("response_spectrum") or {}).get("damage_limitation") or {}
    limits = {"brittle_attached": 0.005, "ductile_attached": 0.0075, "detached_or_non_interfering": 0.010}
    if dls.get("class") in limits:
        out["seismic_settings"] = {"dls_limit": limits[dls["class"]]}
    out["code_info"] = {"code": (d.get("code_basis") or {}).get("seismic_code", "")}
    return out


def _summary_rows(run_dir):
    p = os.path.join(run_dir, "report", "retrofit_report_data.xlsx")
    if not os.path.isfile(p):
        return {}
    try:
        s = pd.read_excel(p, sheet_name="Summary")
        return {str(a): str(b) for a, b in zip(s.iloc[:, 0], s.iloc[:, 1])}
    except Exception:
        return {}


def _storey_heights(geom):
    hs = getattr(geom, "storey_heights", None)
    return [float(h) for h in hs] if hs else [float(geom.floor_height)] * int(geom.num_floors)


class RunData:
    def __init__(self, run_dir, state=None):
        self.run_dir = os.path.abspath(run_dir)
        self.name = os.path.basename(self.run_dir.rstrip("/\\"))
        p = os.path.join(self.run_dir, "retrofit_global_optimization.csv")
        if not os.path.isfile(p):
            raise FileNotFoundError(f"{p} not found: the run has no retrofit search.")
        g = pd.read_csv(p)
        if "Global_Rank" in g:
            g = g.sort_values("Global_Rank")
        self.g = g.reset_index(drop=True)
        self.feas = self.g["Complete_Feasible"].map(_yes)
        hp = os.path.join(self.run_dir, "smart_search_history.csv")
        self.hist = pd.read_csv(hp) if os.path.isfile(hp) else None
        jp = os.path.join(self.run_dir, "retrofit_jacketing_member_report.csv")
        self.jrep = pd.read_csv(jp) if os.path.isfile(jp) else None
        self.summary = _summary_rows(self.run_dir)
        self.state = state if state is not None else _load_state(self.run_dir)
        if not self.state.get("geom"):
            self.state = _state_from_project_file(self.run_dir) or self.state
        st = self.state
        geom = st.get("geom")
        self.nf = int(geom.num_floors) if geom is not None else None
        self.nb = int(geom.num_bays) if geom is not None else None
        self.heights = _storey_heights(geom) if geom is not None else None
        self.levels = list(np.concatenate([[0.0], np.cumsum(self.heights)])) if geom is not None else None
        self.bays = [float(b) for b in geom.bay_lengths] if geom is not None else None
        self.method = "bayesian" if self.hist is not None or str(self.g.get("Search_Method", pd.Series([""])).iloc[0]).startswith("Bayes") \
            else "screening"
        self.budget = st.get("smart_budget")
        self.max_t = _num(st.get("max_jacket_t"), 200.0)
        self.max_ratio = _num(st.get("max_jacket_dim_ratio"), 1.5)
        ss = st.get("seismic_settings") or {}
        self.dls_limit = _num(ss.get("dls_limit"), np.nan)
        self.q = _num(ss.get("q"), np.nan)
        self.code = (st.get("code_info") or {}).get("code", "")
        self.beam_sec, self.column_sec = st.get("beam_sec"), st.get("column_sec")
        self._member_sizes = st.get("_member_sizes") or {}
        fs = st.get("frame_sections")
        if fs:
            self._member_sizes = {int(e): fs["library"][n] for e, n in (fs.get("members") or {}).items()}
        self.top = self.g.head(5).copy()
        self.sel = self.g.iloc[0]

    def existing_section(self, eid):
        """Existing section of a member (its own section, or the default section of its type)."""
        eid = int(eid)
        if eid in self._member_sizes and self._member_sizes[eid] is not None:
            return self._member_sizes[eid]
        ncol = self.nf * (self.nb + 1) if self.nf else None
        return self.column_sec if (ncol and eid <= ncol) else self.beam_sec


# ----------------------------------------------------------------------------------------
# figures (no title above the plot: the caption is in the document; closed axes)
# ----------------------------------------------------------------------------------------
def _plt():
    import matplotlib
    matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": DARK, "axes.linewidth": 0.8,
                         "axes.spines.top": True, "axes.spines.right": True})
    return plt


def _tight(fig, **kw):
    """tight_layout without the warning about the constrained layout set by the ARCOPY figure style."""
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        fig.tight_layout(**kw)


def fig_layouts(R, path):
    """Frame sketch of each of the five best strategies: new walls (blue) and jacketed members (orange)."""
    if R.bays is None:
        return None
    plt = _plt()
    from matplotlib.patches import Rectangle
    n = len(R.top)
    xs = np.concatenate([[0.0], np.cumsum(R.bays)])
    y = R.levels
    H = y[-1]
    hmin = min(R.heights)
    ncol = R.nf * (R.nb + 1)
    fig, axs = plt.subplots(1, n, figsize=(1.75 * n + 0.4, 2.2), squeeze=False)
    for k, (ax, (_, row)) in enumerate(zip(axs[0], R.top.iterrows())):
        _, bays = parse_walls(row)
        for b, sts in bays.items():
            for s in sts:
                ax.add_patch(Rectangle((xs[b - 1], y[s - 1]), xs[b] - xs[b - 1], R.heights[s - 1], facecolor=BLUE,
                                       alpha=0.35, edgecolor=BLUE, hatch="////", linewidth=0.6))
        jk = set(jacketed_ids(row))
        for s in range(1, R.nf + 1):                   # columns
            for c in range(1, R.nb + 2):
                eid = (s - 1) * (R.nb + 1) + c
                on = eid in jk
                ax.plot([xs[c - 1]] * 2, [y[s - 1], y[s]], color=ORANGE if on else GREY,
                        lw=2.6 if on else 0.9, solid_capstyle="butt", zorder=3 if on else 2)
        for fl in range(1, R.nf + 1):                  # beams
            for b in range(1, R.nb + 1):
                eid = ncol + (fl - 1) * R.nb + b
                on = eid in jk
                ax.plot([xs[b - 1], xs[b]], [y[fl]] * 2, color=ORANGE if on else GREY, lw=2.6 if on else 0.9,
                        solid_capstyle="butt", zorder=3 if on else 2)
        ax.plot([xs[0] - 0.3, xs[-1] + 0.3], [0, 0], color=DARK, lw=1.0)
        ax.set_xlim(xs[0] - 0.8, xs[-1] + 0.8)
        ax.set_ylim(-0.25 * hmin, H + 0.4 * hmin)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        sel = k == 0
        ax.set_xlabel(f"{'Selected' if sel else f'Rank {k + 1}'}\n{_f(row['Total_Retrofit_Cost'])} EUR"
                      + ("" if _yes(row["Complete_Feasible"]) else "\nnot feasible"),
                      fontsize=8, fontweight="bold" if sel else "normal")
        for sp in ax.spines.values():
            sp.set_color(BLUE if sel else "#c9c8c4")
            sp.set_linewidth(1.6 if sel else 0.8)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(facecolor=BLUE, alpha=0.35, hatch="////", edgecolor=BLUE, label="new wall"),
                        Line2D([0], [0], color=ORANGE, lw=2.6, label="jacketed member"),
                        Line2D([0], [0], color=GREY, lw=0.9, label="member not strengthened")],
               loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    _tight(fig, rect=(0, 0.07, 1, 1), w_pad=0.6)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_costs(R, path):
    plt = _plt()
    t = R.top
    labels = [("Selected" if i == 0 else f"Rank {i + 1}") + "\n" + walls_text(r, short=True).replace("; ", "\n")
              for i, (_, r) in enumerate(t.iterrows())]
    wc = pd.to_numeric(t["Wall_Cost"], errors="coerce").fillna(0).values / 1000
    jc = pd.to_numeric(t["Jacketing_Cost"], errors="coerce").fillna(0).values / 1000
    y = np.arange(len(t))[::-1]
    fig, ax = plt.subplots(figsize=(6.4, 0.55 * len(t) + 1.0))
    ax.barh(y, wc, color=BLUE, height=0.6, label="new walls", edgecolor="white", linewidth=1.5)
    ax.barh(y, jc, left=wc, color=ORANGE, height=0.6, label="jacketing", edgecolor="white", linewidth=1.5)
    for yy, a, b, ok in zip(y, wc, jc, t["Complete_Feasible"].map(_yes)):
        ax.text(a + b + 0.4, yy, f"{a + b:,.1f}k" + ("" if ok else "  (not feasible)"), va="center", fontsize=8,
                color=DARK)
        if a > 2.5:
            ax.text(a / 2, yy, f"{a:,.1f}k", va="center", ha="center", fontsize=7.5, color="white")
        if b > 2.5:
            ax.text(a + b / 2, yy, f"{b:,.1f}k", va="center", ha="center", fontsize=7.5, color="white")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=7.5)
    ax.set_xlabel("Cost (thousand EUR)")
    ax.set_xlim(0, (wc + jc).max() * 1.2)
    ax.grid(axis="x", color="#e6e5e1", lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False, fontsize=8)
    _tight(fig)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def fig_all(R, path):
    """Every evaluated strategy: total cost against the largest member utilization after jacketing."""
    plt = _plt()
    g = R.g
    cost = pd.to_numeric(g["Total_Retrofit_Cost"], errors="coerce") / 1000
    eta = pd.to_numeric(g["Final_Max_EC2_Utilization"], errors="coerce")
    f = R.feas
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.axhline(1.0, color=DARK, lw=0.8, ls="--")
    ax.text(ax.get_xlim()[0], 1.0, "", fontsize=7)
    ax.scatter(cost[f], eta[f], s=26, marker="o", color=BLUE, edgecolor="white", linewidth=0.6, zorder=3,
               label=f"feasible ({int(f.sum())})")
    ax.scatter(cost[~f], eta[~f], s=30, marker="X", color=ORANGE, edgecolor="white", linewidth=0.5, zorder=3,
               label=f"not feasible ({int((~f).sum())})")
    groups = {}
    for k, i in enumerate(R.top.index):
        groups.setdefault((round(float(cost[i]), 3), round(float(eta[i]), 4)), []).append(k + 1)
    for (x, y), ks in groups.items():
        ax.annotate(", ".join(map(str, ks)), (x, y), xytext=(4, 5), textcoords="offset points", fontsize=7.5,
                    color=DARK, fontweight="bold" if 1 in ks else "normal")
    ax.scatter([cost[0]], [eta[0]], s=150, facecolor="none", edgecolor=DARK, linewidth=1.2, zorder=4,
               label="selected")
    ax.axvline(cost[0], color=BLUE, lw=0.8, ls=":")
    ax.set_xlabel("Total retrofit cost (thousand EUR)")
    ax.set_ylabel("Largest utilization η after jacketing")
    ax.grid(color="#e6e5e1", lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ymax = float(np.nanmax(eta)) if np.isfinite(np.nanmax(eta)) else 1.5
    ax.set_ylim(min(0.8, float(np.nanmin(eta)) - 0.05), max(1.15, ymax * 1.05))
    _tight(fig)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


# ----------------------------------------------------------------------------------------
# text built from the numbers
# ----------------------------------------------------------------------------------------
def _fails_text(row, R):
    """Why a strategy is not feasible."""
    out = []
    nfail = int(_num(row.get("Final_Failed_Members"), 0))
    alt = [int(x) for x in re.findall(r"\d+", str(row.get("Alternative_Required_Members", "") or ""))]
    eta = _num(row.get("Final_Max_EC2_Utilization"))
    if nfail > 0:
        if alt and _num(row.get("Penalty_Jacketing_Limit"), 0) > 0:
            out.append(f"{members_text(alt, R.nf, R.nb)} still fail{'s' if len(alt) == 1 else ''} with the "
                       f"largest jacket allowed (η = {_f(eta, 2)}; jacket limits: thickness {R.max_t:g} mm, "
                       f"jacketed section at most {R.max_ratio:g} times the original)")
        else:
            out.append(f"{_plural(nfail, 'member')} still fail{'s' if nfail == 1 else ''} after jacketing "
                       f"(largest η = {_f(eta, 2)})")
    if not _yes(row.get("Drift_OK", "YES")):
        dls = _num(row.get("Seismic_DLS_Utilization"))
        th = _num(row.get("Seismic_Theta_Max"))
        why = []
        if np.isfinite(dls) and dls > 1:
            why.append(f"damage-limitation drift utilization {_f(dls, 2)} > 1")
        if np.isfinite(th) and th > 0.3:
            why.append(f"θ = {_f(th, 3)} > 0.30")
        out.append("the drift check is not met" + (f" ({'; '.join(why)})" if why else ""))
    if not out:
        out.append("a check is not met (see the results table of the run)")
    return "; ".join(out)


def _compare_text(sel, alt, k, R, ties, said):
    """Paragraph: alternative ranked k compared with the selected strategy."""
    c_sel, c_alt = _num(sel["Total_Retrofit_Cost"]), _num(alt["Total_Retrofit_Cost"])
    d = c_alt - c_sel
    dw = _num(alt["Wall_Cost"], 0) - _num(sel["Wall_Cost"], 0)
    dj = _num(alt["Jacketing_Cost"], 0) - _num(sel["Jacketing_Cost"], 0)
    s = [f"**Rank {k + 1}: {walls_text(alt)}.** "]
    if not _yes(alt["Complete_Feasible"]):
        s.append(f"It is not feasible: {_fails_text(alt, R)}. A strategy that does not pass all the checks cannot be "
                 f"chosen, whatever its cost ({_f(c_alt)} EUR). ")
        return "".join(s)
    if abs(d) < 0.01:
        s.append(f"It passes all the checks and costs exactly the same, {_f(c_alt)} EUR. ")
        if _mirror(sel, alt, R.bays):
            s.append("The frame is symmetric and its walls are the mirror image of those of the selected strategy, "
                     "so the two strategies give the same results: they are equivalent. ")
        s.append(tie_rule(R.method) + " ")
        return "".join(s)
    s.append(f"It passes all the checks too, but it costs {_f(d)} EUR more (+{_f(100 * d / c_sel, 1)} %). ")
    # where the difference comes from
    pa, ps = int(_num(alt["Num_Wall_Panels"], 0)), int(_num(sel["Num_Wall_Panels"], 0))
    ta, ts = _num(alt.get("Wall_Thickness_mm")), _num(sel.get("Wall_Thickness_mm"))
    la, ls_ = int(_num(alt.get("Num_Wall_Lines"), 0)), int(_num(sel.get("Num_Wall_Lines"), 0))
    wall_bits = []
    if pa != ps:
        wall_bits.append(f"{_plural(pa, 'wall panel')} instead of {ps}")
    if np.isfinite(ta) and np.isfinite(ts) and abs(ta - ts) > 1e-6 and pa > 0:
        wall_bits.append(f"{ta:g} mm thick instead of {ts:g} mm")
    aa, as_ = wall_area(alt, R.bays, R.heights), wall_area(sel, R.bays, R.heights)
    if np.isfinite(aa) and np.isfinite(as_) and abs(aa - as_) > 0.01:
        wall_bits.append(f"{_f(aa, 1)} m² of wall instead of {_f(as_, 1)} m²")
    if la != ls_:
        wall_bits.append(f"{_plural(la, 'wall line')} instead of {ls_} (each line adds foundation and connection works)")
    if abs(dw) >= 1:
        s.append(f"The walls cost {_f(abs(dw))} EUR {'more' if dw > 0 else 'less'}"
                 + (f" ({'; '.join(wall_bits)})" if wall_bits else "") + ". ")
    ja, js = set(jacketed_ids(alt)), set(jacketed_ids(sel))
    if abs(dj) >= 1:
        extra, fewer = sorted(ja - js), sorted(js - ja)
        why = []
        if extra:
            why.append(f"it also jackets {members_text(extra, R.nf, R.nb)}")
        if fewer:
            why.append(f"it does not need to jacket {members_text(fewer, R.nf, R.nb)}")
        if not why:
            why.append("the same members are jacketed, with slightly different jackets")
        s.append(f"The jacketing costs {_f(abs(dj))} EUR {'more' if dj > 0 else 'less'} ({'; '.join(why)}). ")
    # performance
    da, dsel = _num(alt.get("Seismic_DLS_Utilization", alt.get("Drift_Utilization"))), \
        _num(sel.get("Seismic_DLS_Utilization", sel.get("Drift_Utilization")))
    if np.isfinite(da) and np.isfinite(dsel) and abs(da - dsel) > 0.02:
        better = da < dsel
        if better and max(da, dsel) >= 0.6:
            s.append(f"Its drift utilization is {_f(da, 2)} instead of {_f(dsel, 2)}: the frame is stiffer and has more "
                     "drift margin, but the selected strategy already meets the limit, and ARCOPY does not pay for "
                     "extra margin. ")
        elif better and "drift" in said:
            s.append(f"Its drift utilization is {_f(da, 2)} instead of {_f(dsel, 2)}: more margin, which no check needs. ")
        elif better:
            said.add("drift")
            s.append(f"Its drift utilization is {_f(da, 2)} instead of {_f(dsel, 2)}: the frame is stiffer, but the drift "
                     "is not what governs, because both values are well below 1, and ARCOPY does not pay for margin "
                     "that no check needs. ")
        else:
            s.append(f"Its drift utilization is {_f(da, 2)} instead of {_f(dsel, 2)}: "
                     + ("the frame is stiffer. " if better else "the frame is less stiff, but still within the limit. "))
    # ties with another alternative (a tie with the selected strategy is handled above)
    for j in [j for j in ties.get(k, []) if j != 0]:
        other = R.top.iloc[j]
        if _mirror(alt, other, R.bays):
            s.append(f"It has exactly the same cost as rank {j + 1}: the frame is symmetric and the two layouts are "
                     f"mirror images, so they give the same results. ")
        else:
            s.append(f"It has the same cost as rank {j + 1}. ")
    return "".join(s)


def _sensitivity(R):
    """Does the selected strategy stay the cheapest feasible one if the wall or jacket costs change by +/-20 %?"""
    f = R.g[R.feas]
    if len(f) < 2:
        return None
    out = []
    w = pd.to_numeric(f["Wall_Cost"], errors="coerce").fillna(0).values
    j = pd.to_numeric(f["Jacketing_Cost"], errors="coerce").fillna(0).values
    for lab, fw, fj in (("all wall costs +20 %", 1.2, 1.0), ("all wall costs −20 %", 0.8, 1.0),
                        ("all jacketing costs +20 %", 1.0, 1.2), ("all jacketing costs −20 %", 1.0, 0.8)):
        tot = fw * w + fj * j
        best = int(np.argmin(tot))
        same = f.index[best] == R.g.index[0] or abs(tot[best] - tot[list(f.index).index(R.g.index[0])]) < 0.5
        out.append((lab, same, f.iloc[best], tot[best]))
    return out


# ----------------------------------------------------------------------------------------
# the Word document
# ----------------------------------------------------------------------------------------
def export_selection_report(run_dir, state=None, out_dir=None):
    """Writes <run>/report/retrofit_selection_explained.docx. Returns its path (None if not possible)."""
    try:
        from docx import Document
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Inches, Pt, RGBColor
    except ImportError:
        print("⚠ python-docx not installed: explained selection report skipped.")
        return None
    R = RunData(run_dir, state)
    out_dir = out_dir or os.path.join(R.run_dir, "report")
    fig_dir = os.path.join(out_dir, "figures_selection")
    os.makedirs(fig_dir, exist_ok=True)
    sel, top, g = R.sel, R.top, R.g
    if not _num(sel["Total_Retrofit_Cost"], 0.0) > 0:
        # a frame that needs no retrofit (an empty project, or one that already passes): the selected strategy costs
        # nothing, so there is nothing to explain and the cost comparisons would divide by zero
        print("ℹ Explained selection report not written: the selected strategy costs nothing (no retrofit is needed).")
        return None
    n_all, n_feas = len(g), int(R.feas.sum())
    feasible_sel = _yes(sel["Complete_Feasible"])

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(5)
    for sec in doc.sections:
        sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)       # A4
        sec.left_margin = sec.right_margin = Inches(0.95)
    for lvl, size in ((1, 13), (2, 11.5)):
        hs = doc.styles[f"Heading {lvl}"]
        hs.font.name, hs.font.size = "Calibri", Pt(size)
        hs.font.color.rgb = RGBColor(0x1D, 0x35, 0x57)
    nfig, ntab = [0], [0]

    def para(text, size=None, italic=False, align=None, after=None):
        p = doc.add_paragraph()
        for i, part in enumerate(re.split(r"\*\*", text)):
            r = p.add_run(part)
            r.bold = i % 2 == 1
            r.italic = italic
            if size:
                r.font.size = Pt(size)
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if after is not None:
            p.paragraph_format.space_after = Pt(after)
        return p

    def bullet(text):
        p = doc.add_paragraph(style="List Bullet")
        for i, part in enumerate(re.split(r"\*\*", text)):
            p.add_run(part).bold = i % 2 == 1
        return p

    def figure(path, caption, width=6.3):
        if not path or not os.path.isfile(path):
            return
        nfig[0] += 1
        doc.add_paragraph().add_run().add_picture(path, width=Inches(width))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c = para(f"**Figure {nfig[0]}.** {caption}", size=9, align="center", after=10)
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def shade(cell, hexcolor):
        tcPr = cell._tc.get_or_add_tcPr()
        sh = OxmlElement("w:shd")
        sh.set(qn("w:val"), "clear")
        sh.set(qn("w:color"), "auto")
        sh.set(qn("w:fill"), hexcolor)
        tcPr.append(sh)

    def table(caption, header, rows, widths=None, font=8.5, highlight_first=False):
        ntab[0] += 1
        cp = para(f"**Table {ntab[0]}.** {caption}", size=9, after=3)
        cp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        t = doc.add_table(rows=1, cols=len(header))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for j, h in enumerate(header):
            c = t.rows[0].cells[j]
            c.text = ""
            r = c.paragraphs[0].add_run(str(h))
            r.bold, r.font.size = True, Pt(font)
            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            shade(c, "1F4E79")
        for i, row in enumerate(rows):
            cells = t.add_row().cells
            for j, v in enumerate(row):
                cells[j].text = ""
                r = cells[j].paragraphs[0].add_run(str(v))
                r.font.size = Pt(font)
                if highlight_first and i == 0:
                    r.bold = True
                    shade(cells[j], "DCE9F7")
        if widths:
            t.autofit = False
            for j, w in enumerate(widths):
                t.columns[j].width = Inches(w)
            for row in t.rows:
                for j, w in enumerate(widths):
                    row.cells[j].width = Inches(w)
        doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    # ---------------- title
    tp = doc.add_paragraph()
    tr = tp.add_run("Why this retrofit strategy?")
    tr.bold, tr.font.size = True, Pt(18)
    tr.font.color.rgb = RGBColor(0x1D, 0x35, 0x57)
    para(f"Explained choice among the five best strategies · run {R.name} · "
         f"{datetime.date.today().isoformat()} · ARCOPY", size=10, italic=True, after=12)
    para("This report explains the decision of the retrofit optimizer: which strategy was selected, by which rule, "
         "and why each of the other good strategies was not. The numbers come from the results of the run. The "
         "complete description of the frame, the analyses and the selected design is in the main report "
         "(retrofit_report.docx).", italic=True, size=9.5)

    # ---------------- 1. answer in short
    doc.add_heading("1. The answer in short", level=1)
    jk = jacketed_ids(sel)
    c0 = _num(sel["Total_Retrofit_Cost"])
    gc = pd.to_numeric(g["Total_Retrofit_Cost"], errors="coerce")
    tied = [i for i in range(1, len(g)) if R.feas.iloc[i] and abs(gc.iloc[i] - c0) < 0.01] if feasible_sel else []
    nxt = next((i for i in range(1, len(g)) if R.feas.iloc[i] and gc.iloc[i] - c0 >= 0.01), None)
    second = nxt
    if feasible_sel:
        txt = (f"The selected strategy is **{walls_text(sel)}**, together with RC jackets on "
               f"{members_text(jk, R.nf, R.nb)}. Its estimated cost is **{_f(sel['Total_Retrofit_Cost'])} EUR** "
               f"({_f(sel['Wall_Cost'])} EUR for the walls and {_f(sel['Jacketing_Cost'])} EUR for the jackets). "
               f"Of the {n_all} complete strategies that ARCOPY analysed, {n_feas} pass all the checks, and this is the "
               f"cheapest of them.")
        para(txt)
        reasons = [f"After the walls and the jackets, every member satisfies Eurocode 2 (largest utilization "
                   f"η = {_f(sel['Final_Max_EC2_Utilization'], 2)}) and the drift checks are met "
                   f"(drift utilization {_f(sel.get('Seismic_DLS_Utilization', sel.get('Drift_Utilization')), 2)})."]
        for i in tied:
            ti = g.iloc[i]
            reasons.append(f"The strategy ranked {i + 1} ({walls_text(ti, short=True)}) costs exactly the same"
                           + (": it is the mirror image of the selected one in the symmetric frame, so the two are "
                              "equivalent. " if _mirror(sel, ti, R.bays) else ". ") + tie_rule(R.method))
        if nxt is not None:
            s2 = g.iloc[nxt]
            dd = _num(s2["Total_Retrofit_Cost"]) - _num(sel["Total_Retrofit_Cost"])
            reasons.append(f"The next feasible strategy with a different cost ({walls_text(s2, short=True)}) costs "
                           f"{_f(dd)} EUR more (+{_f(100 * dd / _num(sel['Total_Retrofit_Cost']), 1)} %).")
        cheaper = g[(~R.feas) & (pd.to_numeric(g["Total_Retrofit_Cost"], errors="coerce") < _num(sel["Total_Retrofit_Cost"]))]
        if len(cheaper):
            reasons.append(f"{_plural(len(cheaper), 'strategy', 'strategies')} would cost less, but "
                           f"{'it does' if len(cheaper) == 1 else 'they do'} not pass all the checks (Section 5).")
        nw = g[g["Candidate_ID"].astype(str).str.upper().eq("NO_NEW_WALL")]
        if len(nw) and not _yes(nw.iloc[0]["Complete_Feasible"]):
            reasons.append("Jacketing alone, without new walls, is not enough: "
                           f"{_fails_text(nw.iloc[0], R)}.")
        for r_ in reasons:
            bullet(r_)
    else:
        para(f"None of the {n_all} strategies analysed passes all the checks. The strategy shown as selected, "
             f"**{walls_text(sel)}** with jackets on {members_text(jk, R.nf, R.nb)}, is the one that is closest to "
             f"passing them (smallest penalized cost). It is not a valid retrofit: {_fails_text(sel, R)}. A larger "
             f"search budget, thicker or longer walls, larger jacket limits or another technique is needed.")

    # ---------------- 2. rule
    doc.add_heading("2. How ARCOPY chooses a strategy", level=1)
    para("Each strategy is **complete**: a layout of new RC walls (possibly none) plus the concrete jacketing that "
         "the members still need after the walls are added. For every layout ARCOPY repeats all the analyses on the "
         "new frame, finds the members that still fail and jackets them step by step until they pass or the jacket "
         "reaches its limits. A strategy is **feasible** only when all of the following are true:")
    lim = f" (limit {R.dls_limit:g})" if np.isfinite(R.dls_limit) else ""
    for b in (f"every member has a utilization η ≤ 1 under all the ULS and seismic combinations (Eurocode 2 checks);",
              f"the interstorey drift is within the limits: static drift ratio and Eurocode 8 damage limitation{lim}, "
              f"with the second-order coefficient θ ≤ 0.30;",
              f"every jacket respects the limits given for the run: thickness ≤ {R.max_t:g} mm and jacketed section "
              f"at most {R.max_ratio:g} times the original dimension."):
        bullet(b)
    rule = ("Among the feasible strategies, the one with the **lowest total cost** is selected. The total cost is the "
            "cost of the walls plus the cost of the jackets; each includes materials, labour, indirect costs and site "
            "overheads, and the walls also include the foundation and connection works of each new wall line. "
            "Drift and utilization are therefore conditions to satisfy, not goals: a strategy with more margin is "
            "not preferred if it costs more. ")
    if R.method == "bayesian":
        rule += ("When two strategies have exactly the same cost, the one found first is kept. ")
    else:
        rule += ("When two strategies have the same cost, the one with the smaller drift utilization is preferred, "
                 "then the more constructible one, then the one with the smaller largest utilization. ")
    para(rule)
    if R.method == "bayesian":
        tested = int((~R.hist["Cached"].astype(bool)).sum()) if R.hist is not None and "Cached" in R.hist else n_all
        found = ""
        if R.hist is not None and {"Analysis", "Total_Cost", "Feasible"} <= set(R.hist.columns):
            hh = R.hist[R.hist["Feasible"].astype(str).str.upper().eq("YES")]
            if len(hh):
                i = pd.to_numeric(hh["Total_Cost"], errors="coerce").idxmin()
                found = f" The selected strategy was found at analysis {int(hh.loc[i, 'Analysis'])}."
        para(f"The wall layouts were proposed by the **Bayesian search** (Tree-structured Parzen Estimator): each new "
             f"layout is chosen from what the previous ones showed"
             + (f", with a budget of {int(R.budget)} complete analyses" if R.budget else "")
             + f". {tested} different strategies were analysed, {n_feas} of them feasible.{found} The search is "
               "heuristic: it finds a very good strategy with few analyses, but it does not prove that no cheaper "
               "feasible strategy exists.")
    else:
        para(f"The wall layouts were proposed by the **drift-based screening**: all layouts were ranked with a quick "
             f"drift check and the best ones were analysed completely. {n_all} strategies were analysed, {n_feas} of "
             f"them feasible.")

    # ---------------- 3. five best
    doc.add_heading("3. The five best strategies", level=1)
    para("Table 1 lists the five strategies at the top of the ranking, Figure 1 shows where their walls and jackets "
         "are, and Figure 2 splits their cost into walls and jacketing.")
    rows = []
    for i, (_, r) in enumerate(top.iterrows()):
        d = _num(r["Total_Retrofit_Cost"]) - _num(sel["Total_Retrofit_Cost"])
        rows.append([("1 (selected)" if i == 0 else str(i + 1)), walls_text(r, short=True),
                     str(len(jacketed_ids(r))), _f(r["Wall_Cost"]), _f(r["Jacketing_Cost"]),
                     _f(r["Total_Retrofit_Cost"]), "–" if i == 0 else f"+{_f(d)} (+{_f(100 * d / _num(sel['Total_Retrofit_Cost']), 1)} %)",
                     _f(r["Final_Max_EC2_Utilization"], 2),
                     _f(r.get("Seismic_DLS_Utilization", r.get("Drift_Utilization")), 2),
                     "yes" if _yes(r["Complete_Feasible"]) else "no"])
    table("The five best strategies (costs in EUR; drift utilization = largest of static and damage-limitation "
          "drift, divided by the limit).",
          ["Rank", "New walls", "Jacketed members", "Walls", "Jackets", "Total", "Difference", "Max η",
           "Drift util.", "Feasible"], rows,
          widths=[0.62, 1.35, 0.6, 0.52, 0.52, 0.55, 0.75, 0.42, 0.45, 0.56], font=7.5, highlight_first=True)
    figure(fig_layouts(R, os.path.join(fig_dir, "s1_layouts_top5.png")),
           "New walls (blue, hatched) and jacketed members (orange) of the five best strategies, with their total "
           "cost. The selected strategy is the first one.")
    figure(fig_costs(R, os.path.join(fig_dir, "s2_costs_top5.png")),
           "Cost of the five best strategies, split into new walls and jacketing (thousand EUR).", width=6.0)

    # ---------------- 4. comparison
    doc.add_heading("4. The selected strategy compared with each alternative", level=1)
    para(f"The selected strategy ({walls_text(sel, short=True)}) is the reference. For each of the other four, the "
         "paragraphs below give the cost difference, where it comes from, and what changes in the behaviour of the "
         "frame.")
    ties = {}
    costs = [round(_num(c), 2) for c in top["Total_Retrofit_Cost"]]
    for a in range(len(costs)):
        for b in range(len(costs)):
            if a != b and abs(costs[a] - costs[b]) < 0.01:
                ties.setdefault(a, []).append(b)
    said = set()
    for k in range(1, len(top)):
        para(_compare_text(sel, top.iloc[k], k, R, ties, said))

    # ---------------- 5. rejected
    doc.add_heading("5. Cheaper strategies that were rejected", level=1)
    c_sel = _num(sel["Total_Retrofit_Cost"])
    cheaper = g[(~R.feas) & (pd.to_numeric(g["Total_Retrofit_Cost"], errors="coerce") < c_sel)].copy()
    cheaper = cheaper.sort_values("Total_Retrofit_Cost")
    if len(cheaper):
        para(f"{_plural(len(cheaper), 'strategy', 'strategies')} of the search would cost less than the selected one. "
             "None of them is acceptable, because a strategy must pass every check. Their cost is also not a real "
             "cost: they leave a problem unsolved, and solving it would need another technique.")
        rows = []
        for _, r in cheaper.head(8).iterrows():
            rows.append([walls_text(r, short=True), _f(r["Total_Retrofit_Cost"]),
                         _f(c_sel - _num(r['Total_Retrofit_Cost'])), _fails_text(r, R)])
        table("Strategies cheaper than the selected one, and why they are not feasible (costs in EUR).",
              ["New walls", "Total", "Saving", "Why not feasible"], rows, widths=[1.55, 0.6, 0.6, 3.6], font=8)
        if len(cheaper) > 8:
            para(f"({len(cheaper) - 8} more are in retrofit_global_optimization.csv.)", size=9, italic=True)
    else:
        para("No strategy of the search is cheaper than the selected one: it is also the cheapest of all the "
             "strategies analysed, feasible or not.")
    nw = g[g["Candidate_ID"].astype(str).str.upper().eq("NO_NEW_WALL")]
    if len(nw):
        r = nw.iloc[0]
        if _yes(r["Complete_Feasible"]):
            para(f"**Jacketing without new walls** is feasible and costs {_f(r['Total_Retrofit_Cost'])} EUR, "
                 f"{_f(_num(r['Total_Retrofit_Cost']) - c_sel)} EUR more than the selected strategy: here the walls "
                 "pay for themselves by reducing the jacketing.")
        else:
            para(f"**Jacketing without new walls** was analysed as well ({_f(r['Total_Retrofit_Cost'])} EUR, "
                 f"{_plural(len(jacketed_ids(r)), 'member')} jacketed). It is not feasible: {_fails_text(r, R)}. "
                 "Without new walls the seismic forces stay on the existing columns and beams, and the jackets alone "
                 "cannot carry them.")

    # ---------------- 6. what decides
    doc.add_heading("6. What decides the choice", level=1)
    if len(top) >= 2:
        tf = top[top["Complete_Feasible"].map(_yes)]
        tf = tf if len(tf) >= 2 else g[R.feas].head(5)
        wmin, wmax = pd.to_numeric(tf["Wall_Cost"]).min(), pd.to_numeric(tf["Wall_Cost"]).max()
        jmin, jmax = pd.to_numeric(tf["Jacketing_Cost"]).min(), pd.to_numeric(tf["Jacketing_Cost"]).max()
        mfa = pd.to_numeric(g.loc[R.feas, "Member_Failures_After_Walls"], errors="coerce")
        which = "five best strategies" if len(tf) == len(top) else f"{len(tf)} best feasible strategies"
        if (jmax - jmin) < (wmax - wmin):
            word = "little" if (jmax - jmin) < 0.3 * (wmax - wmin) else "less"
            txt = (f"Among the {which} the jacketing cost changes {word} ({_f(jmin)} to {_f(jmax)} EUR) "
                   f"than the wall cost ({_f(wmin)} to {_f(wmax)} EUR). " if word == "less" else
                   f"Among the {which} the jacketing cost changes little ({_f(jmin)} to {_f(jmax)} EUR), "
                   f"while the wall cost changes more ({_f(wmin)} to {_f(wmax)} EUR). ")
            if len(mfa) and mfa.min() > 0:
                txt += (f"In every feasible strategy at least {int(mfa.min())} members still fail after the walls are "
                        "added, so jacketing is always needed and its cost is almost fixed. ")
            txt += ("The choice is therefore decided by the walls: the cheapest wall that brings the frame within the "
                    "checks, together with the jacketing, wins.")
        else:
            txt = (f"Among the {which} the wall cost changes from {_f(wmin)} to {_f(wmax)} EUR and the "
                   f"jacketing cost from {_f(jmin)} to {_f(jmax)} EUR: the choice is decided by the balance between "
                   "the two, because a stiffer wall layout reduces the jacketing and the opposite.")
        para(txt)
        dsel = _num(sel.get("Seismic_DLS_Utilization", sel.get("Drift_Utilization")))
        dmin = pd.to_numeric(top.get("Seismic_DLS_Utilization", top.get("Drift_Utilization")), errors="coerce").min()
        if np.isfinite(dsel) and dsel >= 0.6:
            para(f"The drift check also matters: the selected strategy uses {_f(100 * dsel, 0)} % of the drift limit. "
                 "Stiffer layouts would be needed if the limit were stricter, and they cost more.")
        if np.isfinite(dsel) and dsel < 0.6:
            para(f"The drift is not governing: the selected strategy uses {_f(100 * dsel, 0)} % of the drift limit "
                 + (f"(the stiffest of the five uses {_f(100 * dmin, 0)} %). " if np.isfinite(dmin) and dmin < dsel - 0.02 else ". ")
                 + "What governs is the strength of the members, which the jackets provide.")
        if second is not None:
            s2 = g.iloc[second]
            gap = 100 * (_num(s2["Total_Retrofit_Cost"]) - c_sel) / c_sel
            if tied:
                para(f"{_plural(len(tied), 'strategy', 'strategies')} cost{'s' if len(tied) == 1 else ''} exactly the same as the "
                     "selected one (Section 4); the comparison below is with the next feasible strategy that costs more.")
            if gap < 5:
                para(f"The gap to the next feasible strategy is small ({_f(gap, 1)} %), within the uncertainty of the "
                     "unit costs. The two strategies are practically equivalent in cost, and other criteria can decide "
                     f"between them: for example the construction time ({_f(sel.get('Total_Duration_Days'), 1)} days "
                     f"for the selected strategy and {_f(s2.get('Total_Duration_Days'), 1)} days for the next one), the "
                     "disturbance to the use of the building, or the architecture.")
            else:
                para(f"The gap to the next feasible strategy is {_f(gap, 1)} %, larger than the usual uncertainty of "
                     "unit costs: the choice is clear.")
    sens = _sensitivity(R)
    if sens:
        rows = [[lab, "yes" if same else "no", "–" if same else walls_text(best, short=True),
                 _f(tot)] for lab, same, best, tot in sens]
        stay = all(s for _, s, _, _ in sens)
        para("To check how much the choice depends on the unit costs, the costs of all the feasible strategies were "
             "recomputed with the wall costs or the jacketing costs changed by 20 % (Table "
             f"{ntab[0] + 1}). " + ("The selected strategy stays the cheapest in all four cases." if stay else
                                    "In some cases another strategy becomes the cheapest: the choice depends on the "
                                    "unit costs, which should then be checked for the real site."))
        table("Cheapest feasible strategy when the unit costs change (costs in EUR).",
              ["Change of unit costs", "Same choice?", "Cheapest strategy otherwise", "Its cost"], rows,
              widths=[1.8, 0.9, 2.75, 0.85], font=8.5)

    # ---------------- 7. checks
    doc.add_heading("7. Checks of the selected strategy", level=1)
    rows = [["Largest member utilization η (EC2, ULS and seismic)", _f(sel["Final_Max_EC2_Utilization"], 3), "≤ 1",
             "OK" if _num(sel["Final_Max_EC2_Utilization"], 9) <= 1 else "NOT OK"],
            ["Members still failing after jacketing", str(int(_num(sel.get("Final_Failed_Members"), 0))), "0",
             "OK" if int(_num(sel.get("Final_Failed_Members"), 0)) == 0 else "NOT OK"]]
    mdr, mdl = _num(sel.get("Max_Drift_Ratio")), _num(sel.get("Drift_Limit_Ratio"))
    if np.isfinite(mdr):
        rows.append(["Static interstorey drift ratio", f"{100 * mdr:.3f} %", f"≤ {100 * mdl:.2f} %" if np.isfinite(mdl) else "",
                     "OK" if not np.isfinite(mdl) or mdr <= mdl else "NOT OK"])
    dls = _num(sel.get("Seismic_DLS_Utilization"))
    if np.isfinite(dls):
        rows.append(["EC8 damage limitation (utilization)", _f(dls, 3), "≤ 1", "OK" if dls <= 1 else "NOT OK"])
    th = _num(sel.get("Seismic_Theta_Max"))
    if np.isfinite(th):
        rows.append(["Second-order coefficient θ (largest storey)", _f(th, 4), "≤ 0.10 (no amplification), ≤ 0.30",
                     "OK" if th <= 0.3 else "NOT OK"])
    if R.jrep is not None and "Chosen_Jacket_Thickness_mm" in R.jrep:
        tmax = pd.to_numeric(R.jrep["Chosen_Jacket_Thickness_mm"], errors="coerce").max()
        rows.append(["Thickest jacket", f"{_f(tmax, 0)} mm", f"≤ {R.max_t:g} mm", "OK" if tmax <= R.max_t + 1e-6 else "NOT OK"])
        ratios = []
        for _, jr in R.jrep.iterrows():
            t_ = _num(jr.get("Chosen_Jacket_Thickness_mm"), 0)
            sec = R.existing_section(jr["Element"])
            if sec is not None and t_ > 0:
                d0 = min(float(sec.b_mm), float(sec.h_mm))
                ratios.append((d0 + 2 * t_) / d0)
        if ratios:
            rows.append(["Jacketed / original section dimension (largest)", _f(max(ratios), 2), f"≤ {R.max_ratio:g}",
                         "OK" if max(ratios) <= R.max_ratio + 1e-9 else "NOT OK"])
    t1, fb = _num(sel.get("Seismic_T1_s")), _num(sel.get("Seismic_Fb_kN"))
    if np.isfinite(t1):
        rows.append(["Fundamental period T1 / base shear Fb (information)", f"{_f(t1, 3)} s / {_f(fb, 0)} kN", "", ""])
    table("Checks of the selected strategy.", ["Check", "Value", "Limit", "Result"], rows,
          widths=[2.9, 1.25, 1.6, 0.6], font=8.5)
    if R.summary:
        keys = [k for k in ("Members with η > 1", "Max utilization η", "EC8 DLS utilization", "Fundamental period T1")
                if k in R.summary]
        if keys:
            para("From the existing frame to the retrofitted one (values of the main report). "
                 + "; ".join(f"{k} {R.summary[k]}" for k in keys) + ".")

    # ---------------- 8. all strategies
    doc.add_heading("8. All the strategies analysed", level=1)
    para(f"Figure 3 shows all the {n_all} strategies by cost and by the largest member utilization after jacketing. "
         "Feasible strategies are below the dashed line η = 1 and also pass the drift checks; the numbers mark the "
         "five best. Strategies on the left of the selected one are cheaper but not feasible.")
    figure(fig_all(R, os.path.join(fig_dir, "s3_all_strategies.png")),
           "All analysed strategies: total cost against the largest utilization η after jacketing. Blue circles: "
           "feasible; orange crosses: not feasible; ring: selected strategy.", width=6.0)

    # ---------------- 9. limits
    doc.add_heading("9. Limits of this choice", level=1)
    for b in ("The costs are estimates from the unit costs given for the run; with the real prices of the site the "
              "ranking can change (Section 6).",
              "The analysis is linear and planar; the new walls are modelled as equivalent braces and must be designed "
              "separately, with their foundations.",
              "The search is heuristic: the selected strategy is the best of those analysed, not a proven optimum.",
              "The selected strategy should be confirmed with a nonlinear analysis before the final design."):
        bullet(b)

    path = os.path.join(out_dir, REPORT_NAME)
    doc.save(path)
    print(f"✔ Explained selection report: {path}")
    return path
