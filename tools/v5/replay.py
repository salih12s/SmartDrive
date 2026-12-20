"""Convert raw traces to short, portable browser replays. Preserve only one ROS clock epoch."""

import argparse
import json
from pathlib import Path


def frames(root, source):
    if source == 'transfer':
        raw = json.loads((root / 'physics.json').read_text())
        for row in raw:
            robots = [
                {
                    key: [round(x, 5) for x in v] if isinstance(v, list) else round(v, 5)
                    for key, v in robot.items()
                }
                for robot in row['robots']
            ]
            yield dict(t=round(row['tick'] / 240, 3), robots=robots, phase=row['phase'])
        return
    rows = []
    with (root / 'frames.jsonl').open() as stream:
        for line in stream:
            row = json.loads(line)
            if rows and row['stamp'] < rows[-1]['stamp']:
                rows.clear()
            rows.append(row)
    previous = -1
    for row in rows:
        t = round(row['stamp'] - rows[0]['stamp'], 3)
        if t - previous < (0.49 if source == 'gazebo' else 0.19) and row is not rows[-1]:
            continue
        previous = t
        frame = dict(t=t, pose=row['pose'])
        if 'motor' in row:
            frame['motor'] = {
                k: v
                for k, v in row['motor'].items()
                if k in ('state', 'connection') or 'rpm' in k or 'pwm1000' in k
            }
        if 'scan' in row:
            frame['scan'] = row['scan'][::2]
        if 'gyro' in row:
            frame['gyro'] = row['gyro']
        yield frame


def export(root, source):
    data = list(frames(root / source, source))
    if len(data) < 2 or data[-1]['t'] <= 0:
        raise ValueError(f'No usable {source} frames')
    path = root / source / 'replay.json'
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, separators=(',', ':'), allow_nan=False) + '\n')
    tmp.replace(path)
    print(source, len(data), data[-1]['t'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', choices=('gazebo', 'stm32-pty', 'transfer'))
    parser.add_argument('--root', type=Path, default=Path('build/v5'))
    args = parser.parse_args()
    export(args.root, args.source)
