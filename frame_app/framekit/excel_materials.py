"""Sheet "Materials" of the Excel project file: concrete and reinforcing steel by name.

Every material is one column of its table (the properties are the rows), so that the EC2 check of the
elastic modulus is the cell right below E:

    Concrete   | name 1 | name 2 | ...        Steel      | name 1 | ...
    Name       |        |        |            Name       |        |
    Existing building or new                   Existing building or new
    fck (MPa)                                  Grade        (suggestions in a list)
    E (MPa)                                    fyk (MPa)    (suggestions in a list)
    E by EC2, check (MPa)   <- formula, green / red          Es (MPa)     (suggestions in a list)
    Difference from EC2 (%) <- formula, green / red          γs           (suggestions in a list)
    Density (kg/m3)                            Note
    γc, αcc, Note

The check is Ecm = 22·(fcm/10)^0.3 GPa (EN 1992-1-1, Table 3.1) with fcm = fck + 8 MPa; for an existing
material of a building assessed with EN 1998-3 the strength given is already the mean value fcm. The cell is
green when E is within the tolerance (default ±10 %) of Ecm, red when it is farther. Information only: the
program uses the E that is given.
"""
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

SHEET = "Materials"
NCOLS = 8                                       # material columns ready to be filled (B ... I)
KINDS = ["existing", "new"]
CONCRETE_ROWS = [                               # (label in column A, key; None = information, computed by Excel)
    ("Name", "name"),
    ("Existing building or new", "kind"),
    ("fck (MPa)", "fck_MPa"),
    ("E (MPa)", "E_MPa"),
    ("E by EC2, check (MPa)", None),
    ("Difference from EC2 (%)", None),
    ("Density (kg/m3)", "density_kg_m3"),
    ("γc", "gamma_c"),
    ("αcc", "alpha_cc"),
    ("Note", "note"),
]
STEEL_ROWS = [
    ("Name", "name"),
    ("Existing building or new", "kind"),
    ("Grade", "grade"),
    ("fyk (MPa)", "fyk_MPa"),
    ("Es (MPa)", "Es_MPa"),
    ("γs", "gamma_s"),
    ("Note", "note"),
]
STEEL_GRADES = [                                # suggestions only: the user can type any value
    ("B450C", 450, "NTC 2018 (Italy)"),
    ("B450A", 450, "NTC 2018 (Italy)"),
    ("B500B", 500, "EN 1992-1-1 Annex C, class B"),
    ("B500C", 500, "EN 1992-1-1 Annex C, class C"),
    ("FeB44k", 430, "older Italian buildings (DM 9/1/1996)"),
    ("FeB38k", 375, "older Italian buildings (DM 9/1/1996)"),
    ("FeB32k", 315, "older Italian buildings, smooth bars"),
    ("FeB22k", 215, "older Italian buildings, smooth bars"),
]
SUGGEST = {
    "grade": [g for g, _f, _s in STEEL_GRADES],
    "fyk_MPa": ["450", "500", "430", "375", "315", "215"],
    "Es_MPa": ["200000", "210000"],
    "gamma_s": ["1.15", "1.0"],
}
ROW_NOTES = {
    ("concrete", "name"): "short name, used in the sheets Section library, Existing walls and Retrofit",
    ("concrete", "kind"): "existing = concrete of the existing building; new = concrete added by the retrofit (jackets, new walls)",
    ("concrete", "fck_MPa"): "existing concrete with EN 1998-3: mean strength fcm from tests (divided by the confidence "
                             "factor in the checks); otherwise characteristic strength fck",
    ("concrete", "E_MPa"): "elastic modulus used in the analysis (the value you give)",
    ("concrete", "E by EC2, check (MPa)"): "information: Ecm = 22·(fcm/10)^0.3 GPa (EN 1992-1-1, Table 3.1), fcm = fck + 8 "
                                           "MPa, or the value given for existing concrete with EN 1998-3",
    ("concrete", "Difference from EC2 (%)"): "information: E / Ecm − 1; green within the tolerance, red outside",
    ("concrete", "density_kg_m3"): "self-weight and seismic mass",
    ("concrete", "gamma_c"): "partial factor",
    ("concrete", "alpha_cc"): "long-term coefficient",
    ("concrete", "note"): "",
    ("steel", "name"): "short name, used in the sheets Section library and Retrofit",
    ("steel", "kind"): "existing = bars of the existing building; new = bars added by the retrofit (jackets)",
    ("steel", "grade"): "information: choose from the list or type your own",
    ("steel", "fyk_MPa"): "existing steel with EN 1998-3: mean yield strength from tests (divided by the confidence "
                          "factor in the checks); otherwise characteristic fyk. List: suggestions (see below)",
    ("steel", "Es_MPa"): "elastic modulus (EN 1992-1-1: 200000 MPa). List: suggestions",
    ("steel", "gamma_s"): "partial factor. List: suggestions",
    ("steel", "note"): "",
}
HEAD_FILL = PatternFill("solid", fgColor="1F4E79")
HEAD_FONT = Font(bold=True, color="FFFFFF")
NOTE_FONT = Font(italic=True, color="595959")
INFO_FILL = PatternFill("solid", fgColor="EDEDED")
GOOD = (PatternFill("solid", fgColor="C6EFCE", bgColor="C6EFCE"), Font(color="006100", bold=True))
BAD = (PatternFill("solid", fgColor="FFC7CE", bgColor="FFC7CE"), Font(color="9C0006", bold=True))
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _list(ws, cells, items, strict):
    dv = DataValidation(type="list", formula1='"' + ",".join(items) + '"', allow_blank=True)
    if strict:
        dv.error, dv.errorTitle = "Choose a value from the list.", "ARCOPY"
    else:                                       # suggestions: any other value is accepted
        dv.showErrorMessage = False
    ws.add_data_validation(dv)
    dv.add(cells)


def _wrap_notes(ws, cols, row):
    for c in cols:
        ws[f"{c}{row}"].alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    ws.row_dimensions[row].height = 42


def write_materials_sheet(wb, mat, index=None):
    """Writes the sheet Materials. mat: {"concrete": [ {name, kind, fck_MPa, E_MPa, density_kg_m3, gamma_c,
    alpha_cc, note} ], "steel": [ {name, kind, grade, fyk_MPa, Es_MPa, gamma_s, note} ], "default_concrete",
    "default_steel", "section_stiffness", "E_check_tolerance_pct"}."""
    ws = wb.create_sheet(SHEET, index=index)
    notes = ["Materials of the project: every concrete and every reinforcing steel is one column, with a name. The "
             "names are used in the sheets Section library (each section), Existing walls and Retrofit (jackets, new "
             "walls);",
             "an empty material cell there means the default concrete or the default steel given here. Add a material "
             "by filling the next empty column.",
             "The grey rows are information computed by Excel: the elastic modulus of EN 1992-1-1 for the strength "
             "given, green when E is close to it, red when it is far (the program uses the E that you give).",
             "Steel: Grade, fyk, Es and γs have lists of suggested values; any other value can be typed."]
    for i, t in enumerate(notes, 1):
        ws.cell(row=i, column=1, value=t).font = NOTE_FONT
    r = len(notes) + 2

    def head(row, labels):
        for j, h in enumerate(labels, 1):
            c = ws.cell(row=row, column=j, value=h)
            c.font, c.fill = HEAD_FONT, HEAD_FILL
            c.alignment = Alignment(horizontal="center" if j > 1 else "left", vertical="center")

    # ---- defaults
    head(r, ["Parameter", "Value", "Note"])
    ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=NCOLS + 2)
    r += 1
    rows = [("default_concrete", mat.get("default_concrete"), "concrete of the sections, walls and jackets with an "
             "empty concrete cell"),
            ("default_steel", mat.get("default_steel"), "steel of the sections and jackets with an empty steel cell"),
            ("section_stiffness", mat.get("section_stiffness", "transformed"),
             "transformed (concrete + bars, n = Es/E) or gross (concrete only)"),
            ("E_check_tolerance_pct", mat.get("E_check_tolerance_pct", 10),
             "information: %, limit of the green colour of the EC2 check of E")]
    kv_row = {}
    for name, v, note in rows:
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=v)
        ws.cell(row=r, column=3, value=note).font = NOTE_FONT
        kv_row[name] = r
        r += 1
    _list(ws, f"B{kv_row['section_stiffness']}", ["transformed", "gross"], True)
    tol = f"$B${kv_row['E_check_tolerance_pct']}"
    r += 1

    # ---- concrete
    first_col, last_col = 2, 1 + NCOLS
    cols = [L(c) for c in range(first_col, last_col + 1)]
    note_col = last_col + 1
    head(r, ["Concrete"] + [str(k) for k in range(1, NCOLS + 1)] + ["Note"])
    r += 1
    crow = {}
    for label, key in CONCRETE_ROWS:
        crow[label] = r
        a = ws.cell(row=r, column=1, value=label)
        a.font = Font(bold=(key == "name"))
        n = ws.cell(row=r, column=note_col, value=ROW_NOTES.get(("concrete", key or label), ""))
        n.font = NOTE_FONT
        r += 1
    for j, m in enumerate(mat.get("concrete", [])[:NCOLS]):
        c = cols[j]
        for label, key in CONCRETE_ROWS:
            if key:
                ws[f"{c}{crow[label]}"] = m.get(key)
    code = 'IFERROR(INDEX(Project!$B:$B,MATCH("code_basis.seismic_code",Project!$A:$A,0)),"EN1998-1")'
    for c in cols:
        fck, E, kind = (f"{c}{crow[x]}" for x in ("fck (MPa)", "E (MPa)", "Existing building or new"))
        chk, dif = f"{c}{crow['E by EC2, check (MPa)']}", f"{c}{crow['Difference from EC2 (%)']}"
        fcm = f'IF(AND({code}="EN1998-3",{kind}="existing"),{fck},{fck}+8)'
        ws[chk] = f'=IF(ISNUMBER({fck}),22000*(({fcm})/10)^0.3,"")'
        ws[dif] = f'=IF(AND(ISNUMBER({chk}),ISNUMBER({E})),{E}/{chk}-1,"")'
        ws[chk].number_format, ws[dif].number_format = "0", "+0.0%;-0.0%;0.0%"
        for x in (chk, dif):
            ws[x].fill = INFO_FILL
            ws[x].alignment = Alignment(horizontal="center")
        for rr in range(crow["Name"], crow["Note"] + 1):
            ws[f"{c}{rr}"].border = BOX
            if ws[f"{c}{rr}"].alignment.horizontal is None:
                ws[f"{c}{rr}"].alignment = Alignment(horizontal="center")
        good = f"AND(ISNUMBER({dif}),ABS({dif})<={tol}/100)"
        bad = f"AND(ISNUMBER({dif}),ABS({dif})>{tol}/100)"
        for x in (chk, dif):
            ws.conditional_formatting.add(x, FormulaRule(formula=[good], fill=GOOD[0], font=GOOD[1]))
            ws.conditional_formatting.add(x, FormulaRule(formula=[bad], fill=BAD[0], font=BAD[1]))
    rng = f"{cols[0]}{{}}:{cols[-1]}{{}}"
    _wrap_notes(ws, cols, crow["Note"])
    _list(ws, rng.format(crow["Existing building or new"], crow["Existing building or new"]), KINDS, True)
    wb.defined_names["ConcreteNames"] = DefinedName(
        "ConcreteNames", attr_text=f"'{SHEET}'!${cols[0]}${crow['Name']}:${cols[-1]}${crow['Name']}")
    r += 1

    # ---- steel
    head(r, ["Steel"] + [str(k) for k in range(1, NCOLS + 1)] + ["Note"])
    r += 1
    srow = {}
    for label, key in STEEL_ROWS:
        srow[label] = r
        ws.cell(row=r, column=1, value=label).font = Font(bold=(key == "name"))
        ws.cell(row=r, column=note_col, value=ROW_NOTES.get(("steel", key), "")).font = NOTE_FONT
        r += 1
    for j, m in enumerate(mat.get("steel", [])[:NCOLS]):
        for label, key in STEEL_ROWS:
            ws[f"{cols[j]}{srow[label]}"] = m.get(key)
    for c in cols:
        for rr in range(srow["Name"], srow["Note"] + 1):
            ws[f"{c}{rr}"].border = BOX
            ws[f"{c}{rr}"].alignment = Alignment(horizontal="center")
    _wrap_notes(ws, cols, srow["Note"])
    _list(ws, rng.format(srow["Existing building or new"], srow["Existing building or new"]), KINDS, True)
    for label, key in STEEL_ROWS:
        if key in SUGGEST:
            _list(ws, rng.format(srow[label], srow[label]), SUGGEST[key], False)
    wb.defined_names["SteelNames"] = DefinedName(
        "SteelNames", attr_text=f"'{SHEET}'!${cols[0]}${srow['Name']}:${cols[-1]}${srow['Name']}")
    r += 1

    # ---- suggestions (information)
    ws.cell(row=r, column=1, value="Suggested reinforcing steels (information: choose them from the lists above or "
                                   "type your own values)").font = Font(bold=True, color="404040")
    r += 1
    for j, h in enumerate(["Grade", "fyk (MPa)", "Es (MPa)", "Standard"], 1):
        c = ws.cell(row=r, column=j, value=h)
        c.font, c.fill = Font(bold=True, color="404040"), INFO_FILL
    r += 1
    for g, f, s in STEEL_GRADES:
        for j, v in enumerate([g, f, 200000, s], 1):
            c = ws.cell(row=r, column=j, value=v)
            c.font = Font(color="404040")
            if 1 < j < 4:
                c.alignment = Alignment(horizontal="center")
        r += 1

    # names of the defaults: lists of the names above
    for key, names in (("default_concrete", "ConcreteNames"), ("default_steel", "SteelNames")):
        dv = DataValidation(type="list", formula1=f"={names}", allow_blank=False)
        ws.add_data_validation(dv)
        dv.add(f"B{kv_row[key]}")
    ws.column_dimensions["A"].width = 26
    for c in cols:
        ws.column_dimensions[c].width = 13
    ws.column_dimensions[L(note_col)].width = 95
    ws.freeze_panes = "B1"
    return ws, {"concrete": crow, "steel": srow, "kv": kv_row}
