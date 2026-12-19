# Example: point load at a position, live loads as pattern loading and roof snow

A 4-storey, 4-bay RC frame (storey height 3.2 m, bays of 5.0 m, EN 1998-3, KL2, concrete fck = 20 MPa, bars of fyk = 400 MPa) that shows the
three load features of ARCOPY 2.0.0. It is not a verified case: it is there to show how the features are written in a project
file and what ARCOPY and the page make of them.

## The loads

| Load case | What it is | Where |
|---|---|---|
| `G` | permanent, G2: 25 kN/m on the floors 1 to 3, 18 kN/m on the roof | all beams |
| `G` (second row) | a **point load** of 40 kN, down, at **30 % of the span** from the left end of the beam | beam of floor 2, bay 2 |
| `live01` | live load, category A: 10 kN/m | floors 1 to 3, bays 1 and 3 |
| `live02` | live load, category A: 10 kN/m | floors 1 to 3, bays 2 and 4 |
| `SNOW` | **roof snow**, snow category `snow_low` (altitude up to 1000 m): 1.5 kN/m | roof beams, all bays |
| `W+`, `W-` | wind, per storey, on the windward columns | |

The row of the point load is

```json
{"type": "point", "direction": "Z-", "value": 40, "applied_to": "beams", "floors": 2, "bays": "2", "position": 30}
```

`position` is the place of the load as a percentage of the span, from the left end of a beam (from the bottom of a column). In
the page, the point-load tool of the step Loads has the cell **Position**.

## What ARCOPY makes of it

- With two live cases and a code (EN 1990) ARCOPY makes the group `Q_LIVE`, a **Range Add** of `live01` and `live02`
  (pattern loading: each case counts only where it makes a result larger), and uses it as Q. `Q_LIVE` is also a
  combination of its own (combination 22). The seismic mass takes both cases together with ψ2 = 0.3 (`Q_LIVE_SEISM`, a Linear Add).
  The file defines no groups; to add the two cases together instead, write `"load_groups": {"automatic": false}`.
- The snow is an action of its own, with the ψ of its category in the code: ψ0 = 0.5, ψ1 = 0.2, ψ2 = 0 (EN 1990 Table A1.1,
  altitude up to 1000 m). It leads in `ULS_S_leading_*` (1.5 SNOW with 1.05 Q_LIVE) and accompanies the other actions with ψ0
  (`ULS_Q_leading_*`: 1.5 Q_LIVE with 0.75 SNOW).
- There are 23 combinations: for each wind direction the ULS and SLS combinations with the live load, the snow and the wind
  leading in turn, `ULS_W±_leading_Gfav`, then `SLS_quasi_perm` (the seismic mass), `Q_LIVE` and `Q_LIVE_SEISM`.

## Run it

From the repository root:

```
python main.py examples/loads_snow_pattern/project.json --batch --out my_run
```

or open `project.json` in ARCOPY Studio (**Open a project file**) and look at the step Loads: the point load is drawn at 30 % of the
span, the groups part says that Q is a Range Add, and the list **Combinations made by ARCOPY** has the 23 combinations. The
run takes less than a minute (no response spectrum, no time history and no retrofit are switched on).

## Reference results

`reference_results/modal_periods.csv` has the three periods of the run, T1 = 0.9638 s, T2 = 0.3551 s and T3 = 0.2222 s (cracked
stiffness factor 0.5, mass SW + G + 0.3 × (live01 + live02), the snow with ψ2 = 0); `reference_results/story_drifts.csv` has the
storey drifts of the 23 combinations. Both were made with ARCOPY 2.0.0 (Python 3.13, OpenSeesPy 3.8); the page gives the same
periods and drifts in its quick analysis.
