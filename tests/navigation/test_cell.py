"""Offline RevF2 transport gate. No ROS node or actuator is addressed."""

from copy import deepcopy
from math import atan2, cos, pi, sin

import pytest

from engineering.revf2.cell import CELL, transport


def delivery():
    track = [[7.25, -0.5, 0.0, 0.0, 0.0]]
    # Turn first, translate, turn to rear-in yaw, then reverse into A.
    for distance, rotation, count in [
        (0.0, pi, 20),
        (3.75, 0.0, 40),
        (0.0, -pi / 2, 10),
        (-3.85, 0.0, 40),
        (0.0, 0.0, 2),
    ]:
        for _ in range(count):
            x, y, a, left, right = track[-1]
            ds, da = distance / count, rotation / count
            track.append(
                [
                    x + cos(a) * ds,
                    y + sin(a) * ds,
                    atan2(sin(a + da), cos(a + da)),
                    left + (ds - 0.335 * da) / 0.08,
                    right + (ds + 0.335 * da) / 0.08,
                ]
            )
    return dict(
        vehicle=1,
        cell=deepcopy(CELL),
        station="P01",
        part="cube48",
        payload_kg=0.08,
        samples=track,
    )


def test_measured_stationary_handoff():
    result = transport(delivery())
    assert result["docked"] and result["distance_m"] == 7.6
    assert result["pose"] == pytest.approx([3.5, -4.35, pi / 2])


def test_block_unverified_handoff():
    for key, mismatch in (("station", "P02"), ("part", "other"), ("payload_kg", 3)):
        with pytest.raises(ValueError):
            transport({**delivery(), key: mismatch})
    for value in (0.7, float("nan")):
        q = delivery()
        q["samples"][1][3] = value
        with pytest.raises(ValueError):
            transport(q)
    q = delivery()
    q["samples"].pop()
    with pytest.raises(ValueError):
        transport(q)
    q = delivery()
    q["cell"]["deck_m"][1] = 0.50
    with pytest.raises(ValueError):
        transport(q)
