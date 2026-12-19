from framekit.data_models import ShearWall
from framekit.input_helpers import ask_yes_no, ask_int, ask_float


def ask_shear_walls(geom):
    walls = []
    print("\n--- Shear walls definition ---")
    print("Define a wall panel by: Story (1..num_floors) and bay (1..num_bays).\n")

    while ask_yes_no("Add a shear wall panel? (y/n): "):
        st = ask_int(f"Story number (1..{geom.num_floors}): ", 1, geom.num_floors)
        bay = ask_int(f"Bay number (1..{geom.num_bays}): ", 1, geom.num_bays)
        walls.append(
            ShearWall(
                bay_left=bay,
                bay_right=bay + 1,
                floor_bot=st - 1,
                floor_top=st
            )
        )

    return walls


def ask_shear_wall_section():
    print("\n--- Shear wall section properties ---")
    tw = ask_float("Wall thickness tw [mm] (e.g. 200): ", min_val=50.0, allow_zero=False)
    E_wall = ask_float("Wall E [MPa] (e.g. 30000 for C25/30): ", min_val=1000.0, allow_zero=False)
    density_wall = ask_float("Wall density [kg/m3] (e.g. 2500): ", min_val=100.0, allow_zero=False)
    return tw, E_wall, density_wall

def ask_shear_wall_reinforcement(tw_mm=None):
    """Bars of the existing walls (the same in every panel), or None when they are not known: the walls are then not
    checked (they still work as braces in the model). Defaults: those of the project file (2 curtains, cover 30 mm,
    4 ties per m² of 6 mm)."""
    from framekit.input_helpers import ask_float_def, ask_int_def
    from framekit.wall_checks import bars_fit_text
    print("\n--- Shear wall reinforcement (the same in every panel) ---")
    print("Vertical bars: longitudinal (z), spaced along the wall (x). Horizontal bars: straight along the wall (x), no "
          "hooks, spaced up the wall (z). Ties: across the thickness (y), linking the curtains.")
    if not ask_yes_no("Do you know the bars of the walls? (y/n): "):
        print("The walls are not checked (they still work as braces in the model).")
        return None
    while True:
        r = {
            "vertical_bar_mm": ask_float("Vertical bars: diameter [mm] (e.g. 12): ", min_val=5.0, max_val=40.0),
            "vertical_spacing_mm": ask_float("Vertical bars: spacing along the wall x [mm] (e.g. 200): ",
                                             min_val=40.0, max_val=1000.0),
            "horizontal_bar_mm": ask_float("Horizontal bars: diameter [mm] (e.g. 10): ", min_val=5.0, max_val=40.0),
            "horizontal_spacing_mm": ask_float("Horizontal bars: spacing up the wall z [mm] (e.g. 200): ",
                                               min_val=40.0, max_val=1000.0),
            "curtains": ask_int_def("Curtains across the thickness, 1 to 4 (2 = a mesh near each face) [2]: ", 2, 1, 4),
            "cover_mm": ask_float_def("Cover of the outer (horizontal) bars [mm] [30]: ", 30.0, 10.0, 100.0),
            "steel": None,
        }
        msg = bars_fit_text(r, tw_mm) if tw_mm else ""
        if not msg:
            if r["curtains"] >= 2:          # the ties link the curtains: none with one curtain
                r["ties_per_m2"] = ask_float_def("Ties across the thickness: number per m² of wall [4]: ", 4.0, 0.0, 25.0)
                r["tie_bar_mm"] = ask_float_def("Ties: diameter [mm] [6]: ", 6.0, 4.0, 20.0)
            else:
                r["ties_per_m2"], r["tie_bar_mm"] = 0.0, 6.0
            return r
        print(f"❌ {msg[0].upper()}{msg[1:]} Give the bars again.")
