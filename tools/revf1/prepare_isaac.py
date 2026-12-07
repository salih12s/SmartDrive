"""Generate a standalone Isaac Sim URDF/OBJ bundle from the RevF1 Xacro.

Run after sourcing ROS Jazzy and the built SmartDrive workspace. Isaac Sim is
not required for generation; the USD import itself must be verified there.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
out = Path(sys.argv[1] if len(sys.argv)>1 else 'build/revf1/isaac').resolve()
meshes = out/'meshes'; meshes.mkdir(parents=True,exist_ok=True)
xacro = repo/'src/smartdrive_control/urdf/smartdrive_revf1_control.urdf.xacro'
xml = subprocess.check_output(['xacro',str(xacro),'sensors:=false'],text=True)
robot = ET.fromstring(xml)
for child in list(robot):
    if child.tag in ('gazebo','ros2_control'):
        robot.remove(child)
assets = []
for mesh in robot.findall('.//mesh'):
    source = Path(mesh.attrib['filename'].removeprefix('file://'))
    if not source.is_file(): raise FileNotFoundError(source)
    target = meshes/source.name
    shutil.copy2(source,target)
    # Relative references work both when opened from WSL and through the
    # Windows \\wsl.localhost UNC share. Linux file:// paths do not.
    mesh.set('filename',f'./meshes/{source.name}')
    assets.append(source.name)
ET.indent(robot,space='  ')
ET.ElementTree(robot).write(out/'smartdrive_revf1.urdf',encoding='unicode',xml_declaration=True)
source_step=repo/'engineering/revf1/source/SD-V1_RevF1_Integrated.step'
manifest = {
    'source_step_sha256': hashlib.sha256(source_step.read_bytes()).hexdigest(),
    'units': 'metres, kilograms, radians, seconds',
    'axes': {'x':'forward','y':'left','z':'up'},
    'root': 'base_link',
    'mobile_joints': [j.get('name') for j in robot.findall('joint') if j.get('type')=='continuous'],
    'visual_meshes': sorted(set(assets)),
    'mesh_reference_style': 'relative to smartdrive_revf1.urdf',
    'collision_model':'URDF boxes and cylinders, separate from visual OBJ',
    'sensor_frames':['laser_link','camera_link','camera_optical_frame','imu_link'],
    'simulation_status':'Asset generation only; Isaac Sim import and runtime not tested',
}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(out)
