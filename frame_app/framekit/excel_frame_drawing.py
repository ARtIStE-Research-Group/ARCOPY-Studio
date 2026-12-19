"""Live drawing of the frame in the Excel project file.

The sheet "Nodes and elements" (right after "Geometry") lists the nodes and the elements of the frame and
draws the frame with the node and element numbers. Everything is made of Excel formulas that read the
sheet Geometry, so Excel updates the tables and the drawing by itself when the storeys or the bays are
changed. The same drawing is also placed on the sheet Geometry, next to the tables.

The numbering is the one of the program (framekit.geometry):
    node(f, line)   = f*(nb+1) + line                      floors f = 0 (base) ... nf, lines 1 ... nb+1
    column(s, line) = (s-1)*(nb+1) + line                  storeys s = 1 ... nf
    beam(f, bay)    = nf*(nb+1) + (f-1)*nb + bay           floors f = 1 ... nf, bays 1 ... nb

These sheets are information only: the program does not read them (tests/verify_excel_frame_drawing.py
checks them against generate_nodes and generate_elements).

openpyxl cannot write the text of a chart data label, so the label of each node and element point is
added to the chart XML after the workbook is saved (add_point_labels).
"""
import os
import re
import zipfile

SMAX, BMAX = 30, 15                     # largest frame drawn: 30 storeys, 15 bays
LMAX = BMAX + 1                         # column lines
NMAX = (SMAX + 1) * LMAX                # rows of the node table
EMAX = SMAX * LMAX + SMAX * BMAX        # rows of the element table
SHEET = "Nodes and elements"
HELP = "Frame drawing data"             # hidden sheet with the data of the drawing
TITLE = "Structure (IDs)"
GEOMETRY = "Geometry"

NODE_COLOR, ELEMENT_COLOR = "1D3557", "1F6FB2"
COLUMN_COLOR, BEAM_COLOR, SUPPORT_COLOR = "1D3557", "457B9D", "404040"
# series of a frame chart: LMAX column lines, SMAX floors, supports, node labels, element labels
NODE_SERIES, ELEMENT_SERIES = LMAX + SMAX + 1, LMAX + SMAX + 2
LABELS = {NODE_SERIES: (NMAX, "r", 800, NODE_COLOR, 0),
          ELEMENT_SERIES: (EMAX, "ctr", 900, ELEMENT_COLOR, 1)}


def add_frame_drawing(wb, geometry_anchor=None):
    """Adds the sheet "Nodes and elements" right after the sheet Geometry, the hidden sheet with the data
    of the drawing and the drawing (chart) on both sheets. geometry_anchor: cell of the top left corner of
    the drawing on the sheet Geometry (None: no drawing there). Call add_point_labels after saving."""
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L

    ws = wb.create_sheet(SHEET, index=wb.sheetnames.index(GEOMETRY) + 1)
    hs = wb.create_sheet(HELP)
    hs.sheet_state = "hidden"
    G = GEOMETRY
    H = f"'{HELP}'"

    # ---------------- hidden sheet: sizes, floor elevations, line abscissas, chart data
    hs["A1"], hs["B1"] = "row of the storey table header", f'=MATCH("Storey",{G}!$A:$A,0)'
    hs["A2"], hs["B2"] = "row of the bay table header", f'=MATCH("Bay",{G}!$A:$A,0)'
    hs["A3"], hs["B3"] = "storeys", f"=COUNT(OFFSET({G}!$B$1,$B$1,0,$B$2-$B$1-1,1))"
    hs["A4"], hs["B4"] = "bays", f"=COUNT(OFFSET({G}!$B$1,$B$2,0,200,1))"
    hs["A5"], hs["B5"] = "nodes", "=($B$3+1)*($B$4+1)"
    hs["A6"], hs["B6"] = "columns", "=$B$3*($B$4+1)"
    hs["A7"], hs["B7"] = "elements", "=$B$6+$B$3*$B$4"
    hs["A8"], hs["B8"] = "frame can be drawn", f"=AND($B$3>=1,$B$3<={SMAX},$B$4>=1,$B$4<={BMAX})"
    ok = f"{H}!$B$8"
    nb, nn, nc, ne = (f"{H}!$B${r}" for r in (4, 5, 6, 7))
    # floors 0 ... SMAX: elevation z (column D); lines 1 ... LMAX: abscissa x (column G)
    hs["C10"], hs["D10"], hs["F10"], hs["G10"] = "floor", "z (m)", "line", "x (m)"
    for f in range(SMAX + 1):
        r = 11 + f
        hs.cell(row=r, column=3, value=f)
        hs.cell(row=r, column=4, value="=0" if f == 0 else (
            f"=IF(C{r}<=$B$3,D{r - 1}+SUMIF(OFFSET({G}!$A$1,$B$1,0,$B$2-$B$1-1,1),C{r},"
            f"OFFSET({G}!$B$1,$B$1,0,$B$2-$B$1-1,1)),NA())"))
    for l in range(1, LMAX + 1):
        r = 10 + l
        hs.cell(row=r, column=6, value=l)
        hs.cell(row=r, column=7, value="=0" if l == 1 else (
            f"=IF(F{r}<=$B$4+1,G{r - 1}+SUMIF(OFFSET({G}!$A$1,$B$2,0,200,1),F{r}-1,"
            f"OFFSET({G}!$B$1,$B$2,0,200,1)),NA())"))
    zf = lambda e: f"INDEX({H}!$D$11:$D${11 + SMAX},{e}+1)"          # elevation of floor e
    xl = lambda e: f"INDEX({H}!$G$11:$G${10 + LMAX},{e})"            # abscissa of line e
    # chart data: one series per column line, one per floor; a line (floor) that does not exist repeats
    # the last line (the roof), so that no series is empty and the axes fit the frame
    c0 = 10                                                            # column J
    for l in range(1, LMAX + 1):
        cx, cz = c0 + 2 * (l - 1), c0 + 2 * (l - 1) + 1
        hs.cell(row=10, column=cx, value=f"line {l} x")
        hs.cell(row=10, column=cz, value=f"line {l} z")
        for f in range(SMAX + 1):
            r = 11 + f
            hs.cell(row=r, column=cx, value=f"=IF(AND($B$8,{f}<=$B$3),INDEX($G$11:$G${10 + LMAX},MIN({l},$B$4+1)),NA())")
            hs.cell(row=r, column=cz, value=f"=IF(AND($B$8,{f}<=$B$3),$D${11 + f},NA())")
    c1 = c0 + 2 * LMAX
    for f in range(1, SMAX + 1):
        cx, cz = c1 + 2 * (f - 1), c1 + 2 * (f - 1) + 1
        hs.cell(row=10, column=cx, value=f"floor {f} x")
        hs.cell(row=10, column=cz, value=f"floor {f} z")
        for l in range(1, LMAX + 1):
            r = 10 + l
            hs.cell(row=r, column=cx, value=f"=IF(AND($B$8,{l}<=$B$4+1),$G${10 + l},NA())")
            hs.cell(row=r, column=cz, value=f"=IF(AND($B$8,{l}<=$B$4+1),INDEX($D$11:$D${11 + SMAX},MIN({f},$B$3)+1),NA())")

    # ---------------- visible sheet
    note = Font(italic=True, color="595959")
    notes = ["Nodes and elements of the frame (information, not read by ARCOPY). Excel computes them from the sheet "
             "Geometry, with the same numbering as the program: change the storeys and bays in Geometry and the "
             "tables and the drawing follow (the same drawing is on the sheet Geometry).",
             "Axes: X horizontal (left to right), Z vertical (up), Y out of the plane of the frame (0 for a plane frame).",
             "Nodes: floor by floor from the base (floor 0), left to right. Elements: the columns storey by storey, "
             "left to right, then the beams floor by floor, left to right.",
             f"Drawn up to {SMAX} storeys and {BMAX} bays. Beams and columns are placed by floor/storey and "
             "bay/column line in the sheets Sections and Loads."]
    for i, t in enumerate(notes, 1):
        ws.cell(row=i, column=1, value=t).font = note
    warn = ws.cell(row=len(notes) + 1, column=1,
                   value=f'=IF({ok},"","The frame of the sheet Geometry has {{storeys}} storeys and {{bays}} bays: '
                         f'the tables and the drawing need 1 to {SMAX} storeys and 1 to {BMAX} bays.")')
    warn.value = warn.value.replace("{storeys}", f'"&{H}!$B$3&"').replace("{bays}", f'"&{nb}&"')
    warn.font = Font(bold=True, color="C00000")
    r0 = len(notes) + 2
    head_fill, head_font = PatternFill("solid", fgColor="1F3864"), Font(bold=True, color="FFFFFF")
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)

    def header(c, title, cols, widths):
        ws.cell(row=r0, column=c, value=title).font = Font(bold=True, size=12)
        for j, (h, w) in enumerate(zip(cols, widths)):
            x = ws.cell(row=r0 + 1, column=c + j, value=h)
            x.fill, x.font, x.border = head_fill, head_font, box
            x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            ws.column_dimensions[L(c + j)].width = w
    header(1, "Nodes", ["Node", "X (m)", "Y (m)", "Z (m)", "Floor", "Column line", "Support"], [7, 8, 7, 8, 7, 8, 8])
    header(9, "Elements", ["Element", "Type", "Node i", "Node j", "Floor / storey", "Bay / column line", "Length (m)"],
           [8, 8, 7, 7, 8, 9, 8])
    ws.column_dimensions["H"].width = 3
    ws.row_dimensions[r0 + 1].height = 44
    t0 = r0 + 2
    grey = Font(color="404040")
    center = Alignment(horizontal="center")
    for k in range(NMAX):
        r, n = t0 + k, k + 1
        on = f"AND({ok},{n}<={nn})"
        fl = f"INT(({n}-1)/({nb}+1))"
        ln = f"MOD({n}-1,{nb}+1)+1"
        vals = [f'=IF({on},{n},"")', f'=IF({on},{xl(ln)},"")', f'=IF({on},0,"")', f'=IF({on},{zf(fl)},"")',
                f'=IF({on},{fl},"")', f'=IF({on},{ln},"")', f'=IF({on},IF({fl}=0,"fixed","free"),"")']
        for j, v in enumerate(vals):
            x = ws.cell(row=r, column=1 + j, value=v)
            x.font, x.alignment = grey, center
            if j in (1, 2, 3):
                x.number_format = "0.000"
    for k in range(EMAX):
        r, e = t0 + k, k + 1
        on = f"AND({ok},{e}<={ne})"
        col = f"{e}<={nc}"
        s_, l_ = f"(INT(({e}-1)/({nb}+1))+1)", f"(MOD({e}-1,{nb}+1)+1)"           # column: storey, line
        f_, b_ = f"(INT(({e}-{nc}-1)/{nb})+1)", f"(MOD({e}-{nc}-1,{nb})+1)"       # beam: floor, bay
        ni = f"IF({col},({s_}-1)*({nb}+1)+{l_},{f_}*({nb}+1)+{b_})"
        nj = f"IF({col},{s_}*({nb}+1)+{l_},{f_}*({nb}+1)+{b_}+1)"
        lv = f"IF({col},{s_},{f_})"
        ps = f"IF({col},{l_},{b_})"
        length = f"IF({col},{zf(s_)}-{zf(s_ + '-1')},{xl(b_ + '+1')}-{xl(b_)})"
        vals = [f'=IF({on},{e},"")', f'=IF({on},IF({col},"column","beam"),"")', f'=IF({on},{ni},"")',
                f'=IF({on},{nj},"")', f'=IF({on},{lv},"")', f'=IF({on},{ps},"")', f'=IF({on},{length},"")']
        for j, v in enumerate(vals):
            x = ws.cell(row=r, column=9 + j, value=v)
            x.font, x.alignment = grey, center
            if j == 6:
                x.number_format = "0.000"
    # borders only on the rows in use
    ws.conditional_formatting.add(f"A{t0}:G{t0 + NMAX - 1}", FormulaRule(formula=[f'$A{t0}<>""'], border=box))
    ws.conditional_formatting.add(f"I{t0}:O{t0 + EMAX - 1}", FormulaRule(formula=[f'$I{t0}<>""'], border=box))

    # ---------------- hidden sheet: positions of the node and element labels, supports
    lab = c1 + 2 * SMAX + 1
    for j, h in enumerate(("node", "x", "z")):
        hs.cell(row=10, column=lab + j, value=h)
    for k in range(NMAX):
        r, a = 11 + k, f"'{SHEET}'!A{t0 + k}"
        hs.cell(row=r, column=lab, value=f'=IF({a}="","",{a})')
        hs.cell(row=r, column=lab + 1, value=f"=IF({a}=\"\",NA(),'{SHEET}'!B{t0 + k})")
        hs.cell(row=r, column=lab + 2, value=f"=IF({a}=\"\",NA(),'{SHEET}'!D{t0 + k})")
    el = lab + 4
    for j, h in enumerate(("element", "x mid", "z mid")):
        hs.cell(row=10, column=el + j, value=h)
    zz = lambda e: f"INDEX($D$11:$D${11 + SMAX},{e}+1)"
    xx = lambda e: f"INDEX($G$11:$G${10 + LMAX},{e})"
    for k in range(EMAX):
        r, e, a = 11 + k, k + 1, f"'{SHEET}'!I{t0 + k}"
        col = f"{e}<=$B$6"
        s_, l_ = f"(INT(({e}-1)/($B$4+1))+1)", f"(MOD({e}-1,$B$4+1)+1)"
        f_, b_ = f"(INT(({e}-$B$6-1)/$B$4)+1)", f"(MOD({e}-$B$6-1,$B$4)+1)"
        hs.cell(row=r, column=el, value=f'=IF({a}="","",{a})')
        hs.cell(row=r, column=el + 1, value=f'=IF({a}="",NA(),IF({col},{xx(l_)},({xx(b_)}+{xx(b_ + "+1")})/2))')
        hs.cell(row=r, column=el + 2, value=f'=IF({a}="",NA(),IF({col},({zz(s_ + "-1")}+{zz(s_)})/2,{zz(f_)}))')
    sp = el + 4
    hs.cell(row=10, column=sp, value="support x")
    hs.cell(row=10, column=sp + 1, value="support z")
    for l in range(1, LMAX + 1):
        hs.cell(row=10 + l, column=sp, value=f"=IF($B$8,INDEX($G$11:$G${10 + LMAX},MIN({l},$B$4+1)),NA())")
        hs.cell(row=10 + l, column=sp + 1, value="=IF($B$8,0,NA())")
    cols = {"lines": c0, "floors": c1, "nodes": lab, "elements": el, "supports": sp}

    ws.add_chart(_frame_chart(hs, cols), f"Q{r0}")
    ws.freeze_panes = ws.cell(row=t0, column=1)
    sheets = [ws]
    if geometry_anchor:
        wb[GEOMETRY].add_chart(_frame_chart(hs, cols), geometry_anchor)
        sheets.append(wb[GEOMETRY])
    for s in sheets:                                    # printed on one page wide, with the drawing
        s.page_setup.orientation = "landscape"
        s.sheet_properties.pageSetUpPr.fitToPage = True
        s.page_setup.fitToWidth, s.page_setup.fitToHeight = 1, 0


def _frame_chart(hs, cols):
    """XY chart of the frame: one series per column line and per floor, the supports, then the node and the
    element points (their labels are written by add_point_labels)."""
    from openpyxl.chart import Reference, ScatterChart, Series
    from openpyxl.chart.label import DataLabelList
    from openpyxl.chart.marker import Marker
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties

    ch = ScatterChart()
    ch.title = TITLE
    ch.style = 13
    ch.height, ch.width = 15, 20
    ch.legend = None
    ch.x_axis.title, ch.y_axis.title = "X (m)", "Z (m)"
    ch.x_axis.delete = ch.y_axis.delete = False
    ch.x_axis.majorGridlines = ch.y_axis.majorGridlines = None
    ch.x_axis.number_format = ch.y_axis.number_format = "0"

    def points(cx, r1, r2):
        return Series(Reference(hs, min_col=cx + 1, min_row=r1, max_row=r2), Reference(hs, min_col=cx, min_row=r1, max_row=r2))

    def line_series(cx, r1, r2, color, width):
        s = points(cx, r1, r2)
        s.marker = Marker(symbol="none")
        s.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=color, w=width))
        s.smooth = False
        return s

    for l in range(LMAX):
        ch.series.append(line_series(cols["lines"] + 2 * l, 11, 11 + SMAX, COLUMN_COLOR, 28575))
    for f in range(SMAX):
        ch.series.append(line_series(cols["floors"] + 2 * f, 11, 10 + LMAX, BEAM_COLOR, 22225))
    ss = points(cols["supports"], 11, 10 + LMAX)
    ss.marker = Marker(symbol="triangle", size=9)
    ss.marker.graphicalProperties = GraphicalProperties(solidFill=SUPPORT_COLOR, ln=LineProperties(noFill=True))
    ss.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
    sn = points(cols["nodes"] + 1, 11, 10 + NMAX)
    sn.marker = Marker(symbol="circle", size=4)
    sn.marker.graphicalProperties = GraphicalProperties(solidFill=NODE_COLOR, ln=LineProperties(noFill=True))
    sn.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
    sn.dLbls = DataLabelList(showVal=False, dLblPos="r")
    se = points(cols["elements"] + 1, 11, 10 + EMAX)
    se.marker = Marker(symbol="none")
    se.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
    se.dLbls = DataLabelList(showVal=False, dLblPos="ctr")
    for s in (ss, sn, se):
        ch.series.append(s)
    assert len(ch.series) - 2 == NODE_SERIES and len(ch.series) - 1 == ELEMENT_SERIES
    return ch


A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _labels(count, pos, size, color, boxed):
    box = ('<spPr><a:solidFill xmlns:a="%s"><a:srgbClr val="FFFFFF"/></a:solidFill><a:ln xmlns:a="%s" w="6350">'
           '<a:solidFill><a:srgbClr val="%s"/></a:solidFill></a:ln></spPr>' % (A_NS, A_NS, color)) if boxed else ""
    one = ('<dLbl><idx val="{k}"/><tx><rich><a:bodyPr xmlns:a="%s"/><a:p xmlns:a="%s"><a:pPr><a:defRPr sz="%d" '
           'b="%d"><a:solidFill><a:srgbClr val="%s"/></a:solidFill></a:defRPr></a:pPr><a:r><a:rPr lang="en-US" '
           'sz="%d" b="%d"><a:solidFill><a:srgbClr val="%s"/></a:solidFill></a:rPr><a:t>{n}</a:t></a:r></a:p>'
           '</rich></tx>%s<dLblPos val="%s"/><showLegendKey val="0"/><showVal val="1"/><showCatName val="0"/>'
           '<showSerName val="0"/><showPercent val="0"/><showBubbleSize val="0"/></dLbl>'
           % (A_NS, A_NS, size, boxed, color, size, boxed, color, box, pos))
    body = "".join(one.format(k=k, n=k + 1) for k in range(count))
    return ('<dLbls>' + body + '<dLblPos val="%s"/><showLegendKey val="0"/><showVal val="0"/><showCatName val="0"/>'
            '<showSerName val="0"/><showPercent val="0"/><showBubbleSize val="0"/></dLbls>' % pos)


def add_point_labels(path):
    """Writes the label of every node and element point of the frame charts of a saved workbook. Point k of
    the node (element) series is always node (element) k+1, so the text of each label is fixed; the points
    of the nodes and elements that do not exist are #N/A and are not drawn, with their labels."""
    with zipfile.ZipFile(path) as zin:
        items = [(i, zin.read(i.filename)) for i in zin.infolist()]
    done = 0
    out = []
    for info, data in items:
        if re.fullmatch(r"xl/charts/chart\d+\.xml", info.filename):
            xml = data.decode("utf-8")
            if f"<a:t>{TITLE}</a:t>" in xml or f">{TITLE}<" in xml:
                sers = re.findall(r"<ser>.*?</ser>", xml, flags=re.S)
                if len(sers) == ELEMENT_SERIES + 1:
                    for idx, spec in LABELS.items():
                        s = sers[idx]
                        new = re.sub(r"<dLbls>.*?</dLbls>", lambda m: _labels(*spec), s, count=1, flags=re.S)
                        xml = xml.replace(s, new, 1)
                    data = xml.encode("utf-8")
                    done += 1
        out.append((info.filename, data))
    tmp = path + ".labels.tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in out:
            z.writestr(name, data)
    os.replace(tmp, path)
    return done
