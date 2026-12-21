"""V8 floor plan in planner cells. The forklift reverses along its dedicated track."""

from planner import HORIZON, PITCH

# The rounded RevF2 sweeps a 1.131 m circle. Keep the margin inside the 1.25 m grid.
DIAMETER = 1.18
BAYS = tuple((x, y) for y in (1, 3, 5) for x in (0, 10))
DOCKS = {k: (x, y) for keys, y in [('ABC', 0), ('XYZ', 6)] for k, x in zip(keys, (1, 5, 9))}
AISLES = {(x, y) for x in range(1, 10) for y in range(1, 6) if y % 2 or x in (1, 5, 9)}
TRACKS = dict(fork1=(3, 12, 2), fork2=(7, 14, 17), worker1=(4, 10, 13), worker2=(6, 11, 4))


def world(pos):
    return (pos[0] - 5) * PITCH, (pos[1] - 3) * PITCH


def traffic(tick):
    for name, (x, half, offset) in TRACKS.items():
        leg, t = divmod(tick + offset, half)
        y = min(t, 6)
        yield name, (x, 6 - y if leg % 2 else y)


def envelope(tick):
    for name, (x, y) in traffic(tick):
        for delta in (-0.52, 0, 0.52) if name.startswith('fork') else (0,):
            yield x, y + delta


def reservations(tick):
    points = [tuple(envelope(t)) for t in range(tick, tick + HORIZON + 1)]
    return {i: list(zip(a, b)) for i, (a, b) in enumerate(zip(points, points[1:]))}
