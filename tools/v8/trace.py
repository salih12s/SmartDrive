"""Record the inputs to an offline Isaac replay, including one outage."""

from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'mission-control/fleet'))
import production
from hall_scene import layout, poses


def record():
    s = production.initial(hall=True)
    frames = []
    s['running'] = True
    for t in range(121):
        if t in (15, 30):
            production.command(s, dict(action='fault' if t == 15 else 'repair', line='Y'))
        frames.append(poses(s))
        if t < 120:
            production.step(s)
    return dict(frames=frames, layout=layout(), tickSeconds=4)


if __name__ == '__main__':
    Path(sys.argv[1]).write_text(json.dumps(record(), allow_nan=False))
