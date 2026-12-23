"""Composite mass properties in SI, relative to each link frame."""

import math

import numpy as np

from ..study import FAMILY, M01, M01_TARE
from .layout import KG, MOVING, layout


def composite(items, origin=(0, 0, 0)):
    """Axis-aligned uniform boxes, retaining the products of inertia of offset masses."""
    mass = sum(m for m, _, _ in items)
    if not math.isfinite(mass) or mass <= 0 or any(m < 0 for m, _, _ in items):
        raise ValueError("Invalid mass allocation")
    com = sum(m * np.array(p) for m, p, _ in items) / mass
    tensor = np.zeros((3, 3))
    for m, p, size in items:
        d = np.array(p) - com
        s = np.square(size)
        tensor += m * (np.diag((s.sum() - s) / 12) + np.eye(3) * (d @ d) - np.outer(d, d))
    return mass, tuple(float(v) for v in com - origin), tensor


def vehicle_parts(moving, budget, lift=0):
    parts = []
    for key, _, position, size, kind in layout(lift, 0):
        if (key in MOVING) != moving or key == "Wheel" or not KG[key]:
            continue
        if len(size) == 2:
            d, l = size
            size = (d, l, d) if kind in ("bearing", "y") else (d, d, l)
        parts.append((KG[key], np.array(position) / 1000, np.array(size) / 1000))
    # The unallocated budget remains explicit and centred, not a measured component.
    reserve = budget - sum(m for m, _, _ in parts)
    if reserve < 0:
        raise ValueError("Mass budget exceeded")
    z = (M01["lowered_top_mm"] + lift - 12) / 1000 if moving else 0.11
    span = (0.64, 0.4, 0.024) if moving else (0.78, 0.32, 0.12)
    parts.append((reserve, (0, 0, z), span))
    return parts


def payload(gross, offset, height):
    length, width = np.array(FAMILY["M"]["carrier_mm"]) / 1000
    f = M01["rack_foot_mm"] / 1000
    h = M01["rack_underside_mm"] / 1000
    t = M01["rack_top_thickness_mm"] / 1000
    if not M01_TARE <= gross <= FAMILY["M"]["target_kg"] or len(offset) != 2:
        raise ValueError("Invalid rack load")
    if not all(math.isfinite(v) for v in offset):
        raise ValueError("Invalid offset")
    # Tare distribution is provisional. Four legs 3 kg each, rails 5 kg each,
    # the remaining 18 kg divided over nine slats.
    items = []
    for side in (-1, 1):
        y = side * (width - f) / 2
        for end in (-1, 1):
            items.append((3, (end * (length - f) / 2, y, h / 2), (f, f, h)))
        items.append((5, (0, y, h + t / 2), (length, f, t)))
    for i in range(-4, 5):
        items.append(
            ((M01_TARE - 22) / 9, (i * (length - f) / 8, 0, h + t / 2), (f, width - 2 * f, t))
        )
    if gross > M01_TARE:
        if (
            not math.isfinite(height)
            or height <= 0
            or any(
                abs(o) + s / 2 > limit / 2 + 1e-12
                for o, s, limit in zip(offset, (0.60, 0.48), (length, width))
            )
        ):
            raise ValueError("Invalid cargo height or overhang")
        items.append((gross - M01_TARE, (*offset, h + t + height / 2), (0.60, 0.48, height)))
    return items
