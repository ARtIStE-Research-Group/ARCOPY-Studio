from dataclasses import dataclass

@dataclass
class Geometry:
    """Plane frame: storeys, bays and their dimensions [m].

    All storeys have the height ``floor_height``, unless ``storey_heights`` gives one height per
    storey (ground storey first). When the heights in ``storey_heights`` are all equal, the frame
    is stored as a uniform frame (``storey_heights`` = None), so it is computed exactly as before.
    With different heights ``floor_height`` is None: use the methods below, never floor_height.
    """
    num_floors: int
    floor_height: float | None
    num_bays: int
    bay_lengths: list
    storey_heights: list | None = None

    def __post_init__(self):
        hs = self.storey_heights
        if hs is None:
            return
        hs = [float(h) for h in hs]
        if len(hs) != int(self.num_floors):
            raise ValueError(f"{len(hs)} interstorey heights are given for {self.num_floors} storeys")
        if any(not (h > 0.0) for h in hs):
            raise ValueError("every interstorey height must be greater than 0")
        if all(h == hs[0] for h in hs):
            self.floor_height, self.storey_heights = hs[0], None
        else:
            self.floor_height, self.storey_heights = None, hs

    # ---- storey heights and levels (floor 0 = base, floor n = roof; storey s is between floors s-1 and s)
    @property
    def uniform(self) -> bool:
        """True when all storeys have the same height."""
        return getattr(self, "storey_heights", None) is None

    @property
    def heights(self) -> list:
        """Interstorey height of each storey [m], ground storey first."""
        if self.uniform:
            return [float(self.floor_height)] * int(self.num_floors)
        return list(self.storey_heights)

    def storey_height(self, s: int) -> float:
        """Height of storey s (1 = ground storey) [m]."""
        if self.uniform:
            return float(self.floor_height)
        return float(self.storey_heights[int(s) - 1])

    def level_y(self, f: int) -> float:
        """Elevation of floor f (0 = base) [m]."""
        if self.uniform:
            return f * self.floor_height
        return float(sum(self.storey_heights[:int(f)]))

    def storey_mid_y(self, s: int) -> float:
        """Elevation of the middle of storey s [m]."""
        if self.uniform:
            return (s - 0.5) * self.floor_height
        return 0.5 * (self.level_y(s - 1) + self.level_y(s))

    @property
    def total_height(self) -> float:
        """Height of the frame [m]."""
        if self.uniform:
            return self.num_floors * self.floor_height
        return self.level_y(self.num_floors)

    def sum_heights(self, storeys) -> float:
        """Total height of the given storeys [m]."""
        storeys = list(storeys)
        if self.uniform:
            return len(storeys) * self.floor_height
        return float(sum(self.storey_height(s) for s in storeys))

    @property
    def min_storey_height(self) -> float:
        return float(min(self.heights))

    def level_of_y(self, y: float, tol: float | None = None):
        """Floor (0..n) at elevation y, or None when y is not at a floor."""
        if tol is None:
            tol = 1e-6 * max(self.min_storey_height, 1.0)
        if self.uniform:
            f = int(round(y / self.floor_height))
            if abs(y - f * self.floor_height) > tol:
                return None
            return f if 0 <= f <= self.num_floors else None
        for f in range(int(self.num_floors) + 1):
            if abs(y - self.level_y(f)) <= tol:
                return f
        return None

    def height_phrase(self) -> str:
        """'interstorey height 3.00 m' or 'interstorey heights 4.00, 3.20 and 3.20 m from the ground storey up'."""
        if self.uniform:
            return f"interstorey height {float(self.floor_height):.2f} m"
        hs = [f"{h:.2f}" for h in self.storey_heights]
        return f"interstorey heights {', '.join(hs[:-1])} and {hs[-1]} m from the ground storey up"

    def heights_text(self, fmt: str = "{:.2f}") -> str:
        """'3.00 m' for a uniform frame, '4.00, 3.20, 3.20 m' otherwise."""
        if self.uniform:
            return fmt.format(float(self.floor_height)) + " m"
        return ", ".join(fmt.format(h) for h in self.storey_heights) + " m"

@dataclass
class Material:
    name: str
    E: float
    density: float

@dataclass
class Load:
    load_type: str
    value: float
    element: int | None = None
    node: int | None = None
    direction: str = 'vertical'
    w1: float | None = None
    w2: float | None = None
    position: float | None = None     # point load on a member: fraction of its length from its start node (left end of a beam, bottom of a column), 0 to 1

@dataclass
class FiberSection:
    b: float
    h: float
    cover: float
    top_bars: int
    top_bar_d: float
    bottom_bars: int
    bottom_bar_d: float

@dataclass
class ShearWall:
    bay_left: int
    bay_right: int
    floor_bot: int
    floor_top: int
    tw_mm: float | None = None   # own thickness; None = use the model default
    E_Pa: float | None = None    # own elastic modulus (new walls of another concrete); None = model default
    density: float | None = None  # own density [kg/m3]; None = model default

@dataclass
class EC2MaterialStrengths:
    fck: float
    fyk: float
    gamma_c: float
    gamma_s: float
    alpha_cc: float
    Es: float = 200000.0           # MPa, elastic modulus of the bars
    # bars of a jacket with another steel than the existing bars (None = the same steel)
    fyk_j: float | None = None
    gamma_s_j: float | None = None
    Es_j: float | None = None
