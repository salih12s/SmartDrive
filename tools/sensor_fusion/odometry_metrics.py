"""Time-aligned planar odometry comparison against an independent reference."""

from bisect import bisect_left
from dataclasses import dataclass
from math import atan2, cos, hypot, sin, sqrt
from statistics import fmean


@dataclass(frozen=True)
class Sample:
    stamp: float
    x: float
    y: float
    yaw: float
    vx: float = 0.0
    wz: float = 0.0


def wrap(angle):
    return atan2(sin(angle), cos(angle))


def local(sample, origin):
    """Express displacement in the heading frame of the first common sample."""
    dx, dy = sample.x - origin.x, sample.y - origin.y
    c, s = cos(origin.yaw), sin(origin.yaw)
    return Sample(sample.stamp, c * dx + s * dy, -s * dx + c * dy,
                  wrap(sample.yaw - origin.yaw), sample.vx, sample.wz)


class Series:
    def __init__(self, samples):
        self.samples = samples
        self.stamps = [sample.stamp for sample in samples]
        if any(a >= b for a, b in zip(self.stamps, self.stamps[1:])):
            raise ValueError("Sample timestamps must be strictly increasing")

    def at(self, stamp, max_gap=0.12):
        index = bisect_left(self.stamps, stamp)
        if index < len(self.stamps) and self.stamps[index] == stamp:
            return self.samples[index]
        if index == 0 or index == len(self.stamps):
            return None
        a, b = self.samples[index - 1:index + 1]
        if b.stamp - a.stamp > max_gap:
            return None
        k = (stamp - a.stamp) / (b.stamp - a.stamp)
        return Sample(stamp, a.x + k * (b.x - a.x), a.y + k * (b.y - a.y),
                      wrap(a.yaw + k * wrap(b.yaw - a.yaw)),
                      a.vx + k * (b.vx - a.vx), a.wz + k * (b.wz - a.wz))


def compare(reference, estimates, start, end):
    """Use a shared timestamp grid and an independent SE(2) origin per stream."""
    series = {key: Series(samples) for key, samples in estimates.items()}
    matched = []
    eligible = 0
    for truth in reference:
        if not start <= truth.stamp <= end:
            continue
        eligible += 1
        candidates = {key: stream.at(truth.stamp) for key, stream in series.items()}
        if all(sample is not None for sample in candidates.values()):
            matched.append({"truth": truth, **candidates})
    if len(matched) < 2:
        raise ValueError("Insufficient common timestamps for an odometry comparison")
    origin = matched[0]
    rows = [
        {key: local(sample, origin[key]) for key, sample in row.items()}
        for row in matched
    ]
    metrics = {
        "samples": len(rows), "eligible_reference_samples": eligible,
        "window_s": rows[-1]["truth"].stamp - rows[0]["truth"].stamp,
    }
    for key in estimates:
        pos = [hypot(row[key].x - row["truth"].x, row[key].y - row["truth"].y) for row in rows]
        yaw = [abs(wrap(row[key].yaw - row["truth"].yaw)) for row in rows]
        metrics[key] = {
            "position_rmse_m": sqrt(fmean(error * error for error in pos)),
            "yaw_rmse_rad": sqrt(fmean(error * error for error in yaw)),
            "final_position_error_m": pos[-1], "final_yaw_error_rad": yaw[-1],
        }
    return metrics, rows
