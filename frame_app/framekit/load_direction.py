"""The direction of a load in the project file (14 December 2026).

A load row gives its direction and the size of the load:
    Z-  down (towards -z),   Z+  up,   X+  to the right (towards +x),   X-  to the left.
The value (and w1, w2 of a triangular load) is the size of the load, 0 or more, in that direction. z is the vertical
axis of the frame (up), x the horizontal axis in its plane (to the right).

Files written before: "vertical" with a signed value (positive up) or "horizontal" (positive to the right); a row
without a direction is "vertical". ARCOPY still reads them, and writes the new form (a triangular load that changes
side along the member, w1 and w2 of opposite signs, keeps the old form: one direction cannot hold it).

Inside ARCOPY (data_models.Load) a load keeps its axis, "vertical" or "horizontal", and a signed value (positive up,
positive to the right), as OpenSees takes it.
"""

DIRECTIONS = ("Z-", "Z+", "X+", "X-")              # down, up, right, left: the value is the size of the load
OLD_DIRECTIONS = ("vertical", "horizontal")         # files before 14 December 2026: signed values
ALL_DIRECTIONS = DIRECTIONS + OLD_DIRECTIONS
AXIS = {"Z-": ("vertical", -1.0), "Z+": ("vertical", 1.0), "X+": ("horizontal", 1.0), "X-": ("horizontal", -1.0),
        "vertical": ("vertical", 1.0), "horizontal": ("horizontal", 1.0)}
TEXT = {"Z-": "Z- (down)", "Z+": "Z+ (up)", "X+": "X+ (right)", "X-": "X- (left)"}


def clean(direction):
    """'z -', 'Z−' (minus sign), 'Vertical' -> 'Z-', 'Z-', 'vertical'; None when it is not a direction."""
    s = str(direction).strip().replace("−", "-").replace("–", "-").replace(" ", "")
    if s.upper() in DIRECTIONS:
        return s.upper()
    if s.lower() in OLD_DIRECTIONS:
        return s.lower()
    return None


def is_new(direction):
    return direction in DIRECTIONS


def to_internal(direction, *values):
    """(direction of the file, its values) -> (axis, signed values): ('Z-', 25) -> ('vertical', -25)."""
    axis, sign = AXIS[direction]
    return (axis,) + tuple(None if v is None else sign * float(v) for v in values)


def to_file(axis, *values):
    """(axis, signed values) -> (direction, sizes) in the new form: ('vertical', -25) -> ('Z-', 25). A load that
    changes side (values of both signs) cannot be written with one direction: (axis, the signed values)."""
    vals = [float(v) for v in values if v is not None]
    neg, pos = any(v < 0 for v in vals), any(v > 0 for v in vals)
    if neg and pos:
        return (axis,) + tuple(values)
    if axis == "vertical":
        d = "Z-" if neg or not pos else "Z+"            # a load of 0 is written Z-, as the loads of gravity
    else:
        d = "X-" if neg else "X+"
    return (d,) + tuple(None if v is None else abs(float(v)) + 0.0 for v in values)


def text(direction):
    return TEXT.get(direction, direction)
