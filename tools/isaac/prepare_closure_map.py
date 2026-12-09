"""Add the fixed, below-LiDAR Isaac obstacle to a separate navigation map."""
import argparse
import json
from math import ceil, floor
from pathlib import Path

from PIL import Image
import yaml


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = root / "docs/learning/results/isaac/5b/factory.yaml"
    layout = json.loads((root / "mission-control/web/src/factory-layout.json").read_text())
    obstacle = next(box for box in layout["isaac"] if box["name"] == "LowObstacle")
    info = yaml.safe_load(source.read_text())
    image = Image.open(source.parent / info["image"]).convert("L")
    origin_x, origin_y, yaw = info["origin"]
    resolution = info["resolution"]
    if yaw != 0 or info["negate"] != 0:
        raise ValueError("Expected a non-inverted, axis-aligned occupancy map")
    cx, cy, _ = obstacle["center"]
    width, depth, _ = obstacle["size"]
    # Mark any grid cell intersecting the collision box, not only cell centers.
    x0 = floor((cx - width / 2 - origin_x) / resolution)
    x1 = ceil((cx + width / 2 - origin_x) / resolution)
    row0 = image.height - ceil((cy + depth / 2 - origin_y) / resolution)
    row1 = image.height - floor((cy - depth / 2 - origin_y) / resolution)
    if not (0 <= x0 < x1 <= image.width and 0 <= row0 < row1 <= image.height):
        raise ValueError("Obstacle outside the validated map")
    image.paste(0, (x0, row0, x1, row1))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    image_path = args.output.with_suffix(".pgm")
    image.save(image_path)
    info["image"] = image_path.name
    args.output.write_text(yaml.safe_dump(info, sort_keys=False), encoding="utf-8")
    print(f"{args.output}: marked {(x1 - x0) * (row1 - row0)} occupied cells for {obstacle['name']}")


if __name__ == "__main__":
    main()
