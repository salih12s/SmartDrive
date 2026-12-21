"""Time-expanded A* with exclusive service docks and private charge bays."""

from functools import lru_cache
from heapq import heappop, heappush
import math

PITCH = 1.25
SECONDS = 4
HORIZON = 72
DIAMETER = 0.90  # 0.858 m swept RevF1 disk plus clearance
BAYS = ((0, 1), (6, 2), (0, 3))
DOCKS = dict(A=(1, 0), B=(3, 0), C=(5, 0), X=(1, 4), Y=(3, 4), Z=(5, 4))
AISLES = {(x, y) for y in (1, 2, 3) for x in range(1, 6) if y != 2 or x % 2}
CELLS = AISLES | set(DOCKS.values()) | set(BAYS)


@lru_cache(maxsize=8192)
def separation(a, b, c, d):
    """Closest simultaneous approach along two linear moves during one tick."""
    x, y = a[0] - c[0], a[1] - c[1]
    u, v = b[0] - d[0] - x, b[1] - d[1] - y
    t = max(0.0, min(1.0, -(x * u + y * v) / (u * u + v * v or 1)))
    return math.hypot(x + t * u, y + t * v) * PITCH


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def route(home, source, target, reservations, closed, *, eco=False, aisles=AISLES, diameter=DIAMETER):
    """Reserve both services and the return path before leaving home.

    A state includes time, so a blocked approach can wait at an earlier cell.
    Each service takes two stationary ticks. Other charge bays are never transit cells.
    """
    goals = (source, source, source, target, target, target, home)
    cells = (aisles - set(closed)) | {home, source, target}
    start = (0, home, 0)
    frontier = [(0, start)]
    # A move costs roughly three idle ticks in the battery model. At a fixed
    # (time, position, service phase), only the path with fewer moves matters.
    moves = {start: 0}
    parent = {start: None}
    actions = {}
    while frontier:
        _, state = heappop(frontier)
        t, p, k = state
        if k == 7:
            path = []
            while parent[state] is not None:
                path.append([*state[1], actions[state]])
                state = parent[state]
            return path[::-1]
        if t >= HORIZON:
            continue
        if k in (1, 2, 4, 5):
            options = [(p, k + 1, {1: 'inspect', 2: 'load', 4: 'unload', 5: 'deliver'}[k])]
        else:
            x, y = p
            options = [
                (q, k + int(q == goals[k]), 'wait' if q == p else 'move')
                for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1), p)
                if q in cells
            ]
        for q, j, action in options:
            nxt = t + 1, q, j
            count = moves[state] + int(q != p)
            if nxt in parent and (not eco or moves[nxt] <= count):
                continue
            if any(separation(p, q, a, b) < diameter for a, b in reservations.get(t, ())):
                continue
            remaining = 0 if j == 7 else distance(q, goals[j])
            remaining += sum(distance(a, b) or 1 for a, b in zip(goals[j:], goals[j + 1 :]))
            if eco:
                travel = 0 if j == 7 else distance(q, goals[j])
                travel += sum(distance(a, b) for a, b in zip(goals[j:], goals[j + 1 :]))
                remaining += 2 * (count + travel)
            moves[nxt] = count
            parent[nxt] = state
            actions[nxt] = action
            heappush(frontier, (t + 1 + remaining, nxt))
    return None


def reserve(table, position, path):
    a = tuple(position)
    for t, (x, y, _) in enumerate(path):
        b = x, y
        table.setdefault(t, []).append((a, b))
        a = b
