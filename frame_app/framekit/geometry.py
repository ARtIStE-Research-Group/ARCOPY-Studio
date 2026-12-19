from framekit.data_models import Geometry
from framekit.input_helpers import ask_int, ask_float


# ============================================================
# INPUT
# ============================================================
def _ask_storey_heights(nf):
    """One height for all storeys, or one height per storey (ground storey first)."""
    import re
    while True:
        s = input("Interstorey height [m] (one value for all storeys, or one value per storey from the ground storey "
                  "up, separated by spaces or ;): ").strip()
        parts = [p.strip(",") for p in re.split(r"[;\s]+", s) if p.strip(",")]
        try:
            hs = [float(p.replace(",", ".")) for p in parts]
        except ValueError:
            print("❌ Please enter numbers, separated by spaces or ; (for example 4.5 3.2 3.2).")
            continue
        if len(hs) not in (1, nf):
            print(f"❌ Give one value, or {nf} values (one per storey).")
            continue
        if any(h < 0.01 for h in hs):
            print("❌ Every interstorey height must be >= 0.01 m.")
            continue
        return hs * nf if len(hs) == 1 else hs


def ask_geometry():
    nf = ask_int("Number of storeys: ", 1, None)
    hs = _ask_storey_heights(nf)
    nb = ask_int("Number of bays: ", 1, None)

    bay_lengths = []
    for i in range(nb):
        bay_lengths.append(
            ask_float(f"Span of bay {i+1} [m]: ", min_val=0.01, allow_zero=False)
        )

    return Geometry(nf, None, nb, bay_lengths, storey_heights=hs)


# ============================================================
# GEOMETRY GENERATION
# ============================================================
def generate_nodes(geom: Geometry):
    nodes = {}
    nid = 1

    for f in range(geom.num_floors + 1):
        y = geom.level_y(f)
        x = 0.0

        for L in geom.bay_lengths:
            nodes[nid] = (x, y)
            nid += 1
            x += L

        nodes[nid] = (x, y)
        nid += 1

    return nodes


def generate_elements(geom: Geometry):
    elems = {}
    eid = 1
    nfp = geom.num_bays + 1

    # Columns
    for f in range(geom.num_floors):
        for b in range(nfp):
            ni = f * nfp + b + 1
            nj = ni + nfp
            elems[eid] = (ni, nj, "column")
            eid += 1

    # Beams
    for f in range(1, geom.num_floors + 1):
        start = f * nfp + 1
        for b in range(geom.num_bays):
            elems[eid] = (start + b, start + b + 1, "beam")
            eid += 1

    return elems


def node_id_at(geom: Geometry, floor: int, grid_x: int):
    nfp = geom.num_bays + 1
    return floor * nfp + grid_x + 1