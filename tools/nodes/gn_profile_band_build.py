"""Profile-driven ring. Optional planar section in local XY. Band axis Y, crown +Z.

Local X spans the width. Local Y maps from the bore to the outside. The
profile must be a simple closed curve. A rectangular section with optional
edge fillets is used when no usable profile is supplied. Opening cuts the
crown between parallel planes, leaving a watertight face on each shoulder.
Curve is always the complete outer reference path of My_Ring.
"""
from pathlib import Path
import runpy

import bpy

GROUP_NAME = "My_Profile_Band"
SOCKETS = [
    ("Inner Diameter", "NodeSocketFloat", 18., 1., 200.),
    ("Width", "NodeSocketFloat", 2.4, 0.05, 100.),
    ("Thickness", "NodeSocketFloat", 1.5, 0.05, 50.),
    ("Top Width", "NodeSocketFloat", 0., 0., 100.),
    ("Top Thickness", "NodeSocketFloat", 0., 0., 50.),
    ("Edge Radius", "NodeSocketFloat", 0.3, 0., 50.),
    ("Profile", "NodeSocketObject", None, None, None),
    ("Opening", "NodeSocketFloat", 0., 0., 200.),
    ("Material", "NodeSocketMaterial", None, None, None),
]


def build_group(name=GROUP_NAME):
    here = Path(__file__).resolve().parent
    ring = bpy.data.node_groups.get("My_Ring")
    if ring is None:
        ring = runpy.run_path(str(here / "gn_ring_build.py"))["build_group"]()
    helpers = runpy.run_path(str(here / "gn_facet_ring_build.py"))
    ng = helpers["new_group"](name, SOCKETS)
    items = ng.interface.items_tree
    if "Curve" not in items:
        ng.interface.new_socket(name="Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for key in ("Thickness", "Width"):
        items["Top " + key].description = "Zero inherits " + key + "."
    items["Edge Radius"].description = "Fillet radius for the built-in rectangular section."
    items["Profile"].description = "One cyclic XY spline. X spans the width, Y runs from bore to outside."
    items["Opening"].description = "Gap along X at the crown, limited to 99% of the inner diameter."
    items["Curve"].description = "Complete outer reference path before cutting the crown."

    b = helpers["Builder"](ng, "Reference band and path")
    m = b.fmath
    g = b.node("NodeGroupInput").outputs
    band = b.node("GeometryNodeGroup", node_tree=ring)
    for key in ("Inner Diameter", "Width", "Thickness", "Top Width", "Top Thickness", "Edge Radius", "Material"):
        b.link(g[key], band.inputs[key])
    guide = band.outputs["Curve"]

    def choose(test, no, yes):
        sw = b.node("GeometryNodeSwitch", input_type="GEOMETRY")
        for key, src in (("Switch", test), ("False", no), ("True", yes)):
            b.link(src, sw.inputs[key])
        return sw.outputs[0]

    def stat(geometry, field, domain="POINT"):
        n = b.chain(geometry, "GeometryNodeAttributeStatistic", domain=domain)
        b.link(field, n.inputs["Attribute"])
        return n.outputs

    def capture(curve, field, label):
        n = b.chain(curve, "GeometryNodeCaptureAttribute", domain="POINT")
        n.capture_items.new("VECTOR", label)
        b.link(field, n.inputs[label])
        return n.outputs["Geometry"], b.chain(n.outputs[label], "ShaderNodeSeparateXYZ", "Vector").outputs

    def top(key):
        val = g["Top " + key]
        return b.switch(m("GREATER_THAN", val, 0), g[key], m("MAXIMUM", 0.05, val))

    b.section = "Read one cyclic profile"
    source = b.chain(g["Profile"], "GeometryNodeObjectInfo", "Object", transform_space="ORIGINAL")
    resample = b.chain(source.outputs["Geometry"], "GeometryNodeResampleCurve", "Curve")
    resample.inputs["Mode"].default_value = "Evaluated"
    section = resample.outputs[0]
    size = b.chain(section, "GeometryNodeAttributeDomainSize", component="CURVE")
    single = m("COMPARE", size.outputs["Spline Count"], 1)
    cyclic = stat(section, b.node("GeometryNodeInputSplineCyclic").outputs[0], "CURVE")["Min"]
    valid = m("MULTIPLY", single, cyclic)
    pos = b.node("GeometryNodeInputPosition").outputs[0]
    xy = b.chain(pos, "ShaderNodeSeparateXYZ", "Vector").outputs
    sx, sy = (stat(section, xy[i]) for i in (0, 1))
    u = m("SUBTRACT", m("DIVIDE", m("SUBTRACT", xy[0], sx["Min"]), sx["Range"]), 0.5)
    v = m("DIVIDE", m("SUBTRACT", xy[1], sy["Min"]), sy["Range"])
    normalized = b.vec(u, v, 0.)

    b.section = "Consistent winding"
    # Shoelace sum in normalized coordinates keeps both drawing directions usable.
    neighbor = b.node("GeometryNodeOffsetPointInCurve")
    neighbor.inputs["Offset"].default_value = 1
    nxt = b.node("GeometryNodeFieldAtIndex", domain="POINT", data_type="FLOAT_VECTOR")
    b.link(normalized, nxt.inputs["Value"])
    b.link(neighbor.outputs["Point Index"], nxt.inputs["Index"])
    cross = b.node("ShaderNodeVectorMath", operation="CROSS_PRODUCT")
    b.link(normalized, cross.inputs[0])
    b.link(nxt.outputs["Value"], cross.inputs[1])
    signed = stat(section, b.chain(cross.outputs[0], "ShaderNodeSeparateXYZ", "Vector").outputs["Z"])["Sum"]
    valid = m("MULTIPLY", valid, m("GREATER_THAN", m("ABSOLUTE", signed), 1e-6))
    reverse = b.chain(section, "GeometryNodeReverseCurve", "Curve")
    b.link(m("LESS_THAN", signed, 0.), reverse.inputs["Selection"])

    b.section = "Sweep the normalized profile"
    profile, uv = capture(reverse.outputs[0], normalized, "Section")
    direction = b.chain(pos, "ShaderNodeVectorMath", 0, operation="NORMALIZE").outputs[0]
    path, radial = capture(guide, direction, "Radial")
    sweep = b.chain(path, "GeometryNodeCurveToMesh", "Curve")
    b.link(profile, sweep.inputs["Profile Curve"])
    fraction = m("MULTIPLY", m("ADD", radial[2], 1.), 0.5)
    tw, tt = top("Width"), top("Thickness")

    def taper(base, crown):
        return m("ADD", base, m("MULTIPLY", fraction, m("SUBTRACT", crown, base)))

    r = m("ADD", m("MULTIPLY", g["Inner Diameter"], 0.5), m("MULTIPLY", uv[1], taper(g["Thickness"], tt)))
    y = m("MULTIPLY", uv[0], taper(g["Width"], tw))
    custom = b.set_position(sweep.outputs[0], b.vec(m("MULTIPLY", radial[0], r), y, m("MULTIPLY", radial[2], r)))
    body = choose(valid, band.outputs["Geometry"], custom)

    b.section = "Flat shoulder ends"
    gap = m("MINIMUM", g["Opening"], m("MULTIPLY", g["Inner Diameter"], 0.99))
    width = m("ADD", m("MAXIMUM", g["Width"], tw), 2.)
    height = m("ADD", m("ADD", m("MULTIPLY", g["Inner Diameter"], 0.5), m("MAXIMUM", g["Thickness"], tt)), 1.)
    cube = b.node("GeometryNodeMeshCube")
    b.link(b.vec(gap, width, height), cube.inputs["Size"])
    cut = b.chain(cube.outputs[0], "GeometryNodeTransform")
    b.link(b.vec(0., 0., m("MULTIPLY", height, 0.5)), cut.inputs["Translation"])
    diff = b.node("GeometryNodeMeshBoolean", operation="DIFFERENCE", solver="MANIFOLD")
    b.link(body, diff.inputs["Mesh 1"])
    b.link(cut.outputs[0], diff.inputs["Mesh 2"])
    result = choose(m("GREATER_THAN", gap, 1e-5), body, diff.outputs[0])
    paint = b.chain(result, "GeometryNodeSetMaterial")
    b.link(g["Material"], paint.inputs["Material"])
    out = b.node("NodeGroupOutput")
    b.link(paint.outputs[0], out.inputs["Geometry"])
    b.link(guide, out.inputs["Curve"])
    b.layout()
    return ng


if __name__ == "__main__":
    build_group()
