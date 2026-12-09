"""Build the web digital twin assets from the versioned simulation sources."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
DESCRIPTION = ROOT / "src/smartdrive_description"
WEB = ROOT / "mission-control/web"
XACRO = "{http://www.ros.org/wiki/xacro}revf1_visual"
# Linear glTF colors. Rubber and steel use the original assembly's material splits.
MATERIALS = {
    "dark": ((0.049, 0.063, 0.084), 0.36, 0.45),
    "metal": ((0.23, 0.24, 0.25), 0.72, 0.37),
    "rubber": ((0.018, 0.020, 0.024), 0.0, 0.88),
    "sensor": ((0.067, 0.078, 0.094), 0.28, 0.43),
    "accent": ((0.021, 0.109, 0.44), 0.35, 0.37),
}


def parts():
    urdf = ET.parse(DESCRIPTION / "urdf/smartdrive_revf1.urdf.xacro")
    for visual in urdf.findall(f"./link[@name='base_link']/{XACRO}"):
        yield visual.get("file"), (0, 0, 0)
    for wheel in urdf.findall("./{*}drive_wheel_revf1"):
        side = wheel.get("side")
        for material in ("dark", "metal", "rubber"):
            yield f"{side}_wheel_{material}", (0.010, float(wheel.get("y")), 0)
    for caster in urdf.findall("./{*}caster_revf1"):
        side = caster.get("side")
        for material in ("metal", "rubber"):
            yield f"{side}_support_wheel_{material}", (float(caster.get("wheel_x")), 0, -0.055)


def triangles(name, offset):
    points = []
    for line in (DESCRIPTION / f"meshes/revf1/{name}.obj").read_text().splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "v":
            x, y, z = (float(v) + shift for v, shift in zip(fields[1:4], offset, strict=True))
            points.append((round(x, 6), round(z + 0.08, 6), round(-y, 6)))
        elif fields[0] == "f":
            indices = [int(token.split("/")[0]) for token in fields[1:]]
            if len(indices) != 3 or any(index <= 0 for index in indices):
                raise ValueError(f"{name}: expected positive indexed triangles")
            yield tuple(points[index - 1] for index in indices)


def glb():
    buffers = bytearray()
    document = {
        "asset": {"version": "2.0", "generator": "SmartDrive RevF1 OBJ export"},
        "extensionsUsed": ["KHR_mesh_quantization"],
        "extensionsRequired": ["KHR_mesh_quantization"],
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "RevF1 CAD"}],
        "meshes": [{"primitives": []}], "bufferViews": [], "accessors": [], "materials": [],
    }

    def accessor(data, count, shape, component, target, **properties):
        buffers.extend(b"\0" * (-len(buffers) % 4))
        view = {"buffer": 0, "byteOffset": len(buffers), "byteLength": len(data), "target": target}
        if shape == "VEC3" and component == 5120:
            view["byteStride"] = 4
        buffers.extend(data)
        view_index = len(document["bufferViews"])
        document["bufferViews"].append(view)
        document["accessors"].append({
            "bufferView": view_index, "count": count, "type": shape, "componentType": component, **properties
        })
        return len(document["accessors"]) - 1

    groups = defaultdict(list)
    for name, offset in parts():
        groups[name.rsplit("_", 1)[1]].append((name, offset))
    for material, meshes in groups.items():
        vertices = {}
        indices = []
        for name, offset in meshes:
            for a, b, c in triangles(name, offset):
                u = tuple(y - x for x, y in zip(a, b))
                v = tuple(y - x for x, y in zip(a, c))
                normal = (u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0])
                length = math.hypot(*normal)
                if length < 1e-14:
                    continue
                packed_normal = tuple(round(component / length * 127) for component in normal)
                for position in (a, b, c):
                    indices.append(vertices.setdefault((position, packed_normal), len(vertices)))
        positions = [vertex[0] for vertex in vertices]
        position_index = accessor(
            b"".join(struct.pack("<3f", *point) for point in positions), len(vertices), "VEC3", 5126, 34962,
            min=[min(axis) for axis in zip(*positions)], max=[max(axis) for axis in zip(*positions)],
        )
        normal_index = accessor(b"".join(struct.pack("<3bx", *normal) for _, normal in vertices),
                                len(vertices), "VEC3", 5120, 34962, normalized=True)
        component = 5123 if len(vertices) <= 65535 else 5125
        index = accessor(struct.pack(f"<{len(indices)}{'H' if component == 5123 else 'I'}", *indices),
                         len(indices), "SCALAR", component, 34963)
        color, metal, rough = MATERIALS[material]
        document["meshes"][0]["primitives"].append({
            "attributes": {"POSITION": position_index, "NORMAL": normal_index},
            "indices": index, "material": len(document["materials"]),
        })
        document["materials"].append({"name": material, "pbrMetallicRoughness": {
            "baseColorFactor": [*color, 1], "metallicFactor": metal, "roughnessFactor": rough
        }})
        print(f"{material}: {len(indices) // 3:,} triangles, {len(vertices):,} indexed vertices")

    document["buffers"] = [{"byteLength": len(buffers)}]
    header = json.dumps(document, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    buffers.extend(b"\0" * (-len(buffers) % 4))
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(buffers))
            + struct.pack("<I4s", len(header), b"JSON") + header
            + struct.pack("<I4s", len(buffers), b"BIN\0") + buffers)


def layout():
    sdf = ET.parse(ROOT / "src/smartdrive_navigation/worlds/smartdrive_factory.sdf")
    gazebo = []
    for model in sdf.findall("./world/model"):
        size = model.findtext("./link/collision/geometry/box/size")
        if model.findtext("static") != "true" or not size:
            continue
        x, y, z, roll, pitch, yaw = map(float, model.findtext("pose").split())
        if any((roll, pitch, yaw)):
            raise ValueError("Dashboard manifest supports axis aligned static boxes")
        gazebo.append({"name": model.get("name"), "center": [x, y, z], "size": list(map(float, size.split()))})
    isaac = []
    usd = (ROOT / "assets/isaac/factory.usda").read_text()
    # Only the static Factory cube definitions in this USDA are displayable.
    factory = usd.split('def Xform "Factory"', 1)[1].split('def Scope "Materials"', 1)[0]
    for name, body in re.findall(r'def Cube "([^"]+)"(.*?)(?=def Cube|$)', factory, re.S):
        if "PhysicsRigidBodyAPI" in body or ".timeSamples" in body:
            continue
        def vector(operation):
            coordinates = re.search(rf"xformOp:{operation} = \(([^)]+)\)", body).group(1)
            return [float(value) for value in coordinates.split(",")]
        if 'xformOp:rotate' in body or 'xformOp:transform' in body:
            raise ValueError(f"Unsupported transform for {name}")
        isaac.append({"name": name, "center": vector("translate"), "size": vector("scale")})
    return {"gazebo": gazebo, "isaac": isaac}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify committed assets match the sources")
    args = parser.parse_args()
    files = {
        WEB / "public/models/revf1.glb": glb(),
        WEB / "src/factory-layout.json": (json.dumps(layout(), indent=2) + "\n").encode(),
    }
    for path, data in files.items():
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"Outdated: {path.relative_to(ROOT)}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        print(f"{path.relative_to(ROOT)}: {len(data):,} bytes")


if __name__ == "__main__":
    main()
