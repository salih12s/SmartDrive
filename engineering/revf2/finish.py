"""Add AP214 surface styles to the ordered BREP solids exported by Part.export."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def style_step(path, finishes, palette):
    path = Path(path)
    text = path.read_text()
    solids = re.findall(r"#(\d+) = MANIFOLD_SOLID_BREP", text)
    assert len(solids) == len(finishes)
    number = max(map(int, re.findall(r"#(\d+) = ", text)))
    context = re.search(r"#(\d+) = \( GEOMETRIC_REPRESENTATION_CONTEXT", text)[1]

    def entity(value):
        nonlocal number
        number += 1
        records.append(f"#{number} = {value};")
        return "#" + str(number)

    records = []
    styles = {}
    for name, value in palette.items():
        rgb = [int(value[j : j + 2], 16) / 255 for j in (0, 2, 4)]
        channels = ",".join(f"{u:.7f}" for u in rgb)
        c = entity(f"COLOUR_RGB('{name}',{channels})")
        fill = entity(f"FILL_AREA_STYLE_COLOUR('',{c})")
        layer = entity(f"FILL_AREA_STYLE('',({fill}))")
        side = entity(f"SURFACE_STYLE_FILL_AREA({layer})")
        surf = entity(f"SURFACE_SIDE_STYLE('',({side}))")
        use = entity(f"SURFACE_STYLE_USAGE(.BOTH.,{surf})")
        styles[name] = entity(f"PRESENTATION_STYLE_ASSIGNMENT(({use}))")
    styled = [entity(f"STYLED_ITEM('',({styles[color]}),#{n})") for n, color in zip(solids, finishes)]
    entity(
        "MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',("
        + ",".join(styled)
        + "),#"
        + context
        + ")"
    )
    pos = text.rindex("ENDSEC;")
    path.write_text(text[:pos] + "\n".join(records) + "\n" + text[pos:])


def style_freecad(path, parts, palette):
    gui = ET.Element("GuiDocument", SchemaVersion="1")
    guis = ET.SubElement(gui, "ViewProviderData", Count=str(len(parts)))
    for part, finish in parts:
        vp = ET.SubElement(guis, "ViewProvider", name=part, expanded="0")
        props = ET.SubElement(vp, "Properties", Count="2")
        prop = ET.SubElement(props, "Property", name="ShapeColor", type="App::PropertyColor")
        ET.SubElement(prop, "PropertyColor", value=str(int(palette[finish] + "00", 16)))
        prop = ET.SubElement(props, "Property", name="DisplayMode", type="App::PropertyEnumeration")
        ET.SubElement(prop, "Integer", value="1")
    ET.SubElement(gui, "Camera", settings="")
    with ZipFile(path, "a", ZIP_DEFLATED) as z:
        z.writestr("GuiDocument.xml", ET.tostring(gui, encoding="utf-8", xml_declaration=True))
