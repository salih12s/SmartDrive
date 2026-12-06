"""Split FreeCAD OBJ groups by material for Gazebo/RViz URDF colors.

Gazebo Harmonic does not reliably apply OBJ MTL colors from file:// meshes.
Each output is still in the same link-local metre coordinate system.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

root = Path(sys.argv[1])
materials = ('dark','metal','accent','rubber','sensor')
sources = [p for p in sorted(root.glob('*.obj'))
           if not any(p.stem.endswith('_'+material) for material in materials)]
if not sources:
    raise RuntimeError('No unsplit FreeCAD OBJ groups found')
for old in root.glob('*.obj'):
    if any(old.stem.endswith('_'+material) for material in materials):
        old.unlink()
summary = {}
for path in sources:
    vertices = []
    faces = defaultdict(list)
    material = None
    for line in path.read_text().splitlines():
        if line.startswith('v '):
            vertices.append(line)
        elif line.startswith('usemtl '):
            material = line.split()[1]
        elif line.startswith('f ') and material:
            faces[material].append(tuple(int(token.split('/')[0]) for token in line.split()[1:]))
    summary[path.stem] = {}
    for name, triangles in faces.items():
        used = sorted(set(v for tri in triangles for v in tri))
        remap = {old:i+1 for i,old in enumerate(used)}
        target = root / f'{path.stem}_{name}.obj'
        with target.open('w') as f:
            f.write('# RevF1 visual, metre units; material supplied by URDF\n')
            for index in used:
                f.write(vertices[index-1]+'\n')
            for tri in triangles:
                f.write('f '+' '.join(str(remap[v]) for v in tri)+'\n')
        summary[path.stem][name] = {'vertices':len(used),'triangles':len(triangles)}
    path.unlink()
(root/'split_stats.json').write_text(json.dumps(summary,indent=2)+'\n')
(root/'revf1.mtl').unlink(missing_ok=True)
print(json.dumps(summary))
