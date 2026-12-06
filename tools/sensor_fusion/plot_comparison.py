"""Plot recorded odometry comparisons from the validation tool."""

import argparse
from collections import defaultdict
import csv
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from odometry_metrics import wrap

LABELS = {
    "truth": ("Gazebo referansı", "#242b36"),
    "wheel": ("Ham tekerlek", "#c47127"),
    "filtered": ("EKF", "#1979b6"),
    "injected": ("Hatalı encoder", "#a3478b"),
}

SCENARIOS = {
    "forward": "Düz ileri", "reverse": "Düz geri", "spin": "Yerinde dönüş",
    "square": "Kare rota", "circle": "Dairesel rota", "bias_straight": "Gyro bias · düz sürüş",
    "low_grip": "Düşük tutunma", "encoder_error": "Encoder ölçek hatası",
    "outage_recovery": "Girdi kesintisi ve toparlanma",
}


def plot(capture):
    trajectories = defaultdict(lambda: defaultdict(list))
    with (capture / "aligned.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["scenario"] != "stationary":
                trajectories[row["scenario"]][row["stream"]].append(
                    tuple(float(row[key]) for key in ("stamp", "x", "y", "yaw")))
    if not trajectories:
        raise ValueError("No motion data to plot")
    fig, axes = plt.subplots(len(trajectories), 3, squeeze=False,
                             figsize=(12.6, 3.0 * len(trajectories)), layout="constrained")
    legend = {}
    for (scenario, streams), (path, position, heading) in zip(trajectories.items(), axes, strict=True):
        truth = streams["truth"]
        t0 = truth[0][0]
        for stream, samples in streams.items():
            label, color = LABELS[stream]
            line, = path.plot([s[1] for s in samples], [s[2] for s in samples], color=color,
                              lw=1.45, label=label, linestyle="--" if stream == "truth" else "-",
                              zorder=3 if stream == "truth" else 2)
            legend.setdefault(stream, line)
            path.scatter(samples[-1][1], samples[-1][2], color=color, s=14)
            if stream == "truth":
                continue
            t = [sample[0] - t0 for sample in samples]
            position.plot(t, [math.hypot(s[1] - r[1], s[2] - r[2])
                              for s, r in zip(samples, truth, strict=True)], color=color)
            heading.plot(t, [abs(math.degrees(wrap(s[3] - r[3])))
                             for s, r in zip(samples, truth, strict=True)], color=color)
        path.set(xlabel="Yerel x (m)", ylabel="Yerel y (m)", title=SCENARIOS[scenario])
        path.set_aspect("equal", adjustable="datalim")
        position.set(xlabel="Simülasyon süresi (s)", ylabel="Konum hatası (m)")
        heading.set(xlabel="Simülasyon süresi (s)", ylabel="Yaw hatası (°)")
        for ax in (path, position, heading):
            ax.grid(alpha=.22)
    fig.suptitle("Tekerlek odometrisi ve EKF · Gazebo model pozuna göre")
    footer = .33 / fig.get_figheight()
    fig.get_layout_engine().set(rect=(0, footer, 1, 1 - footer))
    fig.legend(handles=list(legend.values()), loc="lower center", ncol=len(legend), frameon=False)
    fig.savefig(capture / "odometry-comparison.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, nargs="+")
    for path in parser.parse_args().capture:
        plot(path)


if __name__ == "__main__":
    main()
