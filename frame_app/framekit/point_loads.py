"""Point loads on a member (beam or column), placed by a position along its length.

A point load on a member is a Load with load_type 'point', an element and a
position: the fraction (0 to 1) of the member length measured from the start
node of the member. A beam starts at its left end and a column at its bottom
end. In the project file and in the web page the position is written as a
percentage of the span (0 to 100 %, from the left).

A point load at 0 % or at 100 % acts on a node of the member; the programs
treat it as a nodal load. A point load on a node (Load with node) is unchanged.

The sections along a member where N, V and M are evaluated always include the
position of every point load of the model, with the shear and the moment just
before and just after the load, so the peak moment under the load is not
missed whatever the number of sections.
"""

EPS = 1e-9
_STATIONS = {}                    # member -> sorted positions (fractions) of its point loads, 0 < position < 1


def is_member_point(Ld):
    """True for a point load placed on a member."""
    return Ld.load_type == "point" and Ld.element is not None


def position_of(Ld):
    """Position of a point load on a member, as a fraction of the length from its start node."""
    if Ld.position is None:
        raise ValueError(f"point load on member {Ld.element}: its position along the member is missing "
                         f"(percentage of the span from the left, 0 to 100).")
    xi = float(Ld.position)
    if not (-EPS <= xi <= 1.0 + EPS):
        raise ValueError(f"point load on member {Ld.element}: position {xi * 100:g} % is outside 0 to 100 %.")
    return min(1.0, max(0.0, xi))


def end_node(Ld, elements):
    """Node of the member where a point load at 0 % or 100 % acts, None for a point inside the span."""
    xi = position_of(Ld)
    ni, nj, _ = elements[Ld.element]
    if xi <= EPS:
        return ni
    if xi >= 1.0 - EPS:
        return nj
    return None


def register_stations(cases):
    """Remember the positions of all point loads of the model (cases: dict case -> loads, or a list of loads),
    so that every load case and every combination uses the same sections along a member."""
    _STATIONS.clear()
    groups = cases.values() if isinstance(cases, dict) else [cases]
    for loads in groups:
        for Ld in loads or []:
            if is_member_point(Ld) and Ld.position is not None:
                xi = float(Ld.position)
                if EPS < xi < 1.0 - EPS:
                    _STATIONS.setdefault(int(Ld.element), set()).add(round(xi, 12))


def stations_for(eid):
    return sorted(_STATIONS.get(int(eid), ()))


def station_x(xg, yg):
    """Distance of each section from the start node of its member [m], from the section coordinates."""
    import numpy as np
    xg = np.asarray(xg, dtype=float)
    yg = np.asarray(yg, dtype=float)
    return np.hypot(xg - xg[0], yg - yg[0])
