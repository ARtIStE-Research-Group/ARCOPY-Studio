# ARCOPY Studio (engine of release 2.0.0) vs SAP2000 v24.2.0 - 4-storey, 4-bay RC frame (F4-4B)

Date: 2026-12-16

## Test frame
- 4 storeys x 3.2 m, 4 bays x 5.0 m, planar RC frame, `elasticBeamColumn` elements, 36 members.
- Beams 300x500 (4O16 top and bottom). Columns 350x350 (storeys 1-2) and 300x300 (storeys 3-4). Concrete fck 20 MPa, E 28000 MPa.
- Loads: G 25 kN/m (18 on roof), Q 10 kN/m (5 on roof), wind W+/W-. Seismic: EC8 type 1, soil B, ag 0.25 g, q 1.5. Time history: El Centro, dt 0.02 s, 1560 steps, Rayleigh damping 5 % on modes 1-3.
- Retrofit (found by Studio, Bayesian budget 40 and screening search, same result): 3 wall panels of 150 mm in storeys 1-3 (bay 2 / mirror bay 3), jacketing of 22 members (30 MPa concrete, B450C). Cost 42,774.43 EUR.

## What was compared
SAP2000 received exactly the same geometry, member A and I (kf 1.0 for static, kf 0.5 for seismic), loads, joint masses, design spectrum and accelerogram as Studio used. So the comparison verifies the analysis engine and the model translation. It does not verify the EC2/EC8 formulas.

## Results (SAP2000 against ARCOPY Studio)
| Analysis | Values compared | Largest difference |
|---|---|---|
| Baseline static (20 cases and combinations) | 25,260 (N, V, M, displacements, reactions) | N 5.0e-4 kN, V 5.0e-4 kN, M 5.0e-5 kNm, ux 5.0e-4 mm |
| Baseline modal | T1/T2/T3 = 0.97144 / 0.35434 / 0.22400 s | relative 6e-7; mass ratios equal; MAC 1.000000 |
| Baseline response spectrum (CQC 5 %) | base shear 558.766 kN | 1.9e-7 relative; member forces 4.9e-4 on 235 kN |
| Baseline linear time history | 1560 steps, 25 joints | roof peak 0.153019 m vs 0.153019 m, history diff 5e-7 m; base shear peak 1089.905 kN, diff 5e-4 kN |
| Retrofitted static (24 cases and combinations) | 30,456 | N 5.0e-4 kN, V 5.0e-4 kN, M 5.0e-5 kNm |
| Retrofitted modal | T1/T2/T3 = 0.21697 / 0.11433 / 0.05016 s | relative 4e-6; MAC 1.000000 |
| Retrofitted lateral force pattern E | storey displacements | 4.8e-4 mm on 9.83 mm |

The differences are the rounding of SAP2000's exported tables (6 significant digits). An independent NumPy solver gave the same numbers as OpenSees to 1e-11.

## Retrofit checks
- Studio replay of the retrofitted model and of the EC2 member assessment reproduces its own stored results exactly (max difference in utilization 0.0).
- Wall brace pair stiffness equals G*tw*L/h (ratio 1.000000). Jacket extra self weight equals rho*g*dA. Wall self weight 176.58 kN for 3 panels.
- EC2 shear of the governing member (jacketed 450x450, utilization 0.9998): hand VRd,c = 108.239 kN and VRd,s = 106.002 kN, same as Studio.
- Before / after: members failing EC2 under seismic combinations 32 of 36 (max utilization 2.923) -> 0 (max 0.9998). EC8 damage-limitation drift utilization 1.246 -> 0.2316. T1 0.971 s -> 0.217 s. Walls carry about 93 % of the storey-1 lateral force.

## Limits
- Shear resistance is taken as max(VRd,c; VRd,s) with theta = 45 degrees, and the stirrup spacing outside the critical zone is used for the member check. These are modelling choices in the code, not errors.
- The retrofit stops at utilization 0.9998, just under 1.
- One planar frame and one retrofit type (walls and jacketing) were tested. Nonlinear, 3D and other retrofit techniques are not covered.
- SAP2000 and Studio share the same input section properties, so section property calculation was checked by hand only (jacketed sections within 4-10 % of the gross rectangle).

Files: see `README.md` of this folder. `f44_results/` holds only the CSV tables exported by SAP2000; SAP2000 is commercial software of Computers and Structures, Inc., it is not distributed here, and its model and work files are not published (they can hold licence data).
