"""Provisional pitch geometry. No belt catalogue rating or output offset assumed known."""

from math import asin, atan2, cos, degrees, pi, sin, sqrt

R = 72 * 5 / (2 * pi)
r = 18 * 5 / (2 * pi)


def distance(length):
    a, b = 80, 200
    delta = R - r
    for _ in range(54):
        c = (a + b) / 2
        if 2 * sqrt(c * c - delta * delta) + pi * (R + r) + 2 * delta * asin(delta / c) < length:
            a = c
        else:
            b = c
    return c


def station(x, k):
    high = x * k > 0
    pitch = 540 if high else 470
    c = distance(pitch)
    dx = 110 if high else c
    dx *= k if x == 0 else (1 if x > 0 else -1)
    dz = sqrt(c**2 - dx**2)
    return x + dx, 100 + dz, c, pitch, degrees(pi - 2 * asin((R - r) / c))


def tangent(x, k):
    mx, mz, c, _, _ = station(x, k)
    a = atan2(mz - 100, mx - x)
    b = pi / 2 - asin((R - r) / c)
    return [(cos(a + t), sin(a + t)) for t in (b, -b)]


def bearing_cases(vertical, traction):
    """Bounding scenario at each pulley. Magnitudes in N, signed X,Z components."""
    delta = 12610 / r
    rows = []
    for slack in (100, 300, 600):
        for k in (-1, 1):
            mx, z, c, _, _ = station(435, k)
            ux, uz = (mx - 435) / c, (z - 100) / c
            sine = (R - r) / c
            along = (delta + 2 * slack) * sqrt(1 - sine**2)
            for direction in (-1, 1):
                # Upper tangent pulls back toward the motor. Reversing swaps tight/slack spans.
                across = direction * delta * sine
                fx, fz = along * ux - across * uz, along * uz + across * ux
                # Allow either sign of ground traction independently for a conservative envelope.
                for sign in (-1, 1):
                    ground = (sign * traction, vertical)
                    belt = (fx, fz)
                    outer = [(32 * b - 102 * g) / 50 for b, g in zip(belt, ground)]
                    inner = [-g - b - o for b, g, o in zip(belt, ground, outer)]
                    for b, g, o, i in zip(belt, ground, outer, inner):
                        if abs(b + g + i + o) > 1e-7 or abs(-32 * b + 102 * g + 50 * o) > 1e-7:
                            raise ArithmeticError("Bearing reaction balance")
                    rows.append(
                        {
                            "slack_N": slack,
                            "pitch_mm": station(435, k)[3],
                            "belt_N": sqrt(fx**2 + fz**2),
                            "outer_N": sqrt(sum(a * a for a in outer)),
                            "inner_N": sqrt(sum(a * a for a in inner)),
                        }
                    )
    return [
        dict(
            slack_N=t,
            pitch_mm=p,
            **{
                key: max(row[key] for row in rows if row["slack_N"] == t and row["pitch_mm"] == p)
                for key in ("belt_N", "outer_N", "inner_N")
            },
        )
        for t in (100, 300, 600)
        for p in (470, 540)
    ]
