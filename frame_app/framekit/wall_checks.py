"""Checks of the existing RC wall panels (project part existing_walls): their bars and their in-plane shear.

A panel is one storey of one bay, between two columns. ARCOPY models it as two diagonal braces with the shear
stiffness of the wall (opensees_model.py); the shear of a panel is the horizontal part of the forces of its two
braces. A wall is the stack of panels of one bay on consecutive storeys: its height hw and length lw give the
aspect ratio that some rules need.

The bars are the same in every panel (WALL_REINFORCEMENT_KEYS):
  vertical (longitudinal) bars: diameter and spacing along the wall (direction x), straight in z;
  horizontal bars: diameter and spacing up the wall (direction z), straight in x, no hooks (in a panel between columns
  they run into the columns);
  curtains: the meshes across the thickness, 1 to 4 (default 2): 1 = one mesh in the middle, 2 = one mesh near each
  face, 3 or 4 = the outer meshes near the faces and the others between them with equal gaps;
  cover of the outer bars (the horizontal bars, outside the vertical bars); the steel (empty = default steel);
  ties across the thickness (direction y), linking the vertical bars of the curtains: number per m² of wall (default
  4) and their diameter (default 6 mm).

The rules follow the code of the load combinations of Design data (combination_basis.code):
  EN1990, or no code (the Eurocode set of earlier versions) -> Eurocodes, EN 1992-1-1 and EN 1998-1 (DCM);
  NTC2018 -> NTC 2018 (D.M. 17/01/2018) with its Circolare 2019, and EN 1992-1-1 9.6 with the Italian NA (DM 31/07/2012)
             for the wall outside the dissipative zone (NTC 7.4.6.2.4 and Ch. 12): As,vmin = 0.004 Ac;
  ASCE7-22 -> ACI 318-19 (the concrete code that ASCE 7-22 refers to).
The clause of each rule is written next to it in the tables. The page ARCOPY Studio (web/engine.js, wallRules) uses
the same rules: change both together.
"""
import math

import pandas as pd

WALL_REINFORCEMENT_KEYS = ("vertical_bar_mm", "vertical_spacing_mm", "horizontal_bar_mm", "horizontal_spacing_mm",
                           "curtains", "cover_mm", "steel", "ties_per_m2", "tie_bar_mm")
DEFAULT_CURTAINS, MAX_CURTAINS = 2, 4
DEFAULT_TIES_PER_M2, DEFAULT_TIE_BAR_MM = 4.0, 6.0
STEEL_DENSITY = 7850.0                      # kg/m3
TIE_HOOK_BARS = 10.0                        # each hook of a tie, in bar diameters (for its length in the quantities)

STANDARD_OF_CODE = {"EN1990": "EC", "NTC2018": "NTC", "ASCE7-22": "ACI"}
STANDARD_NAME = {"EC": "EN 1992-1-1 and EN 1998-1", "NTC": "NTC 2018 and EN 1992-1-1 with the Italian NA", "ACI": "ACI 318-19"}


def standard_for(combination_code):
    """EC, NTC or ACI for the code of the load combinations (None: the Eurocode set of earlier versions)."""
    return STANDARD_OF_CODE.get(str(combination_code or "").strip().upper(), "EC")


def bar_area(d_mm):
    return math.pi * float(d_mm) ** 2 / 4.0


def curtains(r):
    """The number of curtains (meshes across the thickness), 1 to 4; 2 when not given."""
    return int(r.get("curtains") or DEFAULT_CURTAINS)


def ties(r):
    """(ties per m² of wall, their diameter in mm); 4 and 6 when not given. A wall of one curtain has no ties."""
    nt = r.get("ties_per_m2")
    dt = r.get("tie_bar_mm")
    return (DEFAULT_TIES_PER_M2 if nt is None else float(nt)), (DEFAULT_TIE_BAR_MM if dt is None else float(dt))


def ratios(r, t_mm):
    """(rho_v, rho_h): area of the vertical and of the horizontal bars over the area of concrete (all curtains)."""
    n = curtains(r)
    t = float(t_mm)
    rho_v = n * bar_area(r["vertical_bar_mm"]) / (float(r["vertical_spacing_mm"]) * t)
    rho_h = n * bar_area(r["horizontal_bar_mm"]) / (float(r["horizontal_spacing_mm"]) * t)
    return rho_v, rho_h


def bars_fit_text(r, t_mm):
    """A message when the bars and their cover do not fit in the thickness ("" when they fit): each curtain takes one
    horizontal and one vertical bar, 2 × cover + curtains × (horizontal bar + vertical bar) <= t."""
    n = curtains(r)
    c, dv, dh = float(r.get("cover_mm") or 30.0), float(r["vertical_bar_mm"]), float(r["horizontal_bar_mm"])
    need = bars_need_mm(r)
    if need > float(t_mm) + 1e-9:
        return (f"the bars do not fit in the thickness {float(t_mm):g} mm: 2 × cover + {n} × (horizontal bar + "
                f"vertical bar) = {need:g} mm.")
    return ""


def bars_need_mm(r):
    """The thickness that the bars and their cover take: 2 × cover + curtains × (horizontal bar + vertical bar)."""
    c, dv, dh = float(r.get("cover_mm") or 30.0), float(r["vertical_bar_mm"]), float(r["horizontal_bar_mm"])
    return 2.0 * c + curtains(r) * (dh + dv)


def aci_alpha_c(hw_lw):
    """ACI 318-19 11.5.4.3: 0.25 for hw/lw <= 1.5, 0.17 for hw/lw >= 2.0, linear between (SI units)."""
    if hw_lw <= 1.5:
        return 0.25
    if hw_lw >= 2.0:
        return 0.17
    return 0.25 + (0.17 - 0.25) * (hw_lw - 1.5) / 0.5


# ----------------------------------------------------------------------------- the rules of the bars
def _row(check, direction, value, limit, unit, clause, ok, kind="limit", wall="all panels"):
    return {"Check": check, "Direction": direction, "Value": value, "Limit": limit, "Unit": unit,
            "Clause": clause, "Result": ("OK" if ok else "NOT OK") if ok is not None else "note",
            "Kind": kind, "Wall": wall}


def detailing_checks(r, t_mm, standard, walls=None, fyk=None, seismic=True, ductility=None):
    """The checks of the bars: a list of rows (Check, Direction, Value, Limit, Unit, Clause, Result, Kind, Wall).

    walls: [{"name", "lw_m", "hw_m", "hs_m"}] for the rules that depend on the wall (ACI: two curtains when hw/lw >= 2;
    EN 1998-1 and NTC 2018: thickness of the web against the largest storey height hs of the wall). fyk: the
    specified strength of the bars (ACI 318-19 Table 11.6.1: the class fy >= 420 MPa). seismic: False when the run has
    no seismic analysis: the rules for the seismic design are then notes. ductility: "DCH" with EN 1998-1 adds the
    rules of the web of DCH ductile walls (EN 1998-1 5.5.3.4.5(13)-(15))."""
    t = float(t_mm)
    n = curtains(r)
    nt, dt = ties(r)
    tied = n >= 2 and nt > 0                    # ties link the curtains: none with one curtain
    dv, sv = float(r["vertical_bar_mm"]), float(r["vertical_spacing_mm"])
    dh, sh = float(r["horizontal_bar_mm"]), float(r["horizontal_spacing_mm"])
    c = float(r.get("cover_mm") or 30.0)
    rho_v, rho_h = ratios(r, t)
    # the outer steel: the horizontal bars, or the hooks of the ties where they are thicker (they lie beside the
    # horizontal bars, around the outer vertical bars): its cover and its diameter
    do, co = (dt, c - (dt - dh)) if tied and dt > dh else (dh, c)
    dlim = f"≥ {do:g} (tie diameter)" if do != dh else f"≥ {dh:g} (bar diameter)"
    pv, ph = round(100.0 * rho_v, 3), round(100.0 * rho_h, 3)
    rows = []
    fit = bars_fit_text(r, t)
    rows.append(_row("Bars and cover inside the thickness", "y", round(bars_need_mm(r), 1), f"≤ {t:g}", "mm",
                     "geometry", not fit))
    hs = max([float(w.get("hs_m") or 0.0) for w in walls or []] or [0.0]) * 1000.0
    tmin = max(150.0, hs / 20.0)
    if standard == "EC":
        rows += [
            _row("Vertical bars: amount ρv", "z", pv, "≥ 0.2", "%", "EN 1992-1-1, 9.6.2(1)", rho_v >= 0.002 - 1e-12),
            _row("Vertical bars: amount ρv", "z", pv, "≤ 4", "%", "EN 1992-1-1, 9.6.2(1)", rho_v <= 0.04 + 1e-12),
            _row("Vertical bars: spacing", "x", sv, f"≤ {min(3.0 * t, 400.0):g} (3 t, 400 mm)", "mm",
                 "EN 1992-1-1, 9.6.2(3)", sv <= min(3.0 * t, 400.0) + 1e-9),
            _row("Horizontal bars: amount ρh", "x", ph, f"≥ {100.0 * max(0.25 * rho_v, 0.001):.3f} (25 % of ρv, 0.1 %)",
                 "%", "EN 1992-1-1, 9.6.3(1)", rho_h >= max(0.25 * rho_v, 0.001) - 1e-12),
            _row("Horizontal bars: spacing", "z", sh, "≤ 400", "mm", "EN 1992-1-1, 9.6.3(2)", sh <= 400.0 + 1e-9),
            _row("Cover of the outer bars (bond)", "y", co, dlim, "mm",
                 "EN 1992-1-1, 4.4.1.2(3)", co >= do - 1e-9),
        ]
        if rho_v > 0.02:
            rows.append(_row("Links across the thickness", "y", pv, "needed above 2 %", "%",
                             "EN 1992-1-1, 9.6.4(1)", None, kind="note"))
        # 9.6.3(1): horizontal bars at each surface, between the vertical bars and the surface; 9.6.2(2): half of
        # As,vmin at each face. One mesh in the middle does not meet them.
        rows.append(_row("Bars at both faces", "y", n, "2 or more curtains", "", "EN 1992-1-1, 9.6.3(1) and 9.6.2(2)",
                         n >= 2))
        # 9.6.4(2): links, at least 4 per m², where the vertical bars are nearest the faces. Here the horizontal bars
        # are outside the vertical ones (9.6.3(1)), so the links are not asked: information.
        if n >= 2:
            rows.append(_row("Ties across the thickness", "y", nt, "4 per m² where the vertical bars are nearest the faces "
                             "(here the horizontal bars are outside)", "per m²", "EN 1992-1-1, 9.6.4(2)", None, kind="note"))
        if hs > 0:
            rows.append(_row("Thickness of the web (seismic)", "y", t, f"≥ {tmin:g} (150 mm, hs / 20)", "mm",
                             "EN 1998-1, 5.4.1.2.3(1)", t >= tmin - 1e-9, kind="seismic"))
        if str(ductility or "").upper() == "DCH":    # EN 1998-1 5.5.3.4.5(13)-(15): the web of ductile walls, DCH
            dmax, smv, smh = t / 8.0, min(250.0, 25.0 * dv), min(250.0, 25.0 * dh)
            rows += [
                _row("Vertical bars: amount ρv (DCH)", "z", pv, "≥ 0.2", "%", "EN 1998-1, 5.5.3.4.5(13)",
                     rho_v >= 0.002 - 1e-12, kind="seismic"),
                _row("Horizontal bars: amount ρh (DCH)", "x", ph, "≥ 0.2", "%", "EN 1998-1, 5.5.3.4.5(13)",
                     rho_h >= 0.002 - 1e-12, kind="seismic"),
                _row("Vertical bars: diameter (DCH)", "–", dv, f"8 to {dmax:g} (bwo / 8)", "mm", "EN 1998-1, 5.5.3.4.5(15)",
                     8.0 - 1e-9 <= dv <= dmax + 1e-9, kind="seismic"),
                _row("Horizontal bars: diameter (DCH)", "–", dh, f"8 to {dmax:g} (bwo / 8)", "mm", "EN 1998-1, 5.5.3.4.5(15)",
                     8.0 - 1e-9 <= dh <= dmax + 1e-9, kind="seismic"),
                _row("Vertical bars: spacing (DCH)", "x", sv, f"≤ {smv:g} (250 mm, 25 Ø)", "mm", "EN 1998-1, 5.5.3.4.5(15)",
                     sv <= smv + 1e-9, kind="seismic"),
                _row("Horizontal bars: spacing (DCH)", "z", sh, f"≤ {smh:g} (250 mm, 25 Ø)", "mm", "EN 1998-1, 5.5.3.4.5(15)",
                     sh <= smh + 1e-9, kind="seismic"),
                _row("Ties between the curtains (DCH)", "y", nt, "≥ 4 (cross-ties about 500 mm apart), 2 or more curtains",
                     "per m²", "EN 1998-1, 5.5.3.4.5(14)", tied and nt >= 4.0 - 1e-9, kind="seismic"),
            ]
    elif standard == "NTC":
        # Outside the dissipative zone NTC 2018 7.4.6.2.4 sends the wall to "the rules of Ch. 4", which have no wall
        # clause: EN 1992-1-1 9.6 then applies with the Italian National Annex (NTC 2018 Ch. 12; DM 31/07/2012, GU
        # 27/03/2013): As,vmin = 0.004 Ac (the recommended 0.002 Ac is the EN 1990 choice), the other values as
        # recommended. The rules of 7.4.6.2.4 itself (0.2 %, 300 mm, Ø ≤ t/10, ties) are those of the seismic design.
        hmin = max(0.25 * rho_v, 0.001)
        rows += [
            _row("Vertical bars: amount ρv", "z", pv, "≥ 0.4 (Italian NA to EC2)", "%",
                 "EN 1992-1-1, 9.6.2(1), Italian NA (NTC 2018, 7.4.6.2.4 and Ch. 12)", rho_v >= 0.004 - 1e-12),
            _row("Vertical bars: amount ρv", "z", pv, "≤ 4", "%", "EN 1992-1-1, 9.6.2(1) (NTC 2018, Ch. 12)",
                 rho_v <= 0.04 + 1e-12),
            _row("Vertical bars: spacing", "x", sv, f"≤ {min(3.0 * t, 400.0):g} (3 t, 400 mm)", "mm",
                 "EN 1992-1-1, 9.6.2(3) (NTC 2018, Ch. 12)", sv <= min(3.0 * t, 400.0) + 1e-9),
            _row("Horizontal bars: amount ρh", "x", ph, f"≥ {100.0 * hmin:.3f} (25 % of ρv, 0.1 %)", "%",
                 "EN 1992-1-1, 9.6.3(1) (NTC 2018, Ch. 12)", rho_h >= hmin - 1e-12),
            _row("Horizontal bars: spacing", "z", sh, "≤ 400", "mm", "EN 1992-1-1, 9.6.3(2) (NTC 2018, Ch. 12)",
                 sh <= 400.0 + 1e-9),
            _row("Bars at both faces", "y", n, "2 or more curtains", "", "EN 1992-1-1, 9.6.3(1); NTC 2018, 7.4.6.2.4",
                 n >= 2),
            _row("Cover of the outer bars (bond)", "y", co, dlim, "mm",
                 "EN 1992-1-1, 4.4.1.2(3) (NTC 2018, 4.1.6.1.3)", co >= do - 1e-9),
            _row("Horizontal bars: amount ρh (seismic)", "x", ph, "≥ 0.2", "%", "NTC 2018, 7.4.6.2.4",
                 rho_h >= 0.002 - 1e-12, kind="seismic"),
            _row("Vertical bars: spacing (seismic)", "x", sv, "≤ 300", "mm", "NTC 2018, 7.4.6.2.4", sv <= 300.0 + 1e-9,
                 kind="seismic"),
            _row("Horizontal bars: spacing (seismic)", "z", sh, "≤ 300", "mm", "NTC 2018, 7.4.6.2.4", sh <= 300.0 + 1e-9,
                 kind="seismic"),
            _row("Vertical bars: diameter (seismic)", "–", dv, f"≤ {t / 10.0:g} (t / 10)", "mm", "NTC 2018, 7.4.6.2.4",
                 dv <= t / 10.0 + 1e-9, kind="seismic"),
            _row("Horizontal bars: diameter (seismic)", "–", dh, f"≤ {t / 10.0:g} (t / 10)", "mm", "NTC 2018, 7.4.6.2.4",
                 dh <= t / 10.0 + 1e-9, kind="seismic"),
            _row("Ties between the curtains (seismic)", "y", nt, "≥ 9, 2 or more curtains", "per m²", "NTC 2018, 7.4.6.2.4",
                 tied and nt >= 9.0 - 1e-9, kind="seismic"),
        ]
        if rho_v > 0.02:
            rows.append(_row("Links across the thickness", "y", pv, "needed above 2 %", "%",
                             "EN 1992-1-1, 9.6.4(1) (NTC 2018, Ch. 12)", None, kind="note"))
        if hs > 0:
            rows.append(_row("Thickness of the web", "y", t, f"≥ {tmin:g} (150 mm, hs / 20)", "mm",
                             "NTC 2018, 7.4.6.1.4", t >= tmin - 1e-9, kind="seismic"))
    else:   # ACI 318-19
        small = dv <= 16.0 + 1e-9 and (fyk is None or fyk >= 420.0 - 1e-9)    # No. 5 bars and smaller, specified fy >= 420
        lmin = 0.0012 if small else 0.0015
        small_h = dh <= 16.0 + 1e-9 and (fyk is None or fyk >= 420.0 - 1e-9)
        tmin = 0.0020 if small_h else 0.0025
        smax = min(3.0 * t, 450.0)
        rows += [
            _row("Vertical bars: amount ρl", "z", pv, f"≥ {100 * lmin:g}", "%", "ACI 318-19, 11.6.1", rho_v >= lmin - 1e-12),
            _row("Horizontal bars: amount ρt", "x", ph, f"≥ {100 * tmin:g}", "%", "ACI 318-19, 11.6.1",
                 rho_h >= tmin - 1e-12),
            _row("Vertical bars: spacing", "x", sv, f"≤ {smax:g} (3 h, 450 mm)", "mm", "ACI 318-19, 11.7.2.1",
                 sv <= smax + 1e-9),
            _row("Horizontal bars: spacing", "z", sh, f"≤ {smax:g} (3 h, 450 mm)", "mm", "ACI 318-19, 11.7.3.1",
                 sh <= smax + 1e-9),
            _row("Two curtains in walls thicker than 250 mm", "y", n, "2 or more when h > 250 mm", "",
                 "ACI 318-19, 11.7.2.3", n >= 2 or t <= 250.0 + 1e-9),
            _row("Special walls: amount ρl", "z", pv, "≥ 0.25", "%", "ACI 318-19, 18.10.2.1", rho_v >= 0.0025 - 1e-12,
                 kind="seismic"),
            _row("Special walls: amount ρt", "x", ph, "≥ 0.25", "%", "ACI 318-19, 18.10.2.1", rho_h >= 0.0025 - 1e-12,
                 kind="seismic"),
            _row("Cover of the outer bars", "y", co, "≥ 19 (3/4 in, walls, No. 11 bars and smaller)", "mm",
                 "ACI 318-19, 20.5.1.3.1", co >= 19.0 - 1e-9),
        ]
        if rho_v > 0.01:             # 11.7.4.1: ties when Ast > 0.01 Ag or the vertical bars are needed in compression
            rows.append(_row("Ties around the vertical bars", "y", nt, "needed when ρl > 1 % (or the bars carry "
                             "compression)", "per m²", "ACI 318-19, 11.7.4.1", None, kind="note"))
        for w in walls or []:
            hl = float(w["hw_m"]) / float(w["lw_m"])
            rows.append(_row("Special walls: two curtains when hw/lw ≥ 2", "y", n, f"hw/lw = {hl:.2f}", "",
                             "ACI 318-19, 18.10.2.2", n >= 2 or hl < 2.0, kind="seismic", wall=w["name"]))
    if not seismic:                 # no seismic analysis in the run: the rules of the seismic design are information
        for row in rows:
            if row["Kind"] == "seismic":
                row["Result"] = "note"
                row["Limit"] = f"{row['Limit']} (seismic design; no seismic analysis in this run)"
    return rows


# ----------------------------------------------------------------------------- shear resistance of a panel
def shear_resistance(r, t_mm, lw_m, hw_m, standard, fck, fyk, gamma_c=1.5, gamma_s=1.15, alpha_cc=0.85,
                     critical=False, ductility=None):
    """In-plane shear resistance of a panel [kN] with its parts, as a dict: VRd (ULS combinations), VRd_seis (seismic
    combinations), VRd_s (bars), VRd_max (concrete struts), cot_theta, the formula and the clause.

    lw_m: length of the panel (the bay, between the column axes); hw_m: height of its wall (ACI alpha_c);
    critical: the panel is in the critical (dissipative) region at the base of its wall (NTC 2018: VRcd x 0.4; with
    ductility "DCH", EN 1998-1 5.5.3.4.2(1): VRd,max x 0.4 too).
    The lever arm is z = 0.8 lw for all the codes (EN 1998-1 5.5.3.4.2, NTC 2018 7.4.4.5.1); the shear resistance
    of the concrete without bars (VRd,c) is not added (EN 1992-1-1 6.2.3)."""
    t = float(t_mm) / 1000.0
    lw = float(lw_m)
    n = curtains(r)
    Ash = n * bar_area(r["horizontal_bar_mm"]) * 1e-6          # m2 in one row of horizontal bars
    sh = float(r["horizontal_spacing_mm"]) / 1000.0
    rho_h = Ash / (sh * t)
    if standard == "ACI":
        fc = float(fck)
        fy = min(float(fyk), 420.0)                              # 20.2.2.4: fyt for shear at most 420 MPa
        sq = min(math.sqrt(fc), 8.3)                             # 22.5.3.1: sqrt(f'c) at most 8.3 MPa
        Acv = t * lw
        a_c = aci_alpha_c(float(hw_m) / lw)
        Vc = a_c * sq * Acv * 1000.0
        Vs = rho_h * fy * Acv * 1000.0
        Vmax = 0.66 * sq * Acv * 1000.0
        phi = 0.75
        Vd = phi * min(Vc + Vs, Vmax)
        return {"VRd": Vd, "VRd_seis": Vd, "VRd_s": phi * (Vc + Vs), "VRd_max": phi * Vmax, "cot_theta": None,
                "phi": phi, "alpha_c": a_c, "Vc": Vc, "Vs": Vs, "critical": bool(critical),
                "formula": f"φ Vn = 0.75 · min[(αc √f'c + ρt fy) Acv, 0.66 √f'c Acv], αc = {a_c:.3f}",
                "clause": "ACI 318-19, 11.5.4.2, 11.5.4.3, 21.2.1"}
    fcd = float(alpha_cc) * float(fck) / float(gamma_c)
    fyd = float(fyk) / float(gamma_s)
    z = 0.8 * lw
    if standard == "NTC":                                        # nu = 0.5; z = 0.8 lw
        w = (Ash / sh) * fyd / (t * 0.5 * fcd)
        cot = 1.0 if w >= 0.5 else min(2.5, max(1.0, math.sqrt(1.0 / w - 1.0)))   # best angle, 1 <= cot <= 2.5 (ULS)
        Vs = z * (Ash / sh) * fyd * cot * 1000.0
        Vmax = z * t * 0.5 * fcd * cot / (1.0 + cot ** 2) * 1000.0
        Vs45 = z * (Ash / sh) * fyd * 1000.0                     # seismic: 45 degrees (7.4.4.5.1)
        Vmax45 = z * t * 0.5 * fcd / 2.0 * 1000.0                # = 0.2 fcd t lw
        Vmax_s = 0.4 * Vmax45 if critical else Vmax45            # dissipative zone: x 0.4 (7.4.4.5.1)
        return {"VRd": min(Vs, Vmax), "VRd_seis": min(Vs45, Vmax_s), "VRd_s": Vs, "VRd_max": Vmax,
                "VRd_max_seis": Vmax_s, "cot_theta": cot, "z_m": z, "critical": bool(critical),
                "formula": f"VRd = min(VRsd, VRcd); VRsd = z (Asw/s) fyd cotθ, VRcd = z t ν fcd cotθ / (1 + cot²θ), "
                           f"ν = 0.5, z = 0.8 lw; ULS cotθ = {cot:.2f} (best in 1-2.5); seismic cotθ = 1, "
                           f"VRcd = 0.2 fcd t lw, × 0.4 in the dissipative zone",
                "clause": "NTC 2018, 4.1.2.3.5.2 and 7.4.4.5.1"}
    nu1 = 0.6 * (1.0 - float(fck) / 250.0)
    w = (Ash / sh) * fyd / (t * nu1 * fcd)                       # mechanical ratio of the horizontal bars
    cot = 1.0 if w >= 0.5 else min(2.5, max(1.0, math.sqrt(1.0 / w - 1.0)))   # best strut angle, 1 <= cot <= 2.5
    Vs = (Ash / sh) * z * fyd * cot * 1000.0
    Vmax = t * z * nu1 * fcd / (cot + 1.0 / cot) * 1000.0
    Vs45 = (Ash / sh) * z * fyd * 1000.0                         # seismic: struts at 45 degrees (on the safe side)
    Vmax45 = t * z * nu1 * fcd / 2.0 * 1000.0
    if critical and str(ductility or "").upper() == "DCH":       # EN 1998-1 5.5.3.4.2(1): 40 % in the critical region
        Vmax45 *= 0.4
    return {"VRd": min(Vs, Vmax), "VRd_seis": min(Vs45, Vmax45), "VRd_s": Vs, "VRd_max": Vmax, "VRd_max_seis": Vmax45,
            "cot_theta": cot, "z_m": z, "nu1": nu1, "critical": bool(critical),
            "formula": f"VRd = min(VRd,s, VRd,max); VRd,s = (Asw/s) z fyd cotθ, VRd,max = t z ν1 fcd / (cotθ + tanθ), "
                       f"z = 0.8 lw; ULS cotθ = {cot:.2f} (best in 1-2.5), seismic cotθ = 1 (45°, as the web of walls "
                       f"in EN 1998-1 5.5.3.4.2)",
            "clause": "EN 1992-1-1, 6.2.3(2), (3) and (4); EN 1998-1, 5.4.3.4.1"}


def critical_height(lw_m, hw_m, hs_m, storeys):
    """Height of the critical (dissipative) region at the base of a wall: max(lw, hw/6), at most 2 lw and at most
    hs (6 storeys or fewer) or 2 hs (7 or more): EN 1998-1 5.4.3.4.2(1), NTC 2018 7.4.4.5.1 [7.4.13]."""
    h = max(float(lw_m), float(hw_m) / 6.0)
    return min(h, 2.0 * float(lw_m), (1.0 if int(storeys) <= 6 else 2.0) * float(hs_m))


def seismic_shear_factor(standard, seismic_code, hw_lw=None, storeys=None, ductility=None, q=None):
    """Factor on the shear of a panel in the seismic combinations, with its clause. ARCOPY does not compute the
    flexural resistance MRd of the walls, so where the factor depends on it the bound on the safe side is taken.

    EN 1998-3 (existing building): 1.0, the shear from the analysis.
    EN 1998-1: DCM 1.5 (5.4.2.4(7)); DCH epsilon = q, the upper bound of 5.5.2.4.1(7) (1.5 <= epsilon <= q).
    NTC 2018 7.4.4.5.1 [7.4.14]: 1.5 <= epsilon <= q in CD"A" and in CD"B": q, the upper bound, in both.
    ACI 318-19 18.10.3.1: Omega_v omega_v with Omega_v = 1.5 when hw/lw > 1.5: the least value of max(Mpr/Mu, 1.5),
    since Mpr is not computed; the factor clause says so."""
    if str(seismic_code or "").upper() == "EN1998-3":
        return 1.0, "EN 1998-3: the shear of the analysis (existing building)"
    high = str(ductility or "").upper() == "DCH"
    qq = max(1.5, float(q)) if q else 1.5
    if standard == "NTC":
        return qq, (f"NTC 2018, 7.4.4.5.1 [7.4.14], CD\"{'A' if high else 'B'}\": 1.5 ≤ ε ≤ q, taken = q "
                    "(MRd of the walls is not computed)")
    if standard == "ACI":
        hl = float(hw_lw or 0.0)
        om = 1.0 if hl <= 1.5 else 1.5
        ns = int(storeys or 1)
        w = 1.0 if hl < 2.0 else (0.9 + ns / 10.0 if ns <= 6 else min(1.3 + ns / 30.0, 1.8))
        return om * w, ("ACI 318-19, 18.10.3.1 (Ωv ωv" + (", Ωv = 1.5: the least value of max(Mpr/Mu, 1.5), Mpr not computed"
                                                         if om > 1.0 else "") + ")")
    if high:
        return qq, "EN 1998-1, 5.5.2.4.1(7), DCH: ε ≤ q, taken = q (MRd of the walls is not computed)"
    return 1.5, "EN 1998-1, 5.4.2.4(7) (DCM)"


# ----------------------------------------------------------------------------- the concrete and the bars of a panel
def _spread(a, z, s):
    """Bars from a to z, evenly, at most s apart (the fewest that keep the spacing)."""
    L = z - a
    if not L > 1e-9 or not s > 0:
        return [(a + z) / 2.0]
    n = int(math.ceil(L / s - 1e-9)) + 1
    return [a + i * L / (n - 1) for i in range(n)]


def wall_quantities(r, lc_m, hc_m, t_mm, density=2500.0):
    """The concrete of one panel and its bars counted one by one (the page: web/engine.js wallQuantities).

    lc_m, hc_m: the concrete of the panel [m], between the faces of the columns and from the floor up to the beam
    above; t_mm: its thickness. Curtains n: from the front face, cover, horizontal bar, vertical bar, then for each
    other curtain a gap, its horizontal bar (in front) and its vertical bar, and at the back the horizontal bar and the
    cover; the gaps share the thickness left over equally (one curtain: in the middle); along x
    from cover + half the bar at each end, at most the spacing apart. The horizontal bars: straight, no hooks, the whole
    length lc (they run into the columns), one per curtain at each level, the outer ones outside the vertical bars, at
    most the spacing apart up z from cover + half the bar. The ties: across the thickness, at a vertical bar and a
    level of horizontal bars, every k-th bar and every j-th level so that they are at most 1/sqrt(ties per m²) apart
    (at least the number asked); each along its centre line around the front and the back vertical bars (their
    distance + a vertical bar + a tie bar) plus two hooks of 10 diameters. Lengths inside the panel: laps and anchorage into the beams and columns are not counted."""
    t, c = float(t_mm) / 1000.0, float(r.get("cover_mm") or 30.0) / 1000.0
    dv, sv = float(r["vertical_bar_mm"]) / 1000.0, float(r["vertical_spacing_mm"]) / 1000.0
    dh, sh = float(r["horizontal_bar_mm"]) / 1000.0, float(r["horizontal_spacing_mm"]) / 1000.0
    n = curtains(r)
    nt, dt_mm = ties(r)
    dt = dt_mm / 1000.0
    lc, hc = float(lc_m), float(hc_m)
    area = lambda d: math.pi * d * d / 4.0
    xs = _spread(c + dv / 2.0, lc - c - dv / 2.0, sv)
    zs = _spread(c + dh / 2.0, hc - c - dh / 2.0, sh)
    if n == 1:
        ys = [t / 2.0 + dh / 2.0]
        yh = [t / 2.0 - dv / 2.0]
    else:                    # from the front: H V, (gap H V) for each inner curtain, gap V H; the gaps share the spare
        g = (t - 2.0 * c - n * (dh + dv)) / (n - 1)      # thickness (the fit check asks it to be 0 or more)
        ys = [c + dh + dv / 2.0 + k * (dv + dh + g) for k in range(n - 1)] + [t - c - dh - dv / 2.0]
        yh = [c + dh / 2.0] + [y - (dv + dh) / 2.0 for y in ys[1:-1]] + [t - c - dh / 2.0]
    nv = n * len(xs)
    Vv = nv * area(dv) * hc
    nh = n * len(zs)
    Vh = nh * area(dh) * lc
    tx, tz, Lt = [], [], 0.0
    if n >= 2 and nt > 0:
        a = 1.0 / math.sqrt(nt)
        ax = (xs[1] - xs[0]) if len(xs) > 1 else a
        az = (zs[1] - zs[0]) if len(zs) > 1 else a
        kx = max(1, int(math.floor(a / ax + 1e-9)))
        kz = max(1, int(math.floor(a / az + 1e-9)))
        tx, tz = xs[::kx], zs[::kz]
        Lt = (ys[-1] - ys[0]) + dv + dt + 2.0 * TIE_HOOK_BARS * dt     # its centre line around the outer bars
    nties = len(tx) * len(tz)
    Vt = nties * area(dt) * Lt
    Vc = lc * hc * t
    rho_c = float(density) if density else 2500.0
    Vs = Vv + Vh + Vt
    return {"lc": lc, "hc": hc, "t": t, "curtains": n, "Vc": Vc, "density": rho_c, "concrete_kg": rho_c * Vc,
            "xs": xs, "zs": zs, "ys": ys, "yh": yh,
            "vertical": {"count": nv, "per_row": len(xs), "d_mm": dv * 1000.0, "length": hc, "total": nv * hc,
                         "volume": Vv, "kg": STEEL_DENSITY * Vv,
                         "spacing_mm": (xs[1] - xs[0]) * 1000.0 if len(xs) > 1 else None},
            "horizontal": {"count": nh, "levels": len(zs), "d_mm": dh * 1000.0, "length": lc, "total": nh * lc,
                           "volume": Vh, "kg": STEEL_DENSITY * Vh,
                           "spacing_mm": (zs[1] - zs[0]) * 1000.0 if len(zs) > 1 else None},
            "ties": {"count": nties, "tx": tx, "tz": tz, "d_mm": dt_mm, "length": Lt, "total": nties * Lt,
                     "volume": Vt, "kg": STEEL_DENSITY * Vt, "asked_per_m2": nt if n >= 2 else 0.0,
                     "per_m2": nties / (lc * hc) if lc * hc > 0 else 0.0},
            "steel_volume": Vs, "steel_kg": STEEL_DENSITY * Vs, "kg_per_m3": STEEL_DENSITY * Vs / Vc if Vc > 0 else 0.0,
            "pct": 100.0 * Vs / Vc if Vc > 0 else 0.0}


def column_depth_fn(geom, elements, column_sec, beam_sec):
    """depth(storey, line) [m]: depth in the plane of the frame of the column of a storey on a column line (1 = left),
    from its existing section: the concrete of a panel is between the faces of its two columns."""
    from framekit.frame_sections import existing_section
    nfp = geom.num_bays + 1

    def depth(storey, line):
        eid = (int(storey) - 1) * nfp + int(line)
        try:
            return float(existing_section(eid, elements[eid][2], column_sec, beam_sec).h_mm) / 1000.0
        except Exception:
            return 0.0
    return depth


def quantity_table(walls, geom, r, t_mm, beam_depth_m=None, column_depth_m=None, density=2500.0):
    """The sheet Quantities: for each panel its concrete (between the faces of the columns, from the floor up to the
    beam above) and its bars, ties and steel against the concrete (wall_quantities); the last row, "All panels", the
    sums and the steel against the concrete of all of them."""
    rows, tot = [], {"Vc": 0.0, "ckg": 0.0, "nv": 0, "lv": 0.0, "kv": 0.0, "nh": 0, "lh": 0.0, "kh": 0.0, "nt": 0, "lt": 0.0,
                     "kt": 0.0, "area": 0.0, "Vs": 0.0, "ks": 0.0}
    for p in wall_stacks(walls, geom, beam_depth_m):
        s, b = p["storey"], p["bay"]
        cl = float(column_depth_m(s, b)) if column_depth_m else 0.0
        cr = float(column_depth_m(s, b + 1)) if column_depth_m else 0.0
        lc = max(0.2, p["lw_m"] - (cl + cr) / 2.0)
        hc = max(0.2, p["hc_m"])
        q = wall_quantities(r, lc, hc, t_mm, density)
        V, H, T = q["vertical"], q["horizontal"], q["ties"]
        for k, v in (("Vc", q["Vc"]), ("ckg", q["concrete_kg"]), ("nv", V["count"]), ("lv", V["total"]), ("kv", V["kg"]),
                     ("nh", H["count"]), ("lh", H["total"]), ("kh", H["kg"]), ("nt", T["count"]), ("lt", T["total"]),
                     ("kt", T["kg"]), ("area", lc * hc), ("Vs", q["steel_volume"]), ("ks", q["steel_kg"])):
            tot[k] += v
        rows.append({"Panel": p["panel"], "lc (m)": round(lc, 4), "hc (m)": round(hc, 4), "t (mm)": float(t_mm),
                     "Concrete (m3)": round(q["Vc"], 4), "Concrete (kg)": round(q["concrete_kg"], 1),
                     "Vertical bars": V["count"], "Vertical bars (m)": round(V["total"], 3),
                     "Vertical bars (kg)": round(V["kg"], 2),
                     "Horizontal bars": H["count"], "Horizontal bars (m)": round(H["total"], 3),
                     "Horizontal bars (kg)": round(H["kg"], 2),
                     "Ties": T["count"], "Ties per m2": round(T["per_m2"], 3), "Ties (m)": round(T["total"], 3),
                     "Ties (kg)": round(T["kg"], 2),
                     "Steel (kg)": round(q["steel_kg"], 2), "Steel per concrete (kg/m3)": round(q["kg_per_m3"], 2),
                     "Steel (% of the volume)": round(q["pct"], 4)})
    if rows:
        rows.append({"Panel": "All panels", "lc (m)": None, "hc (m)": None, "t (mm)": float(t_mm),
                     "Concrete (m3)": round(tot["Vc"], 4), "Concrete (kg)": round(tot["ckg"], 1),
                     "Vertical bars": tot["nv"], "Vertical bars (m)": round(tot["lv"], 3), "Vertical bars (kg)": round(tot["kv"], 2),
                     "Horizontal bars": tot["nh"], "Horizontal bars (m)": round(tot["lh"], 3),
                     "Horizontal bars (kg)": round(tot["kh"], 2),
                     "Ties": tot["nt"], "Ties per m2": round(tot["nt"] / tot["area"], 3) if tot["area"] > 0 else 0.0,
                     "Ties (m)": round(tot["lt"], 3), "Ties (kg)": round(tot["kt"], 2), "Steel (kg)": round(tot["ks"], 2),
                     "Steel per concrete (kg/m3)": round(tot["ks"] / tot["Vc"], 2) if tot["Vc"] > 0 else 0.0,
                     "Steel (% of the volume)": round(100.0 * tot["Vs"] / tot["Vc"], 4) if tot["Vc"] > 0 else 0.0})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- the panels and their forces
def beam_depth_fn(geom, elements, column_sec, beam_sec):
    """depth(storey, bay) [m]: depth of the beam on top of a panel (its existing section), for the clear height."""
    from framekit.frame_sections import existing_section
    ncol = geom.num_floors * (geom.num_bays + 1)

    def depth(storey, bay):
        eid = ncol + (int(storey) - 1) * geom.num_bays + int(bay)
        try:
            return float(existing_section(eid, elements[eid][2], column_sec, beam_sec).h_mm) / 1000.0
        except Exception:
            return 0.0
    return depth


def wall_stacks(walls, geom, beam_depth_m=None):
    """Each panel with its wall: [{"panel", "storey", "bay", "lw_m", "h_m", "hw_m", "hs_m", "hcr_m", "critical",
    "wall"}], where the wall is the stack of panels of the same bay on consecutive storeys (hw its height, hs its
    largest clear storey height, hcr its critical region, critical: the panel starts inside it). The clear height of a
    storey is its height less the depth of the beam on top of the panel (beam_depth_m(storey, bay) [m], or 0)."""
    by_bay = {}
    for w in walls or []:
        by_bay.setdefault(int(w.bay_left), set()).add(int(w.floor_top))
    out = []
    for w in walls or []:
        bay, s = int(w.bay_left), int(w.floor_top)
        st = by_bay[bay]
        lo = s
        while lo - 1 in st:
            lo -= 1
        hi = s
        while hi + 1 in st:
            hi += 1
        hw = sum(float(geom.storey_height(k)) for k in range(lo, hi + 1))
        lw = float(geom.bay_lengths[bay - 1])
        clear = lambda k: float(geom.storey_height(k)) - (float(beam_depth_m(k, bay)) if beam_depth_m else 0.0)
        hcr = critical_height(lw, hw, clear(lo), geom.num_floors)
        above = sum(float(geom.storey_height(k)) for k in range(lo, s))       # bottom of the panel above the wall base
        out.append({"panel": f"storey {s}, bay {bay}", "storey": s, "bay": bay,
                    "lw_m": lw, "h_m": float(geom.storey_height(s)), "hw_m": hw,
                    "hs_m": max(clear(k) for k in range(lo, hi + 1)), "hc_m": clear(s),
                    "hcr_m": hcr, "critical": above < hcr - 1e-9,
                    "wall": f"bay {bay}, storeys {lo}-{hi}" if hi > lo else f"bay {bay}, storey {lo}"})
    return out


def brace_ids(elements, walls):
    """The two brace elements of each panel, as opensees_model.ops_build_model numbers them."""
    base = max(elements.keys()) + 1
    return [(base + 2 * i, base + 2 * i + 1) for i in range(len(walls or []))]


def panel_forces(walls, elements, nodes, geom):
    """Shear V and axial force N [kN] of each panel after an analysis (OpenSees domain as it is).

    V: horizontal part of the forces of the two braces, the storey shear that the panel carries (positive when the
    top of the panel moves to the right: the brace from bottom-left to top-right, the first of the two, is then in
    tension); N: vertical part (positive: tension)."""
    import openseespy.opensees as ops
    from framekit.geometry import node_id_at
    out = []
    for w, (ea, eb) in zip(walls or [], brace_ids(elements, walls)):
        n1 = node_id_at(geom, w.floor_bot, w.bay_left - 1)
        n2 = node_id_at(geom, w.floor_bot, w.bay_right - 1)
        n4 = node_id_at(geom, w.floor_top, w.bay_left - 1)
        L = abs(nodes[n2][0] - nodes[n1][0])
        H = abs(nodes[n4][1] - nodes[n1][1])
        d = math.hypot(L, H)
        c, s = L / d, H / d
        Na = float(ops.basicForce(ea)[0]) / 1000.0           # N -> kN, tension positive
        Nb = float(ops.basicForce(eb)[0]) / 1000.0
        out.append({"V_kN": (Na - Nb) * c, "N_kN": (Na + Nb) * s})
    return out


# ----------------------------------------------------------------------------- the tables
def wall_check_tables(walls, geom, r, t_mm, standard, mats, forces, seismic_names=(), seismic_code=None,
                      beam_depth_m=None, ductility=None, q=None):
    """(bars, panels, shear) as DataFrames.

    mats: {"fck", "fyk", "gamma_c", "gamma_s", "alpha_cc", "concrete", "steel"} (strengths as used in the checks);
    forces: {combination: [panel_forces rows, in the order of walls]}; seismic_names: the seismic combinations;
    beam_depth_m: see wall_stacks."""
    stacks = wall_stacks(walls, geom, beam_depth_m)
    wall_list, seen = [], set()
    for p in stacks:
        if p["wall"] not in seen:
            seen.add(p["wall"])
            wall_list.append({"name": p["wall"], "lw_m": p["lw_m"], "hw_m": p["hw_m"], "hs_m": p["hs_m"]})
    bars = detailing_checks(r, t_mm, standard, wall_list, fyk=mats.get("fyk_spec", mats.get("fyk")),
                            seismic=bool(seismic_names), ductility=ductility)
    prow, srow = [], []
    rho_v, rho_h = ratios(r, t_mm)
    for i, p in enumerate(stacks):
        cap = shear_resistance(r, t_mm, p["lw_m"], p["hw_m"], standard, mats["fck"], mats["fyk"],
                               mats.get("gamma_c", 1.5), mats.get("gamma_s", 1.15), mats.get("alpha_cc", 0.85),
                               critical=p["critical"], ductility=ductility)
        worst, worst_c, vu = None, "", 0.0
        for cname, rows in forces.items():
            if i >= len(rows):
                continue
            seis = cname in seismic_names
            f, why = (seismic_shear_factor(standard, seismic_code, p["hw_m"] / p["lw_m"], geom.num_floors, ductility, q)
                      if seis else (1.0, ""))
            V = abs(rows[i]["V_kN"])
            VEd = f * V
            VRd = cap["VRd_seis"] if seis else cap["VRd"]
            eta = VEd / VRd if VRd > 0 else float("inf")
            vu = max(vu, VEd)
            srow.append({"Panel": p["panel"], "Combination": cname, "Seismic": "yes" if seis else "no",
                         "V analysis (kN)": round(V, 3), "Factor": f, "Factor clause": why,
                         "VEd (kN)": round(VEd, 3), "N (kN)": round(rows[i]["N_kN"], 3),
                         "VRd (kN)": round(VRd, 3), "Utilization": round(eta, 4),
                         "Result": "OK" if eta <= 1.0 + 1e-9 else "NOT OK"})
            if worst is None or eta > worst:
                worst, worst_c = eta, cname
        if standard == "ACI" and forces:          # rules that depend on the shear Vu of the panel
            sq = min(math.sqrt(float(mats["fck"])), 8.3)
            Acv = float(t_mm) / 1000.0 * p["lw_m"]
            lim = 0.5 * 0.75 * cap["alpha_c"] * sq * Acv * 1000.0
            if vu > lim:
                rl = max(0.0025, 0.0025 + 0.5 * (2.5 - p["hw_m"] / p["lw_m"]) * (rho_h - 0.0025))
                bars.append(_row("Larger shear: amount ρt", "x", round(100 * rho_h, 3), "≥ 0.25", "%",
                                 "ACI 318-19, 11.6.2", rho_h >= 0.0025 - 1e-12, wall=p["panel"]))
                bars.append(_row("Larger shear: amount ρl", "z", round(100 * rho_v, 3), f"≥ {100 * rl:.3f}", "%",
                                 "ACI 318-19, 11.6.2", rho_v >= min(rl, max(rho_h, 0.0025)) - 1e-12, wall=p["panel"]))
                sv, sh = float(r["vertical_spacing_mm"]), float(r["horizontal_spacing_mm"])
                bars.append(_row("Larger shear: spacing of the vertical bars", "x", sv,
                                 f"≤ {1000 * p['lw_m'] / 3:.0f} (lw / 3)", "mm", "ACI 318-19, 11.7.2.1",
                                 sv <= 1000 * p["lw_m"] / 3 + 1e-9, wall=p["panel"]))
                bars.append(_row("Larger shear: spacing of the horizontal bars", "z", sh,
                                 f"≤ {1000 * p['lw_m'] / 5:.0f} (lw / 5)", "mm", "ACI 318-19, 11.7.3.1",
                                 sh <= 1000 * p["lw_m"] / 5 + 1e-9, wall=p["panel"]))
            v2 = 0.17 * sq * Acv * 1000.0
            if vu > v2:
                n = curtains(r)
                row = _row("Special walls: two curtains when Vu > 0.17 √f'c Acv", "y", n,
                           f"Vu = {vu:.0f} > {v2:.0f} kN", "", "ACI 318-19, 18.10.2.2", n >= 2,
                           kind="seismic", wall=p["panel"])
                if not seismic_names:          # no seismic analysis: a rule of the seismic design is information
                    row["Result"] = "note"
                    row["Limit"] += " (seismic design; no seismic analysis in this run)"
                bars.append(row)
        prow.append({"Panel": p["panel"], "Storey": p["storey"], "Bay": p["bay"], "Wall": p["wall"],
                     "lw (m)": p["lw_m"], "h (m)": p["h_m"], "hw (m)": round(p["hw_m"], 3),
                     "Critical region": "yes" if p["critical"] else "no", "t (mm)": float(t_mm),
                     "VRd,s (kN)": round(cap["VRd_s"], 3), "VRd,max (kN)": round(cap["VRd_max"], 3),
                     "VRd (kN)": round(cap["VRd"], 3), "VRd seismic (kN)": round(cap["VRd_seis"], 3),
                     "Largest utilization": round(worst, 4) if worst is not None else None,
                     "Combination": worst_c or None,
                     "Result": ("OK" if worst <= 1.0 + 1e-9 else "NOT OK") if worst is not None else "no combination",
                     "Formula": cap["formula"], "Clause": cap["clause"]})
    return pd.DataFrame(bars), pd.DataFrame(prow), pd.DataFrame(srow)


def info_rows(r, t_mm, standard, mats, seismic_code=None, ductility=None, q=None):
    rho_v, rho_h = ratios(r, t_mm)
    st = (f" ({mats['steel']})" if mats.get("steel") else "")
    extra = []                                  # EN 1998-1: the class decides the DCH rows and the factor on the shear
    if ductility:
        extra.append({"Item": "Ductility class", "Value": str(ductility), "Note": "EN 1998-1 (Analysis, response spectrum)"})
        if q:
            extra.append({"Item": "Behaviour factor q", "Value": float(q), "Note": "the factor on the shear where it is taken = q"})
    return pd.DataFrame([
        {"Item": "Rules", "Value": STANDARD_NAME[standard], "Note": "from the code of the load combinations (Design data)"},
        {"Item": "Thickness t (mm)", "Value": float(t_mm), "Note": ""},
        {"Item": "Vertical bars", "Value": f"Ø{r['vertical_bar_mm']:g} / {r['vertical_spacing_mm']:g} mm",
         "Note": "spacing along the wall (x)"},
        {"Item": "Horizontal bars", "Value": f"Ø{r['horizontal_bar_mm']:g} / {r['horizontal_spacing_mm']:g} mm",
         "Note": "spacing up the wall (z)"},
        {"Item": "Curtains", "Value": curtains(r), "Note": "meshes across the thickness"},
        {"Item": "Cover (mm)", "Value": float(r.get("cover_mm") or 30.0), "Note": "of the horizontal bars (outer)"},
        {"Item": "Ties", "Value": f"{ties(r)[0]:g} per m², Ø{ties(r)[1]:g}" if curtains(r) >= 2 else "none (one curtain)",
         "Note": "across the thickness, linking the vertical bars of the curtains"},
        {"Item": "ρv (%)", "Value": round(100 * rho_v, 4), "Note": "all curtains"},
        {"Item": "ρh (%)", "Value": round(100 * rho_h, 4), "Note": "all curtains"},
        {"Item": "Concrete", "Value": mats.get("concrete") or "", "Note": f"fck used {mats['fck']:g} MPa"},
        {"Item": "Steel", "Value": mats.get("steel") or "", "Note": f"fyk used {mats['fyk']:g} MPa{st and ''}"},
        {"Item": "Seismic code", "Value": seismic_code or "", "Note": ""},
    ] + extra)


def export_wall_checks(bars, panels, shear, info, filename="wall_checks.xlsx", quantities=None):
    """wall_checks.xlsx: sheets Bars, Panels, Shear, Quantities (when given) and Data; OK green, NOT OK red."""
    try:
        from openpyxl.styles import Font, PatternFill
        sheets = [("Bars", bars), ("Panels", panels), ("Shear", shear)]
        if quantities is not None:
            sheets.append(("Quantities", quantities))
        sheets.append(("Data", info))
        with pd.ExcelWriter(filename, engine="openpyxl") as xw:
            for name, df in sheets:
                df.to_excel(xw, sheet_name=name, index=False)
                ws = xw.sheets[name]
                for cell in ws[1]:
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill(fill_type="solid", start_color="D9D9D9", end_color="D9D9D9")
                if "Result" in df.columns:
                    col = list(df.columns).index("Result") + 1
                    for i in range(2, ws.max_row + 1):
                        v = ws.cell(row=i, column=col).value
                        color = {"OK": "C6EFCE", "NOT OK": "F4CCCC"}.get(v)
                        if color:
                            ws.cell(row=i, column=col).fill = PatternFill(fill_type="solid", start_color=color,
                                                                          end_color=color)
                for j, c in enumerate(df.columns, 1):
                    width = max([len(str(c))] + [len(str(v)) for v in df[c].tolist()[:200]])
                    ws.column_dimensions[ws.cell(row=1, column=j).column_letter].width = min(max(10, width + 2), 70)
        print(f"✔ Wall checks exported: {filename}")
    except Exception as exc:
        print(f"⚠ Could not export {filename}: {exc}")


def print_wall_checks(bars, panels, standard):
    print(f"\n=== EXISTING WALLS: BARS ({STANDARD_NAME[standard]}) ===")
    print(bars[["Check", "Direction", "Value", "Limit", "Unit", "Clause", "Result"]].to_string(index=False))
    if not panels.empty:
        print("\n=== EXISTING WALLS: IN-PLANE SHEAR OF EACH PANEL ===")
        cols = [c for c in ("Panel", "lw (m)", "Critical region", "VRd (kN)", "VRd seismic (kN)", "Largest utilization",
                            "Combination", "Result") if c in panels.columns]
        print(panels[cols].to_string(index=False))


# ----------------------------------------------------------------------------- the step of main.py
def wall_materials(fm, rebar):
    """Strengths of the walls as used in the checks: their concrete (existing_walls.concrete, else the default) and
    their steel (existing_walls.steel, else the default); existing materials divided by the confidence factor with
    EN 1998-3, as for the members (frame_materials.design_basis_strengths). fck or fyk None: not given."""
    from framekit.frame_materials import design_basis_strengths
    c = fm["concrete"][fm.get("walls") or fm["default_concrete"]]
    s = fm["steel"][(rebar or {}).get("steel") or fm["default_steel"]]
    fck = fyk = None
    if c.fck is not None and s.fyk is not None:
        fck, fyk = design_basis_strengths(c, s)
    elif s.fyk is not None:                                  # the bars can still be checked (ACI: fy of the bars)
        import dataclasses
        fyk = design_basis_strengths(dataclasses.replace(c, fck=0.0), s)[1]
    return {"fck": fck, "fyk": fyk, "fyk_spec": None if s.fyk is None else float(s.fyk), "gamma_c": float(c.gamma_c),
            "gamma_s": float(s.gamma_s), "alpha_cc": float(c.alpha_cc), "concrete": c.name, "steel": s.name,
            "density": float(c.density)}


def run_wall_checks(walls, geom, rebar, tw_mm, combination_code, mats, forces, seismic_names=(), seismic_code=None,
                    filename="wall_checks.xlsx", beam_depth_m=None, ductility=None, q=None, column_depth_m=None):
    """Checks of the existing walls, printed and written to wall_checks.xlsx. Returns {"bars", "panels", "shear",
    "quantities", "data", "standard"} (DataFrames), or None without walls or bars."""
    if not walls or not rebar:
        return None
    standard = standard_for(combination_code)
    if mats.get("fck") is None or mats.get("fyk") is None:
        print("⚠ Existing walls: the strength of their concrete or steel is not given: only their bars are checked.")
        wl = {p["wall"]: {"name": p["wall"], "lw_m": p["lw_m"], "hw_m": p["hw_m"], "hs_m": p["hs_m"]}
              for p in wall_stacks(walls, geom, beam_depth_m)}
        bars = pd.DataFrame(detailing_checks(rebar, tw_mm, standard, list(wl.values()),
                                             fyk=mats.get("fyk_spec", mats.get("fyk")), seismic=bool(seismic_names),
                                             ductility=ductility))
        panels = pd.DataFrame([{"Panel": p["panel"], "Storey": p["storey"], "Bay": p["bay"], "Wall": p["wall"],
                                "lw (m)": p["lw_m"], "h (m)": p["h_m"], "hw (m)": round(p["hw_m"], 3),
                                "Result": "no strength"} for p in wall_stacks(walls, geom, beam_depth_m)])
        shear = pd.DataFrame(columns=["Panel", "Combination", "VEd (kN)", "VRd (kN)", "Utilization", "Result"])
        m2 = dict(mats, fck=mats.get("fck") or 0.0, fyk=mats.get("fyk") or 0.0)
    else:
        bars, panels, shear = wall_check_tables(walls, geom, rebar, tw_mm, standard, mats, forces,
                                                seismic_names=seismic_names, seismic_code=seismic_code,
                                                beam_depth_m=beam_depth_m, ductility=ductility, q=q)
        m2 = mats
    info = info_rows(rebar, tw_mm, standard, m2, seismic_code, ductility, q)
    qty = quantity_table(walls, geom, rebar, tw_mm, beam_depth_m, column_depth_m, mats.get("density") or 2500.0)
    print_wall_checks(bars, panels if "VRd (kN)" in panels.columns else pd.DataFrame(), standard)
    bad = int((bars["Result"] == "NOT OK").sum())
    worst = panels["Largest utilization"].max() if "Largest utilization" in panels.columns and len(panels) else None
    print(f"Existing walls: {bad} bar rule{'s' if bad != 1 else ''} not met"
          + (f"; largest shear utilization {worst:.3f}" if worst is not None and worst == worst else ""))
    if len(qty):
        a = qty.iloc[-1]                                        # the row All panels
        print(f"Existing walls: steel {a['Steel (kg)']:.1f} kg in {a['Concrete (m3)']:.3f} m³ of concrete "
              f"({a['Steel per concrete (kg/m3)']:.1f} kg/m³)")
    export_wall_checks(bars, panels, shear, info, filename=filename, quantities=qty)
    return {"bars": bars, "panels": panels, "shear": shear, "quantities": qty, "data": info, "standard": standard}
