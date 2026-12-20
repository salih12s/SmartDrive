"""Learned workpiece classifier and calibrated top-down RGB-D localization."""

from functools import lru_cache
import math
import cv2
import numpy as np


def features(colors):
    rgb = colors.astype(float)
    return rgb[..., :2] / np.maximum(1.0, rgb.sum(axis=-1, keepdims=True))


@lru_cache(maxsize=1)
def train():
    """Fit Gaussian class densities with repeatable lighting and read noise."""
    rng = np.random.default_rng(3042)
    parameters = []
    for paint in (
        (245, 154, 45),
        (130, 160, 170),
        (245, 220, 40),
        (176, 47, 66),
        (40, 190, 168),
        (35, 45, 54),
    ):
        radiance = rng.uniform(0.45, 1.22, (512, 1)) * paint + rng.normal(0, 8, (512, 3))
        x = features(np.clip(radiance, 0, 255))
        cov = np.cov(x.T) + np.eye(2) * 0.0001
        parameters.append((x.mean(axis=0), np.linalg.inv(cov), np.linalg.slogdet(cov)[1]))
    return parameters


def score(color):
    likelihood = []
    for center, precision, logdet in train():
        d = features(color) - center
        likelihood.append(-0.5 * (d @ precision @ d + logdet))
    p = np.exp(likelihood - np.max(likelihood))
    return float(p[0] / p.sum()) if likelihood[0] > 1 else 0.0


def detect(rgb, depth, k, pose, side, table_z, zone, classifier='qda'):
    if classifier not in ('qda', 'deep'):
        raise ValueError('unknown classifier')
    if (
        len(k) != 9
        or len(pose) != 6
        or not np.isfinite([*k, *pose, side, table_z]).all()
        or min(k[0], k[4], side) <= 0
        or k[1]
        or k[3]
        or tuple(k[6:]) != (0, 0, 1)
        or not np.allclose(pose[3:], (0, math.pi / 2, math.pi / 2))
        or depth.ndim != 2
        or rgb.shape != (*depth.shape, 3)
        or not (0 < k[2] < depth.shape[1] and 0 < k[5] < depth.shape[0])
    ):
        raise ValueError('invalid RGB-D calibration')
    expected = pose[2] - table_z - side
    valid = np.isfinite(depth) & (depth > 0) & (abs(depth - expected) < 0.004)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(valid.astype('uint8'))
    found = []
    for label in range(1, n):
        x, y, w, h, area = map(int, stats[label])
        if area < 40 or area < 0.84 * w * h:
            continue
        mask = labels == label
        d = float(np.median(depth[mask]))
        if max(abs(w * d / k[0] - side), abs(h * d / k[4] - side)) > 0.004:
            continue
        v, u = np.nonzero(mask)
        center = [
            pose[0] + (float(u.mean()) + 0.5 - k[2]) * d / k[0],
            pose[1] - (float(v.mean()) + 0.5 - k[5]) * d / k[4],
            pose[2] - d - side / 2,
        ]
        if not (zone[0] <= center[0] <= zone[1] and zone[2] <= center[1] <= zone[3]):
            continue
        if classifier == 'deep':
            from deep_vision import score as neural_score

            confidence = neural_score(rgb[y : y + h, x : x + w])
        else:
            confidence = score(np.median(rgb[mask], axis=0))
        if confidence >= 0.95:
            found.append(
                dict(
                    center_m=center,
                    top_box_px=[x, y, w, h],
                    top_depth_m=d,
                    confidence=round(confidence, 6),
                    model='rgbd-mlp-v1' if classifier == 'deep' else 'rgbd-qda-v1',
                )
            )
    if len(found) != 1:
        raise ValueError('ambiguous' if found else 'no verified workpiece')
    return found[0]
