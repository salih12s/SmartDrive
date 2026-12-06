"""Reproducible first-pass mass/inertia model from STEP assembly bounds.

The STEP does not encode reliable material or vendor masses. Box inertias and
component masses below are explicit assumptions, suitable only for simulation.
"""
import json
from pathlib import Path

root = Path(__file__).parent
parts = {p['label']: p for p in json.loads((root/'measurements/parts.json').read_text())}
# Structural categories use measured STEP solid volume (litres) and assumed
# material density (kg/litre). Purchased assemblies use assumed mass in kg.
spec = [
    ('Sasi', 2.70, None, 'Aluminium 2700 kg/m3; mixed fasteners approximated'),
    ('Tahrik_L', None, 3.00, 'Motor + gearbox + wheel assumed 3.0 kg'),
    ('Tahrik_R', None, 3.00, 'Motor + gearbox + wheel assumed 3.0 kg'),
    ('Batarya', None, 5.50, 'Battery pack assumed 5.5 kg; CAD case is envelope'),
    ('Karkas', 2.70, None, 'Aluminium 2700 kg/m3'),
    ('Kaporta', 1.05, None, 'ABS 1050 kg/m3'),
    ('Tampon', 1.10, None, 'Rubber 1100 kg/m3'),
    ('Guc', None, 3.00, 'Power devices assumed 3.0 kg; CAD volumes are envelopes'),
    ('Algilama', None, 0.40, 'Sensors assumed 0.4 kg'),
    ('GucRafi', 2.70, None, 'Aluminium 2700 kg/m3'),
    ('Kablolama', 1.40, None, 'Cable insulation and copper effective 1400 kg/m3'),
]
entries = []
for name, density, fixed_mass, assumption in spec:
    p = parts[name]
    b = p['bounds_mm']
    center = [(b[2*i]+b[2*i+1])/2000 for i in range(3)]
    extent = [(b[2*i+1]-b[2*i])/1000 for i in range(3)]
    mass = fixed_mass if fixed_mass is not None else density*p['volume_mm3']/1e6
    entries.append(dict(name=name, measured_volume_l=p['volume_mm3']/1e6,
                        mass_kg=mass, center_m=center, bounds_m=extent,
                        assumption=assumption))
M = sum(x['mass_kg'] for x in entries)
com = [sum(e['mass_kg']*e['center_m'][i] for e in entries)/M for i in range(3)]
# Uniform bounding-box inertia and parallel-axis theorem; ignores cavities.
I = [0.0, 0.0, 0.0]
for e in entries:
    m = e['mass_kg']; dx,dy,dz = e['bounds_m']
    x,y,z = [e['center_m'][i]-com[i] for i in range(3)]
    I[0] += m*(dy*dy+dz*dz)/12 + m*(y*y+z*z)
    I[1] += m*(dx*dx+dz*dz)/12 + m*(x*x+z*z)
    I[2] += m*(dx*dx+dy*dy)/12 + m*(x*x+y*y)
result = dict(method='STEP group volumes and bounding-box inertia; approximate',
              total_mass_kg=M, center_of_mass_cad_m=com, center_of_mass_base_link_m=[com[0],com[1],com[2]-.08],
              principal_inertia_kg_m2=I, components=entries,
              caveats=['Vendor masses and actual materials absent from STEP',
                       'Assembly group bounds overestimate moments of inertia',
                       'Wheel and caster masses must be allocated to separate URDF links; group estimate includes them'])
mobile = [(.0+0.010, .260, .080, 1.20), (.010, -.260, .080, 1.20),
          (.245, 0, .055, .22), (-.245, 0, .055, .22),
          (.233, 0, .025, .18), (-.257, 0, .025, .18)]
fixed_mass = M-sum(v[3] for v in mobile)
fixed_com = [(M*com[i]-sum(v[3]*v[i] for v in mobile))/fixed_mass for i in range(3)]
result['fixed_body_mass_kg'] = fixed_mass
result['fixed_body_com_base_link_m'] = [fixed_com[0], fixed_com[1], fixed_com[2]-.080]
# Conservative diagonal approximation: subtract mobile point-mass moments.
result['fixed_body_inertia_diagonal_kg_m2'] = [
    I[axis]-sum(v[3]*sum((v[j]-com[j])**2 for j in range(3) if j != axis)
                for v in mobile) for axis in range(3)]
(root/'measurements/mass_model.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k: result[k] for k in ('total_mass_kg','center_of_mass_base_link_m','principal_inertia_kg_m2')},indent=2))
