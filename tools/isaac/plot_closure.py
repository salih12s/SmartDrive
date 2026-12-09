"""Plot actual Isaac topic samples and recorded moving obstacle measurements."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topics", type=Path, required=True)
    parser.add_argument("--map", type=Path, required=True)
    parser.add_argument("--moving-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line)["data"] for line in args.topics.read_text().splitlines()]
    live = [row for row in rows if "/plan" in row and "/scan" in row and "/isaac/ground_truth" in row]
    if not live:
        raise RuntimeError("No simultaneous actual Isaac scan, plan and ground truth")
    plt.style.use("dark_background")
    plt.rcParams.update({"figure.facecolor": "#111827", "axes.facecolor": "#152031", "axes.grid": True,
                         "grid.color": "#475569", "grid.alpha": .40, "axes.labelcolor": "#e2e8f0"})

    row = max(live, key=lambda item: len(item["/plan"]))
    scan = row["/scan"]
    ranges = np.array([np.nan if r is None else r for r in scan["ranges"]])
    beam_angles = scan["angleMin"] + np.arange(len(ranges)) * scan["angleIncrement"]
    fig, axis = plt.subplots(figsize=(10, 6), layout="constrained")
    axis.scatter(ranges * np.cos(beam_angles), ranges * np.sin(beam_angles), s=8, c="#60a5fa", label="RTX LiDAR dönüşleri")
    axis.scatter(0, 0, marker=">", color="#fbbf24", s=100, label=scan["frame"])
    axis.set(xlabel="İleri X (m)", ylabel="Sol Y (m)", aspect="equal",
             title=f"Isaac Sim 6.2 · Gerçek /scan örneği · simülasyon {scan['stamp']:.2f} s")
    axis.legend(loc="best")
    fig.savefig(args.output / "lidar.png", dpi=144)
    plt.close(fig)

    info = yaml.safe_load(args.map.read_text())
    grid = Image.open(args.map.parent / info["image"])
    x, y, _ = info["origin"]
    scale = info["resolution"]
    fig, (axis, speeds) = plt.subplots(1, 2, figsize=(14, 6), layout="constrained")
    axis.imshow(grid, cmap="gray", alpha=.5, extent=(x, x + grid.width * scale, y, y + grid.height * scale))
    truth = [r["/isaac/ground_truth"] for r in live]
    axis.plot(*np.asarray(truth)[:, :2].T, color="#fbbf24", linewidth=2.2, label="PhysX gerçek poz izi")
    seen = set()
    for r in sorted(live, key=lambda item: -len(item["/plan"])):
        path = np.asarray(r["/plan"])
        if len(path) < 4:
            continue
        end = tuple(round(float(v), 1) for v in path[-1])
        if end in seen:
            continue
        axis.plot(*path.T, color="#60a5fa", linewidth=1.5, label="Nav2 planı" if not seen else None)
        seen.add(end)
        if len(seen) == 2:
            break
    axis.scatter([-1.5, 1.5], [-2.2, -2.2], marker="x", color="#f1f5f9", label="İstasyonlar")
    axis.set(xlabel="map X (m)", ylabel="map Y (m)", title="Nav2 planı ve PhysX izi")
    axis.legend(loc="upper right")
    for topic, label, color in (("/isaac/cmd_vel", "Collision monitor sonrası komut", "#60a5fa"),
                                ("/isaac/ground_truth_twist", "PhysX doğrusal hız", "#fbbf24")):
        paired = [(r["/clock"], r[topic][0]) for r in live if topic in r and "/clock" in r]
        if paired:
            speeds.plot(*np.asarray(paired).T, label=label, color=color, linewidth=1.6)
    speeds.set(xlabel="Simülasyon saati (s)", ylabel="Doğrusal hız (m/s)", title="Komut ve gerçekleşen hareket")
    speeds.legend()
    fig.savefig(args.output / "navigation.png", dpi=130)
    plt.close(fig)

    moving = json.loads(args.moving_report.read_text())
    fig, (motion, clearance) = plt.subplots(2, 1, figsize=(11, 7), layout="constrained")
    scan_hits = np.array([hit for hit in moving["scan_cart_hits"] if hit[0] > 0])
    costs = np.array(moving["costmap_cart_hits"])
    paths = np.array(moving["path_clearances_m"])
    motion.scatter(scan_hits[:, 0], scan_hits[:, 1], label="LiDAR algısı", color="#60a5fa")
    motion.scatter(costs[:, 0], costs[:, 1], label="Global costmap işareti", color="#fbbf24", marker="x")
    motion.set(title="Isaac gerçek hareketli engel koşusu", ylabel="Cart X (m)")
    motion.legend()
    clearance.plot(*paths.T, color="#60a5fa", label="Plan–engel açıklığı")
    for value, color, name in ((0.50, "#f87171", "Çarpışma zarfı"), (0.65, "#fbbf24", "Açıklık eşiği")):
        clearance.axhline(value, color=color, linestyle="--", label=name)
    clearance.set(xlabel="Simülasyon saati (s)", ylabel="Açıklık (m)")
    clearance.legend()
    fig.savefig(args.output / "moving-obstacle.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
