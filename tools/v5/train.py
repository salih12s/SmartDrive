"""Reproduce the six-class workpiece model and evaluate on independently sampled patches."""

import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src/smartdrive_manipulation/scripts'))
from deep_vision import CLASSES, WIDTH, MODEL, features, forward

PAINT = np.array(
    [[245, 160, 49], [130, 160, 170], [245, 222, 40], [176, 47, 66], [40, 190, 168], [35, 45, 54]]
)


def dataset(seed, n):
    rng = np.random.default_rng(seed)
    labels = np.arange(n * len(PAINT)) % len(PAINT)
    base = PAINT[labels, None, None, :]
    shape = (len(labels), WIDTH, WIDTH)
    light = rng.uniform(0.47, 1.14, (len(labels), 1, 1, 1))
    color = rng.normal(0, 4, (len(labels), 1, 1, 3))
    shade = rng.uniform(0.91, 1.06, (*shape, 1))
    pixels = (base + color) * light * shade + rng.normal(0, 7, (*shape, 3))
    return features(np.clip(pixels, 0, 255).astype('uint8')), labels


def train():
    rng = np.random.default_rng(51)
    x, y = dataset(531, 900)
    weights = []
    for i, j in [(x.shape[1], 32), (32, 16), (16, len(CLASSES))]:
        weights.extend([rng.normal(0, np.sqrt(2 / i), (i, j)).astype('f'), np.zeros(j, 'f')])
    m = [np.zeros_like(w) for w in weights]
    v = [np.zeros_like(w) for w in weights]
    step = 0
    for epoch in range(25):
        order = rng.permutation(len(x))
        for offset in range(0, len(order), 96):
            step += 1
            ix = order[offset : offset + 96]
            inputs = x[ix]
            a, b, delta = forward(inputs, weights)
            delta[np.arange(len(ix)), y[ix]] -= 1
            delta /= len(ix)
            db = (delta @ weights[4].T) * (b > 0)
            da = (db @ weights[2].T) * (a > 0)
            grads = [inputs.T @ da, da.sum(0), a.T @ db, db.sum(0), b.T @ delta, delta.sum(0)]
            for i, g in enumerate(grads):
                m[i] = 0.9 * m[i] + 0.1 * g
                v[i] = 0.999 * v[i] + 0.001 * g * g
                weights[i] -= 0.002 * (m[i] / (1 - 0.9**step)) / (np.sqrt(v[i] / (1 - 0.999**step)) + 1e-8)
    test, labels = dataset(791, 300)
    p = forward(test, weights)[2]
    accept = p[:, 0] >= 0.95
    metrics = dict(
        classes=CLASSES,
        train=len(x),
        test=len(test),
        accuracy=float((p.argmax(1) == labels).mean()),
        false_accept=int(accept[labels != 0].sum()),
        false_reject=int((~accept[labels == 0]).sum()),
    )
    print(json.dumps(metrics, indent=2))
    if metrics['accuracy'] < 0.97 or metrics['false_accept'] or metrics['false_reject'] > 6:
        raise RuntimeError('model acceptance failed')
    np.savez_compressed(MODEL, *weights)


if __name__ == '__main__':
    train()
