"""V8 integration checks. No ROS, browser, or GPU required."""

from pathlib import Path
import json
import math
import struct
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'mission-control/fleet'))
import engine
import hall
import hall_layout as layout
import hall_scene
from server import Control


def test_revf2_model_clearance_and_reservations():
    description = ROOT / 'src/smartdrive_description'
    spec = json.loads((description / 'config/revf2.json').read_text())
    with (ROOT / 'mission-control/web/public/models/revf2.glb').open('rb') as model:
        magic, version, _, length, kind = struct.unpack('<4sIII4s', model.read(20))
        assert (magic, version, kind) == (b'glTF', 2, b'JSON')
        gltf = json.loads(model.read(length))
    base, *wheels = gltf['nodes']
    assert base['translation'] == [0, spec['radius_mm'] / 1000, 0]
    assert len(wheels) == 4
    assert {wheel['name']: wheel['translation'] for wheel in wheels} == {
        f'{axle}_{side}_wheel_link': [x, 0, z]
        for axle, x in [('front', .270), ('rear', -.270)]
        for side, z in [('left', -.335), ('right', .335)]
    }
    # The WSL OBJ files are Z up in link frames. glTF uses Y up and -Z left.
    def points(group):
        for mesh in (description / 'meshes/revf2').glob(f'{group}_*.obj'):
            for line in mesh.read_text().splitlines():
                if line.startswith('v '):
                    yield tuple(map(float, line.split()[1:]))

    wheel = list(points('wheel'))
    assert min(z for _, _, z in wheel) + base['translation'][1] == pytest.approx(0)
    assert max(y for _, y, _ in wheel) + spec['track_mm'] / 2000 < .368
    body = list(points('body'))
    assert min(z for _, _, z in body) + base['translation'][1] == pytest.approx(.039)
    assert 2 * max(math.hypot(x, y) for x, y, _ in body) < layout.DIAMETER


def test_routes_use_hall_docks_even_without_production():
    s = engine.initial(hall=True)
    job = engine.submit(s, 'C', 'Z', 0, 'normal')
    s['running'] = True
    engine.step(s)
    path = next(r['path'] for r in s['robots'] if r['job'] == job['id'])
    assert [(x, y) for x, y, a in path if a in ('load', 'deliver')] == [(9, 0), (9, 6)]


def test_hall_traffic_stock_and_shipping():
    s = hall.initial()
    hall.command(s, {'action': 'start'})
    stations = hall_scene.layout()['docks']
    assert stations['X'] == (-5, 3.75)
    assert set(layout.TRACKS) == {'worker1', 'worker2', 'fork1', 'fork2'}
    seen = set()
    for tick in range(320):
        before = hall_scene.poses(s)
        hall.step(s)
        after = hall_scene.poses(s)
        if tick == 0:
            assert len({r['job'] for r in s['robots'] if r['job']}) == 6
        for r in s['robots']:
            key = r['name']
            assert after[key][0] == 'revf2'
            assert (after[key][1], after[key][3]) == layout.world(r['pos'])
            if r['loaded']:
                seen.add(key)
                assert after[f'job{r["job"]}'][2] > 0.43
            for name in layout.TRACKS:
                for a in (0, 0.25, 0.5, 0.75, 1):
                    dx, dz = [
                        (1 - a) * (before[key][i] - before[name][i]) + a * (after[key][i] - after[name][i])
                        for i in (1, 3)
                    ]
                    if name.startswith('fork'):
                        dz = max(0, abs(dz) - 0.65)
                    assert dx**2 + dz**2 >= layout.DIAMETER**2
        for name, line in s['plant']['lines'].items():
            assert sum(k.startswith('raw' + name) for k in after) == line['stock']
            assert sum(k.startswith('out' + name) for k in after) == line['rack']
            assert all(f'job{j}' in after for j in line['belt'] if j)
    assert len(seen) == 6
    assert s['closest'] >= layout.DIAMETER
    for line in s['plant']['lines'].values():
        assert line['supplied'] > 8 and line['shipped'] > 0


def test_outage_caps_automatic_demand_and_manual_order_survives():
    s = hall.initial()
    hall.command(s, dict(action='fault', line='Y'))
    hall.command(s, dict(action='start'))
    for _ in range(240):
        hall.step(s)
    y = s['plant']['lines']['Y']
    assert y['stock'] == 8 and not any(y['belt'])
    assert sum(o['qty'] for o in s['plant']['orders'] if o['line'] == 'Y') <= 5
    assert hall.view(s)['poses']['lampY'][0] == 'stop'
    hall.command(s, dict(action='order', line='Y', qty=2, priority=2))
    hall.command(s, dict(action='repair', line='Y'))
    for _ in range(210):
        hall.step(s)
    assert hall.view(s)['manual']['done'] == 2
    assert hall.view(s)['poses']['lampY'][0] == 'run'


def test_save_restart_and_separate_scenarios(tmp_path):
    path = tmp_path / 'plant.sqlite'
    studio = Control(path, studio=True)
    studio.update(dict(action='start'))
    for _ in range(9):
        studio.update()
    studio.update(dict(action='order', line='Z', qty=1))
    saved = json.loads(studio.view())
    studio.db.close()
    legacy = Control(path, plant=True)
    assert len(legacy.state['robots']) == 3 and legacy.state['tick'] == 0
    legacy.db.close()
    studio = Control(path, studio=True)
    assert json.loads(studio.view()) == dict(saved, running=False)
    for invalid in (dict(action='advance'), dict(action='order', line='Z', qty=0)):
        with pytest.raises(ValueError):
            studio.update(invalid)
    assert json.loads(studio.view()) == dict(saved, running=False)
    studio.db.close()
