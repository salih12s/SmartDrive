"""Encode real CDP screenshots for the SmartDrive release demo (requires OpenCV)."""
import argparse
from bisect import bisect_right
import json
import math
from pathlib import Path
import re

import cv2
import numpy as np

SIZE = (1440, 900)
FPS = 24


def fit(image):
    if image is None:
        raise ValueError("Unreadable recording frame")
    h, w = image.shape[:2]
    factor = min(SIZE[0] / w, SIZE[1] / h)
    w, h = round(w * factor), round(h * factor)
    canvas = np.full((SIZE[1], SIZE[0], 3), (26, 17, 12), dtype=np.uint8)
    x, y = (SIZE[0] - w) // 2, (SIZE[1] - h) // 2
    canvas[y:y + h, x:x + w] = cv2.resize(image, (w, h), interpolation=cv2.INTER_AREA)
    return canvas


def recording(directory, rate=1.0):
    sequence = json.loads((directory / "frames.json").read_text())
    if len(sequence) < 2:
        raise ValueError("Recording contains fewer than two frames")
    times = [item["time"] - sequence[0]["time"] for item in sequence]
    if any(not math.isfinite(t) or t < 0 for t in times) or times != sorted(times) or times[-1] <= 0:
        raise ValueError("Invalid recording frame timestamps")
    old_index = -1
    for frame in range(math.ceil(times[-1] * FPS / rate)):
        index = bisect_right(times, frame * rate / FPS) - 1
        if index != old_index:
            name = sequence[index]["file"]
            if not re.fullmatch(r"frame-\d{5}\.jpg", name):
                raise ValueError("Invalid recording frame name")
            decoded = fit(cv2.imread(str(directory / name)))
            old_index = index
        yield decoded


def title(heading, subheading, picture=None):
    canvas = fit(picture) if picture is not None else np.full((SIZE[1], SIZE[0], 3), (25, 17, 12), dtype=np.uint8)
    cv2.rectangle(canvas, (0, 640), (1440, 900), (29, 23, 17), -1)
    cv2.rectangle(canvas, (72, 696), (83, 818), (235, 99, 37), -1)
    cv2.putText(canvas, heading, (112, 748), cv2.FONT_HERSHEY_DUPLEX, 1.55, (245, 241, 232), 2, cv2.LINE_AA)
    cv2.putText(canvas, subheading, (114, 805), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (203, 185, 155), 1, cv2.LINE_AA)
    for _ in range(72):
        yield canvas


def encode(path, frames):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"avc1"), FPS, SIZE)
    if not writer.isOpened():
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, SIZE)
    if not writer.isOpened():
        raise RuntimeError("No MP4 encoder available")
    count = 0
    try:
        for frame in frames:
            writer.write(frame)
            count += 1
    finally:
        writer.release()
    if count == 0:
        raise RuntimeError("No encoded frames")
    return {"frames": count, "fps": FPS, "duration_s": count / FPS, "bytes": path.stat().st_size}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="build/closure capture directory")
    args = parser.parse_args()
    out = args.directory
    gazebo = out / "gazebo-demo/frames"
    isaac = out / "isaac-demo-frames"

    def combined():
        yield from title("SmartDrive RevF1 / Mission Control", "GAZEBO HARMONIC  |  LIVE TRANSPORT  |  1.25x PLAYBACK")
        yield from recording(gazebo, 1.25)
        yield from title("NVIDIA Isaac Sim 6.2", "RTX PRESENTATION STILL  /  LIVE ISAAC MISSION CONTROL FOLLOWS",
                         cv2.imread(str(out / "showcase/factory.png")))
        yield from recording(isaac)

    results = {
        "gazebo": encode(out / "gazebo-mission-control.mp4", recording(gazebo, 1.25)),
        "isaac": encode(out / "isaac-mission-control.mp4", recording(isaac)),
        "combined": encode(out / "smartdrive-v1-demo.mp4", combined()),
    }
    (out / "demo-video.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
