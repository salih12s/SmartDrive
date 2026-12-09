import json
import os
import sys
from pathlib import Path

sys.path.append(os.environ.get('FREECAD_PYTHON_LIB', r'C:\Program Files\FreeCAD 1.1\bin'))
import FreeCAD as App
import Import

source = sys.argv[2] if len(sys.argv) > 2 else str(
    Path(__file__).resolve().parent / 'source' / 'SD-V1_RevF1_Integrated.step')
doc = App.newDocument('RevF1')
Import.insert(source, doc.Name)
items = []
for obj in doc.Objects:
    if not hasattr(obj, 'Shape') or obj.Shape.isNull():
        continue
    box = obj.Shape.BoundBox
    items.append({'name': obj.Name, 'label': obj.Label,
                  'bounds_mm': [box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax],
                  'volume_mm3': obj.Shape.Volume,
                  'solids': len(obj.Shape.Solids)})
print('PARTS', len(items), flush=True)
with Path(sys.argv[1]).open('w', newline='\n') as output:
    output.write(json.dumps(items, indent=2) + '\n')
