"""Metric floor planner and scheduled factory traffic for the Isaac shift."""

from functools import lru_cache
import heapq
import math

from shift_control import DOCKS

# Planar collision boxes from the RevF1 factory, in metres.
FIXED = (
    (0.95, 0.75, 0.42, 2.30),
    (2.60, 0.75, 0.42, 2.30),
    (-2.45, 0.85, 0.75, 0.72),
    (-3.60, 2.05, 0.52, 0.85),
)
SUPPORTS = tuple((x, y + 0.63, 0.4, 0.18) for name, (x, y) in DOCKS.items() if name != 'D')


def clearance(point, box):
    x, y = point
    a, b, w, h = box
    return math.hypot(max(0.0, abs(x - a) - w / 2), max(0.0, abs(y - b) - h / 2))


def clear(point, obstacles):
    x, y = point
    return abs(x) < 3.96 and abs(y) < 2.96 and all(clearance(point, box) > 0.46 for box in obstacles)


def segment(a, b, boxes):
    n = max(1, math.ceil(math.dist(a, b) / 0.035))
    return all(
        clear((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n), boxes) for i in range(n + 1)
    )


@lru_cache(maxsize=64)
def route(start, goal, traffic=()):
    boxes = FIXED + SUPPORTS + traffic
    if segment(start, goal, boxes):
        return (goal,)
    # A* on 10 cm cells. Keep the exact dock coordinates at both ends.
    src, dst = [tuple(round(v * 10) for v in p) for p in (start, goal)]

    def xy(cell):
        if cell == src:
            return start
        if cell == dst:
            return goal
        return cell[0] / 10, cell[1] / 10

    queue = [(0.0, 0.0, src)]
    cost, parent = {src: 0.0}, {}
    while queue:
        _, g, cell = heapq.heappop(queue)
        if g > cost[cell]:
            continue
        if cell == dst:
            path = [goal]
            while cell != src:
                cell = parent[cell]
                path.append(xy(cell))
            points = []
            while len(path) > 1:
                i = next(i for i in range(len(path) - 1) if segment(path[-1], path[i], boxes))
                points.append(path[i])
                path = path[: i + 1]
            return tuple(points)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            neighbor = cell[0] + dx, cell[1] + dy
            value = g + math.hypot(dx, dy)
            if value >= cost.get(neighbor, math.inf) or not segment(xy(cell), xy(neighbor), boxes):
                continue
            parent[neighbor], cost[neighbor] = cell, value
            heapq.heappush(queue, (value + math.dist(neighbor, dst), value, neighbor))
    raise RuntimeError('no clear route')


def actors(t):
    # Pedestrian crosses the south lane. A forklift pulls out, dwells and returns.
    walk = (-0.95, min(-0.45, -3.15 + 0.72 * t), 0.32, 0.32)
    fork = (max(1.78, 3.5 - 0.65 * max(0, min(t - 1, 26 - t))), -1.02, 0.50, 0.52)
    return walk, fork
