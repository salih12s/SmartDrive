"""Export simplified RevF1 OBJ visuals with FreeCAD 1.1's bundled Python.

Usage: python.exe export_meshes.py <output-directory> [source STEP]
The original STEP remains the source of truth; OBJ coordinates are metres in
each ROS link frame.  Materials are approximate because STEP colors are sparse.
"""

import json
import os
import sys
from pathlib import Path

sys.path.append(os.environ.get('FREECAD_PYTHON_LIB', r'C:\Program Files\FreeCAD 1.1\bin'))
import FreeCAD as App
import Import

SOURCE = sys.argv[2] if len(sys.argv) > 2 else str(
    Path(__file__).resolve().parent / 'source' / 'SD-V1_RevF1_Integrated.step')
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
doc = App.newDocument('RevF1Export')
Import.insert(SOURCE, doc.Name)

ORIGINS = {
    'body': (0, 0, 80), 'left_wheel': (10, 260, 80),
    'right_wheel': (10, -260, 80),
    'front_support_wheel': (233, 0, 25),
    'rear_support_wheel': (-257, 0, 25),
}
COLORS = {
    'dark': (0.12, 0.15, 0.17), 'metal': (0.53, 0.58, 0.60),
    'accent': (0.03, 0.53, 0.47), 'rubber': (0.06, 0.07, 0.08),
    'sensor': (0.22, 0.27, 0.32),
}


def group(label):
    for side in ('Left', 'Right'):
        if label.startswith(side + '_') and any(k in label for k in (
                'WheelTire', 'WheelHub', 'WheelEnd', 'Axle15', 'WheelPulley',
                'OuterToHubSpacer', 'PulleyToOuterSpacer')):
            return side.lower() + '_wheel'
    for side in ('Front', 'Rear'):
        if label.startswith(side + '_Support_') and any(k in label for k in (
                'WheelTire', 'WheelHub', 'WheelAxle', 'WheelSpacer', 'AxleEnd')):
            return side.lower() + '_support_wheel'
    return 'body'


def material(label):
    if any(k in label for k in ('Tire', 'Belt', 'Deck_Load')):
        return 'rubber'
    if any(k in label for k in ('CAM1_', 'LDR1_', 'IMU1_')):
        return 'sensor'
    if any(k in label for k in ('Bumper', 'Trim', 'Accent')):
        return 'accent'
    if label.startswith(('D10', 'Front_Support_', 'Rear_Support_')) or any(
            k in label for k in ('Axle', 'Hub', 'Bolt', 'Screw', 'Stringer')):
        return 'metal'
    return 'dark'


files = {}
stats = {key: {'objects': 0, 'vertices': 0, 'triangles': 0} for key in ORIGINS}
for key in ORIGINS:
    f = (OUT / (key + '.obj')).open('w')
    f.write('mtllib revf1.mtl\n')
    files[key] = f
with (OUT / 'revf1.mtl').open('w') as f:
    for name, rgb in COLORS.items():
        f.write('newmtl %s\nKd %.3f %.3f %.3f\nKa 0.1 0.1 0.1\nKs 0.2 0.2 0.2\n\n' %
                (name, *rgb))

for obj in doc.Objects:
    if not hasattr(obj, 'Shape') or obj.Shape.isNull() or obj.OutList:
        continue
    label = obj.Label
    if obj.Shape.Volume < 200 or label.startswith(('W_', 'Clip_', 'E_')):
        continue
    key = group(label)
    if key == 'body' and obj.Shape.Volume < 10000:
        continue
    try:
        vertices, triangles = obj.Shape.tessellate(2.0)
    except Exception:
        continue
    if not triangles:
        continue
    f = files[key]
    x0, y0, z0 = ORIGINS[key]
    offset = stats[key]['vertices']
    f.write('o %s\nusemtl %s\n' % (obj.Name, material(label)))
    for v in vertices:
        f.write('v %.6f %.6f %.6f\n' % ((v.x-x0)/1000, (v.y-y0)/1000, (v.z-z0)/1000))
    for a, b, c in triangles:
        f.write('f %d %d %d\n' % (offset+a+1, offset+b+1, offset+c+1))
    stats[key]['objects'] += 1
    stats[key]['vertices'] += len(vertices)
    stats[key]['triangles'] += len(triangles)
for f in files.values():
    f.close()
with (OUT / 'mesh_stats.json').open('w', newline='\n') as output:
    output.write(json.dumps(stats, indent=2) + '\n')
print(json.dumps(stats), flush=True)
