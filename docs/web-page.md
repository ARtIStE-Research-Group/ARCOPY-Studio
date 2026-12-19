# The web page

`ARCOPY Studio.html` is one file. It needs no installation and no internet for its main work. It helps you to:

- build an ARCOPY project step by step, with the frame drawn as you type;
- see a quick elastic analysis of the frame;
- check the project file with ARCOPY's own rules, and download it;
- in ARCOPY Studio (the page with ARCOPY behind it, on your computer), run ARCOPY, follow the run and read the
  results, all in the same page;
- read the results of a run as 10 pages, from the run's `results.json`.

## Open the page

- **ARCOPY Studio (the usual way).** On Windows, double-click `Start ARCOPY Studio.bat` in the folder
  `ARCOPY Studio`; elsewhere, or by hand, type `python main.py --server` there. The browser opens the page at
  `http://127.0.0.1:8765`, with ARCOPY behind it: you build the project, press **Run ARCOPY**, and the results open in
  the same page at the end. Keep the window of ARCOPY Studio open while you work; close it to stop ARCOPY. See
  [Run ARCOPY from the page](#run-arcopy-from-the-page).
- **From the disk.** Double-click `ARCOPY Studio.html`, or open it in Chrome or Edge. Everything works except
  running ARCOPY: the step Run says how to start ARCOPY Studio, and **Continue in ARCOPY Studio** takes your project
  there (see [The page opened from the disk](#the-page-opened-from-the-disk)).
- **From a server that others reach.** See [Deployment](deployment.md).

The first time, the page opens on a short **story** of ARCOPY Studio (see [The story](#the-story)). **Open the
studio** (or Escape) closes it and shows the ten steps on their ring (see [All steps: the ring](#all-steps-the-ring)); the
page remembers it. From then on the page always opens on **All steps**, the ring of the ten steps (turn it, or click a step to
go to it; Design data is at the front), with a new empty project: 1 storey of 3.0 m, 1 bay of 5.0 m, EN 1998-3 with
knowledge level KL2, the materials to start with (the concrete and the steel of the frame, and the new ones of the
retrofit), the built-in sections B1–B10 and C1–C10, no section of your own, no wall and no load assigned; the analyses are
on with the time history off (the record El Centro is in the list). The example frame is not opened by itself: **New frame…
→ Load the 3×2 example** opens it (the same project as `help/example_frame.json`: 3 storeys, 2 bays, one existing wall,
every analysis on and the retrofit search ready). Every start from `Start ARCOPY Studio.bat` opens a new empty project
(the server opens the page with `?start=new`); the project open before is kept, and a note at the bottom says so (after
the story, the first time): **Restore it** brings it back, ✕ closes the note, and it goes when you move to another step;
**New frame… → Restore the last project** brings it back later too (a project that is the example or the empty starting
frame, left as it was, is not kept). Opened by hand or in Docker, the page keeps the project you were working on. A reload of the page, or the page opened from the
disk, keeps the project you are working on. The second example, the frame checked with SAP2000 (4 storeys, 4 bays, see
[Verification](verification.md#checked-against-sap2000)): **New frame… → Load the 4×4 frame checked with SAP2000**; it
is inside the page, like the first. The page needs no internet: the YAML reader (js-yaml) and the IBM Plex fonts are
inside the file (see `THIRD_PARTY_NOTICES.md`).

Design data uses the whole page, without the drawing; the drawing comes in from the right with Geometry, while the
column of the form narrows. In every step the groups of the form come in one after the other, from the side of the
step in the row, and the drawing fades in for the step (none of this with reduced motion). At the top:

- **Story** opens the story again.

- **New frame…** asks the number of storeys, the interstorey heights, the number of bays and the span (the materials,
  sections and analyses: the materials to start with, the built-in sections B1–B10 and C1–C10, the analyses of the example
  with the time history off), and can add example loads (G −25 and Q −10 kN/m on the beams, wind 2 kN/m on the outer columns).
  **Load the 3×2 example** goes back to the example, **Load the 4×4 frame checked with SAP2000** opens the second one.
- **Open…** reads a project file (`.json`, `.yaml` or `.yml`) or the `results.json` of a run. Excel project files
  are read by ARCOPY, not by the page.

## The story

Four full-screen scenes around the example frame, which stays on the screen:

1. **Frame**: the example (3 storeys × 2 bays, EN 1998-3, KL2), swaying slowly in its first mode shape.
2. **Analyses**: modal analysis, response spectrum, time history (El Centro), Eurocode 2 and Eurocode 8 checks, each
   with a small drawing and one number of the run.
3. **Results**: the frame coloured by η of every member (seismic combination), with three short lines.
4. **Retrofit**: the jacketed members, η after the retrofit and the cost; **Open the studio**.

One scroll of the wheel, one swipe or one arrow key moves one scene (Home and End: first and last; the names at the top
and the dots at the right jump to a scene). Every number is a cell of the example run, with its file and cell in the
tooltip. The data is `web/assets/story.json`, made from a run of the example by
`python tools/make_story_data.py RUN_FOLDER` (default: `checks/reference/example_frame`), then
`python web/build.py`. With *reduce motion* set in the system, the scenes change at once.

## All steps: the ring

**All steps**, at the left of the bar of the steps, shows the ten steps as covers on a ring around the ARCOPY mark,
over the ArtIStE picture. Each cover shows the frame of your project as the step sees it (its sections, its
materials, the wall panels, the loads and the wind, the first mode of the quick check; with results open, η of every
member and the jacketed members). The number in a circle at the top left of each cover, and the arrowheads on the ring, show the order of the work;
the part already done glows teal. A step with something to fix says how many on its cover.

- The round buttons ← → at the bottom, one scroll of the wheel, one swipe, or the keys ← → turn the ring by one step;
  Home and End go to the first and the last. Between the buttons: the step and its number ("4 / 10 · Sections").
- Rest the mouse on a cover (or click it, tap it, or use Tab or Enter): it comes forward below the mark and the rest
  blurs. Beside it (under it on a phone), **In this step** says in 3 or 4 points what you do in that step; under it,
  its line of the project (for example "5 sections in use · 7 of 15 members with their own section"). With a step
  forward, the buttons at the bottom (and the wheel, a swipe, ← →) bring the next or the previous step forward, so you
  can read the ten steps one after the other. **Open … →** (or a second click) opens the step, and the page slides in
  from the side of the step. Move the mouse away, **Back to the ring** or Escape sends it back.
- **Back to …** at the top right, or Escape, closes the ring and goes back to the step you were on.

On a phone held upright the mark is above the ring; on a phone held sideways the header scrolls away so that the ring
fits. With *reduce motion* set in the system, nothing floats or turns: the ring and the steps change at once.

## The 10 steps

The steps are in the bar at the top; the form of the step is on the left and the frame is drawn on the right, with the
node and member numbers that ARCOPY uses (Design data and Results use the whole page, without the drawing).
Every input of ARCOPY has a field with its unit, limits, help and Eurocode clause. They come from
[`project_schema.json`](../frame_app/framekit/project_schema.json), the same list that ARCOPY uses to check a
file. A value that you leave empty shows the default that ARCOPY will use ("not given: …").

| Step | What you give |
|---|---|
| Design data | The name of the project (also the name of its file and of the folder of its runs), the seismic code: new building (EN 1998-1) or existing building (EN 1998-3, with the knowledge level that gives the confidence factor CF; the table of EN 1998-3 shows KL1 1.35, KL2 1.20, KL3 1.00, with the row in use marked), and the code of the load combinations with its tables (see below). The seismic action itself is in Analysis. |
| Geometry | The interstorey height of every storey from the ground up and the span of every bay from the left; **Delete** removes a storey or a bay (Ctrl+Z brings it back). |
| Materials | Every concrete and steel, by name: E and density (used in the analysis), fck and fyk (used in the Eurocode 2 checks), partial factors, existing building or new. With EN 1998-3 the materials of the existing building are mean values from tests and are divided by CF; the new ones (retrofit) are not. |
| Sections | First **Define sections**: + beam section or + column section, then the geometry and the bars of the section (b, h, cover, bars, stirrups, concrete and steel); the built-in library B1–B10 and C1–C10 is below. Then **Assign sections**: the default beam and column sections, a section for the members you select, and the section of every member (see below). Each part opens with a click and is closed when you arrive. Colours in the drawing show the section of each member. |
| Walls | The existing RC wall panels, one panel per storey and bay. Click a panel in the drawing to add or remove it. ARCOPY models each panel as two diagonal braces with the shear stiffness of the wall. Then the bars of the walls and their checks, with the view **Wall 3D** (see below). |
| Loads | Four parts: **Define load cases** (permanent G1 or G2, variable Q with its category, each with its value and direction; inside it, **Other loads** keeps point and triangular loads and loads on columns), **Assign loads** to the beams (a beam can carry several loads, see below), **Wind** (W+ and W−, storey by storey, see below) and **Define load combinations** (the load groups, your own combinations and the list of the combinations that ARCOPY will make). Every load has a box for its direction beside its value: **Z+** up, **Z−** down, **X+** to the right, **X−** to the left, on the axes of the drawing; the value is the size of the load (0 or more). The self-weight SW is computed from each member's section and concrete. |
| Analysis | What ARCOPY analyses and with which settings: Eurocode 2 checks, modal analysis, response spectrum, damage limitation, time history, performance summary. Switches hide the inputs that do not apply. For the time history, each record has its file, time step, scale factor and unit (see below). |
| Retrofit | The search of the retrofit strategies: new RC walls and concrete jackets, the search method and its size, the limits of the jackets, the seismic action of the retrofit, the unit costs, the report. |
| Run | The check of the project file, the download, and Run ARCOPY when the server is on. |
| Results | The result pages of a run (below). |

### Load combinations (Design data)

Choose the code of the load combinations: **EN 1990** (Eurocode), **NTC 2018** (Italian code) or **ASCE 7-22**
(American code). Its tables appear below with the values of the code, and every value can be changed:

- **Combination factors ψ**: ψ0, ψ1 and ψ2 of each category of variable action (EN 1990 Table A1.1, NTC 2018
  Tab. 2.5.I). The rows used by the loads of the project say which loads use them.
- **Partial factors γ**: favourable and unfavourable, for G1, G2 and Q, in each set of the code (EN 1990 Table A1.2,
  NTC 2018 Tab. 2.6.I). ARCOPY designs with the highlighted set (STR, or A1 for NTC 2018) and expression 6.10.
- **ASCE 7-22**: the strength combinations (§2.3.1) and the service combinations (§2.4.1), with the factors of D,
  L, Lr, S and W; and the ψ2 of the seismic part, which stays EC8.

A changed value is marked, and an empty cell takes the code's value; **Restore the code's values** takes them all back.
The project file written by the page keeps only the values you changed (one written by ARCOPY keeps the whole tables). A project of an earlier version has no code here: ARCOPY uses its fixed Eurocode set, as before, until
you choose a code. The list **Combinations made by ARCOPY** at the end of the step Loads shows the combinations these
tables give with your loads.

### Loads of every beam

In the step Loads the permanent and variable loads work as the sections:

- **Define load cases**: **+ permanent load** or **+ variable load**, then its name, its kind (G1 permanent
  structural, G2 permanent non-structural, Q variable), the category of a Q load (it gives its ψ), the value in kN/m
  with its **Direction** (Z− down, the usual one, Z+ up, X+ or X−) and a description. New loads are named G, G1, G2, …
  and Q, Q1, Q2, … (you can rename them); the list writes the kind in words and the value with its direction.
  Changing the direction turns the loads of the beams that carry it. **Delete** removes the load and its assignments.
  **+ roof snow** adds the case SNOW: a uniform load of 1 kN/m (down) on the roof beams, a variable load of its own with
  the snow category of the chosen code (altitude up to 1000 m, above 1000 m, or Nordic countries) and the ψ0, ψ1 and ψ2
  of that code; it needs a code in the Design data.
  **Other loads**, inside it, puts any row of the project file on the selection (uniform or triangular loads on beams
  or columns, point loads on beams, columns or nodes), with its type, its direction and its size, and lists the rows of each case.
  For a **point load** the tool has the cells **Put it on** (a beam or column, or a node) and **Position**: the place of
  the load as a percentage of the span, 0 to 100, from the left end of a beam (from the bottom of a column); 50 is
  midspan. The drawing shows the load at its place with its value and its position, the moment and shear diagrams
  have the kink and the step of the load, and the quick analysis, the seismic mass and the combinations take it into account.
- **Assign loads**: select beams in the drawing (Shift + drag selects many), choose the load, its value and its
  direction (that of the load or the opposite one) and press **Give to selected**; **Remove from selected** takes it
  away. **Loads on every beam** is a table with one row per beam and one column per load, its direction under its
  name: type a value, or leave it empty for no load; for the opposite direction type it after the value (for example
  5 Z+ in a column of Z− loads).
- **Click a beam in the drawing**: a small box shows all the loads of that beam, each with its value.
- **Define load combinations**: the load groups, your own combinations and **Combinations made by ARCOPY**. With two or more
  live load cases and a code, the page shows that the variable load Q is the Range Add (pattern loading) of the live cases
  (the group `Q_LIVE`, also listed as a combination of its own) and that the seismic mass takes all of them together with ψ2
  (`Q_LIVE_SEISM`). **Make them my own groups** copies the groups so that you can edit them, **Switch the automatic groups off** adds
  the live cases together, **Switch it on again** brings the automatic groups back.

A project file written before 14 December 2026 gives signed values, vertical loads positive up and horizontal loads
positive to the right (direction `vertical` or `horizontal`); the page and ARCOPY read it and write it again in the new form.

### Section of every member

In the step Sections there are three ways to give a member its section:

- **Click the member in the drawing**: a small box opens beside it with the member number, its place and length, and
  the sections of its kind (a column is offered only column sections, a beam only beam sections). The size and the
  materials follow at once. Escape or **Close** closes the box.
- **Give a section to selected members** (in Assign sections): select members in the drawing (Shift + drag selects
  many), choose a section and press **Give to selected**; **Back to default** gives them the default again.
- **Section of every member** (in Assign sections) is a table with one row per member, as the sheet Sections of the
  Excel project file: the member number of ARCOPY, its storey and column line (or floor and bay), its length, its
  section with its concrete and steel, its **Type** (RECT: rectangular RC section) and its **Dimension** b × h in mm.
  Leave *default* or choose a section in the row. The head of the table says how many members have their own section.
  Click a row to select the member in the drawing; a row under the mouse lights up its member.

### The drawing

The frame is drawn with the depth of each member, centred on its axis, which is the axis of ARCOPY's model (beams and
columns alike). With **dimensions** on, the spans are under the frame with **Bay 1**, **Bay 2** … and the interstorey
heights on the left with **Storey 1**, **Storey 2** …; the floor levels are on the right. The global axes of ARCOPY are
at the bottom left of the drawing: **X** horizontal (to the right) and **Z** vertical (up); they stay there when you
zoom or move the frame. Drag to move, Shift + drag to select, Ctrl + wheel to zoom, double-click (or **Fit**) to see
the whole frame.

### Bars of the walls (Walls)

**Bars of the walls** gives the bars of the existing walls, the same in every panel. Each kind of bar has its own
block, edged in the colour it has in the view Wall 3D:

- **Vertical bars** (orange; longitudinal, in z): diameter, and spacing along the wall (x).
- **Horizontal bars** (blue): straight along the wall (x), with no hooks; between columns they run into the columns.
  One in each curtain at each level, the outer ones outside the vertical bars. Diameter, and spacing up the wall (z).
- **Ties** (grey): across the thickness (y), linking the vertical bars of the curtains. Their number per m² of wall
  (usually 4 to 6; NTC 2018 asks 9 in seismic design; 4 if not given) and their diameter (6 mm if not given). With one
  curtain there is nothing to tie and the block says so.
- **Curtains**: the meshes across the thickness, 1 to 4. 1 = one mesh in the middle, 2 = one near each face, 3 or 4 =
  the outer ones near the faces and the others between them with equal gaps. The ratios ρv and ρh count every curtain.
- **Cover** of the outer bars, and the **steel** of the bars. The bars of all the curtains and the cover must fit in
  the thickness: 2 × cover + curtains × (horizontal bar + vertical bar) ≤ t.

A new project starts with the bars not known. **Give the bars of the walls** fills Ø12/200 and Ø10/200 as a start;
**The bars are not known** takes them out of the project. Without bars, ARCOPY does not check the walls, which still
work as braces in the model.

**Checks of the walls** follows the code of the load combinations of Design data:

| Code in Design data | Rules |
|---|---|
| EN 1990 | EN 1992-1-1 9.6 and EN 1998-1 |
| NTC 2018 | NTC 2018 7.4.6.2.4, and EN 1992-1-1 9.6 with the Italian National Annex |
| ASCE 7-22 | ACI 318-19 11.6, 11.7 and 18.10 |

The least vertical bars differ: ρv ≥ 0.2 % with EN 1990 (the value recommended by EN 1992-1-1 9.6.2(1)), and
ρv ≥ 0.4 % with NTC 2018. NTC 2018 7.4.6.2.4 sends the wall outside the dissipative zone to the rules of Chapter 4,
which have no clause for walls, so EN 1992-1-1 9.6 applies with its Italian National Annex (NTC 2018 Chapter 12; DM
31/07/2012, GU 27/03/2013): As,vmin = 0.004 Ac, the other values as EN 1992-1-1 recommends. The rules of 7.4.6.2.4
itself (ρh ≥ 0.2 %, bars at most 300 mm apart, Ø ≤ t/10, at least 9 ties per m² between the curtains) are those of
the seismic design: without a seismic analysis in the run they are information.

With every code the bars must be at both faces (two curtains): EN 1992-1-1 9.6.3(1) puts the horizontal bars at each
surface, NTC 2018 7.4.6.2.4 asks for both faces, ACI 318-19 11.7.2.3 two layers in walls thicker than 250 mm. With
EN 1998-1 and the ductility class DCH (Analysis), the rules of the web of ductile walls are added (5.5.3.4.5(13)-(15)):
ρv and ρh ≥ 0.2 %, bars from 8 mm to bwo/8, at most min(250 mm, 25 Ø) apart, two or more curtains tied together by
cross-ties about 500 mm apart (taken as at least 4 ties per m²). The ties are checked by their number per m²:

| Code | Ties between the curtains |
|---|---|
| EN 1992-1-1 | 9.6.4(2), a note: 4 per m² where the vertical bars are nearest the faces (here the horizontal bars are outside) |
| EN 1998-1 DCH | at least 4 per m², two or more curtains (seismic) |
| NTC 2018 | 7.4.6.2.4, at least 9 per m², two or more curtains (seismic) |
| ACI 318-19 | 11.7.4.1, a note when ρv > 1 %: the vertical bars need ties around them |

The table has one row per rule: spacing in x and in z, the amounts ρv and ρh, the diameters, the curtains, the ties,
the cover, the thickness of the web, and whether the bars fit in the thickness. A coloured dot shows the part of the
wall each rule belongs to. Each row has its clause and ✓ OK or ✗ not OK. It
changes as you type.

Below it, the in-plane shear resistance of each panel:

- In the ULS combinations: the best strut angle of EN 1992-1-1 6.2.3, or of NTC 2018 4.1.2.3.5.2; ACI 318-19 11.5.4
  for ASCE 7-22.
- In the seismic combinations: struts at 45°. With NTC 2018, and with EN 1998-1 DCH, the concrete part (web crushing)
  is × 0.4 in the critical region at the base of the wall.
- The shear of the analysis is increased in the seismic combinations: × 1.0 with EN 1998-3 (existing building), × 1.5
  with EN 1998-1 DCM, × q with EN 1998-1 DCH and with NTC 2018 (CD"A" and CD"B": the code gives 1.5 ≤ ε ≤ q and ARCOPY,
  which does not compute the bending strength of the walls, takes q), Ωv ωv with ACI 318-19 (Ωv = 1.5, its least
  value, as Mpr is not computed: the clause of the factor says so).

The run compares the shear of each panel with this resistance ([`wall_checks.xlsx`](outputs.md#wall_checksxlsx),
Results › Walls).

The view **Wall 3D** (Model views, in the step Walls) draws one panel as a real wall, in four parts pulled apart
along the thickness (the dotted lines show where each part sits in the wall):

1. 01 concrete (grey): the panel between the column faces (the columns centred on their axes, as drawn), from the
   floor up to the beam above (the clear height hs of the checks), with its length, height and thickness. The shear
   checks take lw between the axes; the description says so.
2. 02 vertical bars (orange): the longitudinal bars, in z, one row in each curtain (the far rows lighter). The end
   bars are at the cover + half the bar from the column faces.
3. 03 horizontal bars (blue): straight along x over the whole length, with no hooks, one in each curtain at each level.
4. 04 ties (grey): across the thickness at a vertical bar and a level of horizontal bars, with a hook at each end.
   They are placed at every k-th bar and every j-th level, k and j the largest that keep them at most 1/√(ties per m²)
   apart, so the number placed is at least the number asked; the description gives both.

The colours are those of the blocks of the form, and of the title, the description and the legend of each part. The
bars are drawn thicker than they are, with the spacing as drawn: evenly, at most the spacing given (written over two
or more bars where one gap is too narrow). A horizontal section at the end of the wall shows, to scale, the column,
the vertical bars in their curtains, the horizontal bars outside them running on into the column, the ties across and
the cover. Each part has its description and its checks; a part under the mouse (or tapped) comes forward and the
others fade. **Panel** chooses the panel shown, as does a click on its name in the list of panels. On a phone the
descriptions are cards under the drawing.

Under the drawing, **Concrete and steel of this panel** sets the concrete beside the bars: the volume and mass of the
concrete, the number, length, volume and mass of the vertical bars, the horizontal bars and the ties, the kilograms of
steel per m³ of concrete and the share of steel in the volume (a bar shows it). The ratios ρv and ρh of the checks
count the bars per metre; the bars counted here add the bars at the ends of the wall and the ties. Each tie is
measured on its centre line around the front and the back vertical bars, plus two hooks of 10 diameters. Lengths are inside
the panel: laps and anchorage into the beams and columns are not counted. ARCOPY's run writes the same amounts for
every panel ([`wall_checks.xlsx`](outputs.md#wall_checksxlsx), sheet Quantities).

### Wind per storey

In the step Loads, open **Wind**: **Wind per storey** is the table that the console of ARCOPY asks for.

- **W+** is the wind from the left. Write one value (kN/m) for each storey: it is the load on the left exterior column
  of the storey (windward). The **leeward coefficient** (for example 0.6) puts coefficient × the same value on the
  right exterior column, in the same direction (suction); 0 or empty: no leeward load. The table shows the leeward
  value, the force of each storey (load × storey height) and the total force.
- **Triangular profile**: write the top value and press **Fill the storeys**; each storey gets top value × mid-height
  of the storey / total height, as the triangular profile of the console.
- **W− is W+ mirrored** (ticked): W− is the same wind from the right, on the right columns (windward) and the left
  ones (leeward), acting to the left. Untick it to give W− its own values and coefficient.

The table writes ordinary load rows (uniform, horizontal, on the columns of storey s and line 1 or the last line), so
ARCOPY reads them as any other load. If W+ or W− holds other rows (another type, other columns), the page says so and
keeps them until you change a value of the table.

### Records of the time history

In the step Analysis, set **Time-history analysis** to yes. Each record is a small card: the file, the time step of
the record, the scale factor and the unit of the values (g or m/s²).

- **+ El Centro** adds the El Centro record that comes with ARCOPY (`records/elcentro.txt`, in g, every 0.02 s): it
  is in the page, so no file has to be chosen. The example project uses it.
- **+ your record**, then **Choose file…**: the name of the file goes in the card, and the page keeps the file to send
  it with the project. Write the time step and the unit of your record: the file holds only the values.
- Under each record, the page says what ARCOPY will read: the number of values, the duration (time step × values),
  and the peak with its time, in the unit of the record (and in m/s² when it is in g), with the scale factor. A file
  that ARCOPY cannot read (a header line, a different number of values on some lines) is shown at once, with the
  line.

A batch run reads the records from the disk: a file of yours next to the project file, written by its name;
`records/elcentro.txt` from the folder of ARCOPY.

The figures settings of the project file have no step: the page keeps them as they are in the file you open.
Every input, with its limits and clause, is listed in the [project file reference](project-file-reference.md).

## The quick check

Under the drawing, **Quick results** shows the deformed shape, N, V, M, the reactions of each load case and the
modes with their periods. Two switches show or hide the numbers and the dimensions.

The quick check uses the elastic model of ARCOPY: transformed sections with each member's own E and Es, walls as
two diagonal braces, masses from the loads. It is solved in the browser in a few milliseconds. On the example and
on a project that uses every input it gives the same member forces and reactions as OpenSees, and the same masses
and periods as ARCOPY (see [What the checks prove](verification.md)).

> **The quick check is not the Eurocode analysis.** It is a linear elastic analysis of the load cases, made to
> see the frame and to catch input mistakes early. The Eurocode 2 checks, the combinations, the response spectrum
> and time-history analyses, the EC8 checks and the retrofit search run only in ARCOPY (Python and OpenSeesPy).
> Never use the quick results for design.

## The check of the project file

The page checks the project file with the same rules and the same messages as ARCOPY, word for word:

- a problem is shown under its field and in the step Run;
- the file is not downloaded until every problem is corrected;
- a name that ARCOPY does not know (for example a misspelled key) is a warning, as in ARCOPY;
- a file that you open is checked as it is, and the step Run shows what ARCOPY would say about it.

Some checks need the whole frame (names that must exist, loads inside the frame, the cover against the section
size). ARCOPY makes them at the start of a run; the page makes most of them as you type.

## The step Run

### The page opened from the disk

A page opened as a file (or the online copy) builds and checks the project but cannot run ARCOPY. Its step Run says
so and how to go on:

1. Start ARCOPY Studio: double-click `Start ARCOPY Studio` in the folder `ARCOPY Studio` (or `python main.py --server`
   there). The step Run of the page opened from the disk shows whether ARCOPY Studio is running on this computer.
2. **Continue in ARCOPY Studio** opens `http://127.0.0.1:8765` with your project in the link (the project file
   exactly as Download writes it, and the record files chosen in the page; compressed). In the online copy it opens a
   new tab.
3. ARCOPY Studio asks **Open the project you brought?** (Undo brings its own project back), then shows the step Run.
   When it already has the same project it goes straight to Run. The link is used once.

Next time, start ARCOPY Studio first and build the project there from the beginning.

Without ARCOPY Studio you can still:

- **Download `<name>.json`**: it saves the project file in your Downloads folder. Put it next to `main.py` and run
  `python main.py <name>.json` (or type its name at the first question in Spyder). The run folder takes the name of
  the file. To read its results in the page, run it in batch mode (`--batch --out FOLDER`) and open the `results.json`
  of the folder: a run made in the console with questions writes no `results.json`.
- **Copy as YAML** copies the same project as YAML text.

### Run ARCOPY from the page

Start ARCOPY Studio: on Windows double-click `Start ARCOPY Studio.bat` in the folder `ARCOPY Studio`. It finds the
Python of the conda environment `arcopy` (made at the install), starts ARCOPY Studio and keeps its window open; when it
cannot find the environment, it prints the commands to make it. By hand, from the Anaconda Prompt or a terminal (not
from the Spyder console), in that folder:

```
python main.py --server
```

The page opens at `http://127.0.0.1:8765`. The server answers only this computer. Stop it by closing its window, or
with Ctrl+C. Started a second time while it runs, it opens the page of the one that runs, on a new project (the project of the
other tab is kept: Restore it), and ends.
Options: `--port 8800` (another port), `--runs FOLDER` (where the runs are kept, default `runs` next to
`main.py`), `--no-browser` (do not open the browser); the launcher passes them on
(`"Start ARCOPY Studio.bat" --port 8800`). Another Python: set `ARCOPY_PYTHON` to its `python.exe`.

In the step Run:

1. If the project has a time history, the page sends the file of each record with the project. A record that is not
   in the page yet (a file of yours written by name, or opened with a project file) is asked here.
2. **Run ARCOPY** sends the project. ARCOPY checks it at once: a wrong or incomplete file is answered at once with
   ARCOPY's own messages, and nothing is run.
3. The runs are made one at a time. The page shows the 12 steps as they run, and the trial counter of the retrofit
   search. **Stop the run** stops it.
4. At the end the page shows the key numbers, the figures, the tables, the Word reports and a zip of everything,
   and a moment later opens the step Results by itself (when you are still in the step Run). The step Run keeps the
   summary; the button to the result pages opens them again.

Every run is kept in its own folder under `runs` (see [Output files](outputs.md#the-folders-of-the-server)).
Earlier runs are listed under **Earlier runs**.

## The step Results

The step Results has one page for each group of results. The pages are made from `results.json`, the file that a
batch run writes in its folder (see [Batch mode and results.json](batch-and-results.md)). With the server, choose
the run at the top (earlier runs too). Without the server, use **Open a results.json…** (or **Open…**) and choose
the `results.json` of a run folder.

| Page | What it shows |
|---|---|
| Overview | The key numbers, each with the file and the cell it comes from. |
| Static | The storey drift ratio of every static combination (one in colour), and the table of the combination. |
| EC2 checks | The utilisation η of every member on the frame: before the retrofit (static, seismic) and after it; ARCOPY's verdict; the table. |
| Walls | The existing walls: the rules of their bars not met, the largest shear utilisation of the panels with VEd and VRd, and the tables of `wall_checks.xlsx` (bars, panels, shear in every combination, data). |
| Modal | Periods, effective modal masses, the shape of each mode on the frame. |
| Response spectrum | The elastic and the design spectrum with the modes on it, the base shear of each mode and combined, the drifts ds = q·de. |
| EC8 checks | Damage limitation and θ of each storey, the drift check, strong columns and weak beams on the frame. |
| Time history | Roof displacement and base shear in time for each record, the peak storey drifts. |
| Performance | ARCOPY's performance summary, with the members on the frame. |
| Retrofit | The chosen strategy on the frame (walls, jackets, final η), the best strategies with their costs, cost against drift utilisation of every strategy checked, the smart search, the jackets and the walls. |
| Report and files | The Word reports, the zip, the project as run, every table of the run. |

A page whose results are not in the run is greyed out (for example, Time history when the project has no
records).
Every number on these pages is a cell of a file of the run. Move the mouse on a member, a point or a bar to read
its values.

When `results.json` is opened from the disk, the page has every number and table, but not the figures and the
Word reports: they stay in the run folder, and the page lists their names.

<!--
Screenshots to add when the design of the page is final (in docs/images/, about 1400 px wide):
1. The page at the start: the ten steps on their ring, then step Design data, then Geometry with the frame of one storey and one bay.
2. New frame… dialog.
3. Step Materials with the list of concretes and steels.
4. Step Sections: Define sections, Assign sections, the box of a clicked member, the table of every member, colours in the drawing.
5. Step Walls: a wall panel added by clicking the drawing.
6. Step Loads: the loads defined and assigned to the beams, the wind per storey, the other loads, the load groups and a user combination.
7. Step Analysis with the help of one field open (unit, limits, clause).
8. Quick results: bending moment M of load case G, then the first mode.
9. A problem in the project file: the message under the field and in the step Run.
10. Step Run without the server: download and YAML.
11. Step Run with the server: the 12 steps in progress, then the key numbers and the figures.
12. Step Results, one screenshot per page: Overview, Static, EC2 checks, Modal, Response spectrum, EC8 checks,
    Time history, Performance, Retrofit, Report and files.
13. A value read with the mouse on a member (tooltip).
-->
