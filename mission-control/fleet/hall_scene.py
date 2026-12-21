"""Shared metre-scale set and kinematic poses for Three.js and Isaac Sim (Y up here)."""

from math import atan2, pi
from hall_layout import BAYS, DOCKS, TRACKS, world, traffic

INK = '1b2c3b'
STEEL = '526b7a'
ALU = 'b7c9cd'
WHITE = 'ebf1ef'
BLUE = '176598'
TEAL = '058588'
GOLD = 'ffba27'
ORANGE = 'f47722'
GREEN = '21eab5'
RED = 'ff4144'


def layout():
    parts = {
        'floor': [],
        'fork': [],
        'worker': [],
        'leg': [],
        'arm': [],
        'carton': [],
        'run': [],
        'stop': [],
        'head': [],
        'tray': [],
    }

    def add(color, x, y, z, w, h, d, kind='box'):
        group.append([color, x, y, z, w, h, d, kind])

    group = parts['floor']
    add(INK, 0, -0.24, 0, 24, 0.42, 16)
    add('84989e', 0, -0.035, 0, 23.95, 0.07, 15.95)
    for z in range(-7, 8, 2):
        add('647881', 0, 0.001, z, 23.9, 0.002, 0.012)
    for x in range(-11, 12, 2):
        add('647881', x, 0.001, 0, 0.012, 0.002, 15.9)
    # Corrugated wall, strip glazing, columns and overhead utilities.
    add('bacbd1', 0, 2.65, -7.92, 24, 5.3, 0.15)
    add(STEEL, 0, 0.58, -7.8, 24, 1.16, 0.16)
    for x in range(-11, 12, 2):
        add(INK, x, 3.8, -7.81, 1.92, 1.62, 0.12)
        for dx in (-0.45, 0.45):
            add('a3dbeb', x + dx, 3.8, -7.73, 0.83, 1.43, 0.06)
    for x in range(-12, 13, 4):
        add(STEEL, x, 2.7, -7.5, 0.23, 5.4, 0.26)
        add(GOLD, x, 0.55, -7.5, 0.27, 1.1, 0.29)
        add(WHITE, x, 4.96, -7.21, 2.8, 0.08, 0.14)
    for y, c in [(5.3, INK), (2.65, RED), (2.45, STEEL)]:
        add(c, 0, y, -7.35, 24, 0.12, 0.12, 'X')
    for sign in (-1, 1):
        # Side stores. Open front and sides for the operator camera.
        for z in (-4, 0, 4):
            for y in (0.28, 1.48, 2.68):
                add(ORANGE, sign * 10.35, y, z, 1.34, 0.13, 3.94)
                for j in (-1, 0, 1):
                    if (j + z + sign) % 4 or y < 2:
                        add('bb8455', sign * 10.35, y + 0.51, z + j * 1.23, 1.12, 0.86, 1.08)
                        add('efcb8a', sign * 10.35, y + 0.52, z + j * 1.23, 1.14, 0.88, 0.092)
                        add(WHITE, sign * 9.78, y + 0.6, z + j * 1.23 + 0.28, 0.03, 0.21, 0.28)
        for z in (-6, -2, 2, 6):
            for x in (9.68, 11.02):
                add(BLUE, sign * x, 1.9, z, 0.13, 3.8, 0.13)
        for z in (-6.4, 6.4):
            add(GOLD, sign * 9.58, 0.47, z, 0.13, 0.94, 0.13, 'Y')
            add(INK, sign * 9.58, 0.7, z, 0.14, 0.14, 0.14, 'Y')
        add(GOLD, sign * 8.9, 0.005, 0, 0.06, 0.01, 14)
    for x, y in BAYS:
        x, z = world((x, y))
        sign = 1 if x > 0 else -1
        add(TEAL, x, 0.006, z, 1.2, 0.012, 1.15)
        add(INK, x + sign * 0.78, 0.4, z, 0.38, 0.8, 0.84)
        add(ALU, x + sign * 0.78, 0.82, z, 0.38, 0.06, 0.84)
        add(GREEN, x + sign * 0.575, 0.6, z, 0.04, 0.08, 0.58)
    for z in (-2.5, 0, 2.5):
        for side in (-0.54, 0.54):
            add(GOLD, 0, 0.006, z + side, 11, 0.008, 0.048)
        for i in range(-10, 11):
            add(WHITE, i * 0.5, 0.008, z, 0.22, 0.01, 0.036)
    for x in (-1.25, 1.25):
        for i in range(-13, 14):
            add(WHITE, x, 0.015, i * 0.29, 0.71, 0.008, 0.105)
    for x in (-2.5, 2.5):
        for dx in (-0.53, 0.53):
            add(ORANGE, x + dx, 0.014, 0, 0.055, 0.008, 9.1)
    for x in (-5, 0, 5):
        for z in (-3.75, 3.75):
            add(TEAL, x, 0.009, z, 1.17, 0.018, 1.17)
            for dx in (-0.54, 0.54):
                add(WHITE, x + dx, 0.022, z, 0.04, 0.01, 1.15)
        # Two levels of incoming totes and a vertical retrieval carriage.
        for dx in (-1.82, 0, 1.82):
            for z in (-6.54, -5.58):
                add(BLUE, x + dx, 1.25, z, 0.095, 2.5, 0.095)
        for y in (0.37, 1.31, 2.25):
            add(ORANGE, x, y, -6.06, 3.72, 0.1, 1.02)
        add(STEEL, x, 2.46, -5.35, 3.82, 0.13, 0.15)
        add(STEEL, x, 0.1, -5.35, 3.82, 0.13, 0.15)
        # Guarded three-zone roller line, process gantry and outbound shelves.
        for dx in (-0.47, 0.47):
            add(INK, x + dx, 0.56, 5.94, 0.09, 0.19, 3.4)
            add(GOLD, x + dx, 0.69, 5.94, 0.09, 0.07, 3.4)
            for z in (4.42, 5.94, 7.45):
                add(STEEL, x + dx, 0.27, z, 0.1, 0.54, 0.12)
            add(TEAL, x + dx, 1.07, 5.94, 0.19, 1.4, 0.84)
        for j in range(24):
            add(ALU, x, 0.6, 4.35 + 0.137 * j, 0.87, 0.119, 0.119, 'X')
        add(WHITE, x, 1.69, 5.94, 1.18, 0.35, 0.94)
        add(INK, x, 1.65, 6.42, 0.79, 0.18, 0.04)
        add(STEEL, x + 0.46, 2.0, 5.94, 0.06, 0.36, 0.06, 'Y')
        for z in (6.17, 7.51):
            for dx in (0.91, 1.85):
                add(BLUE, x + dx, 0.98, z, 0.08, 1.96, 0.08)
        for y in (0.37, 1.17):
            add(ORANGE, x + 1.38, y, 6.84, 0.98, 0.09, 1.45)
        add(STEEL, x - 0.95, 0.55, 5.85, 0.54, 1.1, 0.64)
        add(INK, x - 0.95, 1.23, 5.85, 0.57, 0.35, 0.21)
        add('42c9ec', x - 0.95, 1.24, 5.96, 0.46, 0.25, 0.02)
    group = parts['head']
    add(GOLD, 0, 0, 0, 0.2, 0.3, 0.19)
    add(INK, 0, -0.13, -0.25, 0.51, 0.06, 0.54)
    for key, color in [('run', GREEN), ('stop', RED)]:
        group = parts[key]
        add(color, 0, 0, 0, 0.155, 0.23, 0.155, 'Y')
    group = parts['tray']
    add(STEEL, 0, 0.3926, 0, 0.32, 0.0848, 0.35)
    add(ALU, 0, 0.45, 0, 0.56, 0.03, 0.46)
    group = parts['carton']
    add('d89654', 0, 0.18, 0, 0.56, 0.36, 0.46)
    add('ffe0a1', 0, 0.182, 0, 0.07, 0.365, 0.465)
    add(WHITE, 0.15, 0.2, 0.232, 0.16, 0.092, 0.008)
    group = parts['fork']
    add(INK, 0, 0.24, -0.14, 0.68, 0.26, 1.03)
    add(GOLD, 0, 0.52, -0.44, 0.75, 0.55, 0.58)
    add(INK, 0, 0.55, -0.1, 0.41, 0.14, 0.31)
    add(INK, 0, 0.69, -0.21, 0.4, 0.34, 0.09)
    for side in (-1, 1):
        for z in (-0.48, 0.22):
            add(INK, side * 0.33, 0.18, z, 0.15, 0.36, 0.36, 'X')
            add(ALU, side * 0.33, 0.18, z, 0.16, 0.18, 0.18, 'X')
        for z in (-0.31, 0.24):
            add(INK, side * 0.31, 1, z, 0.056, 1.21, 0.06)
        add(STEEL, side * 0.25, 0.97, 0.39, 0.067, 1.87, 0.087)
        add(INK, side * 0.18, 0.14, 0.72, 0.095, 0.055, 0.7)
    add(GOLD, 0, 1.61, -0.04, 0.77, 0.09, 0.73)
    add(ORANGE, 0, 1.72, -0.23, 0.12, 0.13, 0.12, 'Y')
    add(INK, 0, 0.42, 0.42, 0.65, 0.16, 0.08)
    group = parts['worker']
    add(GOLD, 0, 1.126, 0, 0.402, 0.576, 0.279)
    for h in (1, 1.285):
        add(WHITE, 0, h, 0, 0.41, 0.065, 0.285)
    add('b67550', 0, 1.56, 0, 0.255, 0.295, 0.25, 'Y')
    add(GOLD, 0, 1.724, 0, 0.32, 0.148, 0.32, 'Y')
    add(GOLD, 0, 1.68, 0.04, 0.35, 0.037, 0.374, 'Y')
    add(INK, 0, 1.57, 0.118, 0.22, 0.076, 0.04)
    group = parts['leg']
    add(BLUE, 0, -0.385, 0, 0.162, 0.77, 0.18)
    add(INK, 0, -0.786, 0.045, 0.173, 0.135, 0.267)
    group = parts['arm']
    add(BLUE, 0, -0.22, 0, 0.12, 0.54, 0.152)
    add('b67550', 0, -0.57, 0, 0.113, 0.16, 0.129)
    return dict(parts=parts, docks={k: world(v) for k, v in DOCKS.items()})


def poses(s):
    # object ID -> [template, x, height, z, yaw, pitch]. Job IDs follow parts across stations.
    out = {}
    t = s['tick']
    for r in s['robots']:
        x, z = world(r['pos'])
        dx, dy = r.get('heading', (1 if r['home'][0] == 0 else -1, 0))
        angle = atan2(-dy, dx)
        cell = tuple(r['pos'])
        floor = 0.012 if cell in BAYS else 0.018 if cell in DOCKS.values() else 0
        out[r['name']] = ['revf2', x, floor, z, angle, 0]
        if r['loaded']:
            out['tray' + r['name']] = ['tray', x, floor, z, angle, 0]
            out[f'job{r["job"]}'] = ['carton', x, floor + 0.465, z, angle, 0]
    for name, pos in traffic(t):
        x, z = world(pos)
        if name.startswith('fork'):
            out[name] = ['fork', x, 0.016, z, 0 if name == 'fork1' else pi, 0]
            continue
        _, half, offset = TRACKS[name]
        leg, phase = divmod(t + offset, half)
        angle = pi if leg % 2 else 0
        out[name] = ['worker', x, 0.02, z, angle, 0]
        swing = 0.42 * (-1) ** t if 0 < phase < 6 else 0
        for side in (-1, 1):
            for kind, h, w, a in [('leg', 0.875, 0.103, swing), ('arm', 1.36, 0.267, -swing)]:
                out[f'{name}_{kind}_{side}'] = [kind, x + side * w, 0.02 + h, z, angle, a * side]
    for name, line in s['plant']['lines'].items():
        x = world(DOCKS[name])[0]
        for i in range(line['stock']):
            out[f'raw{name}_{i}'] = ['carton', x + (i % 4 - 1.5) * 0.9, 0.43 + 0.94 * (i // 4), -6.04, 0, 0]
        # Index to the next retrieval slot as the stock changes.
        slot = max(0, line['stock'] - 1)
        out['head' + name] = ['head', x + (slot % 4 - 1.5) * 0.9, 0.61 + 0.94 * (slot // 4), -5.35, 0, 0]
        for i in range(line['rack']):
            out[f'out{name}_{i}'] = ['carton', x + 1.38, 0.42 + 0.8 * (i // 2), 6.51 + 0.68 * (i % 2), 0, 0]
        stopped = line['fault'] or s['plant']['analysis']['machines'][name]['stop']
        out['lamp' + name] = ['stop' if stopped else 'run', x + 0.46, 2.21, 5.94, 0, 0]
        for i, j in enumerate(line['queue']):
            out[f'job{j}'] = ['carton', x - 0.83, 0.36 * i, 4.62, 0, 0]
        for i, j in enumerate(line['belt']):
            if j:
                out[f'job{j}'] = ['carton', x, 0.665, 4.78 + i * 1.16, 0, 0]
    return out
