"""Small RGB patch network for depth-segmented workpieces. NumPy inference only."""

from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np

CLASSES = ('orange', 'steel', 'yellow', 'red', 'green', 'graphite')
WIDTH = 6
MODEL = Path(__file__).with_name('part_mlp.npz')


def features(patches):
    x = patches.astype(np.float32)
    return ((x / np.maximum(x.sum(-1, keepdims=True), 1) - 1 / 3) * 4).reshape(len(x), -1)


def forward(x, weights):
    w1, b1, w2, b2, w3, b3 = weights
    a = np.maximum(0, x @ w1 + b1)
    b = np.maximum(0, a @ w2 + b2)
    logits = b @ w3 + b3
    p = np.exp(logits - logits.max(1, keepdims=True))
    return a, b, p / p.sum(1, keepdims=True)


@lru_cache(maxsize=1)
def parameters():
    with np.load(MODEL, allow_pickle=False) as data:
        return tuple(data[f'arr_{i}'] for i in range(6))


def score(patch):
    if patch.size == 0 or np.mean(patch) < 24:
        return 0.0
    image = cv2.resize(patch, (WIDTH, WIDTH), interpolation=cv2.INTER_AREA)
    return float(forward(features(image[None]), parameters())[2][0, 0])
