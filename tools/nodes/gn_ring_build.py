"""My_Ring: closed band and its cyclic outer guide. Ring axis Y, crown +Z.

Width and Thickness describe the bottom section. A zero top value inherits
the corresponding bottom dimension. The bore stays cylindrical throughout.
The guide starts at -Z, runs through +Z at half length, and faces out.
"""
from pathlib import Path
import runpy

import bpy


GROUP_NAME = "My_Ring"
SOCKETS = [
    ("Inner Diameter", "NodeSocketFloat", 18.0, 1.0, 200.0),
    ("Width", "NodeSocketFloat", 3.0, 0.05, 100.0),
    ("Thickness", "NodeSocketFloat", 1.5, 0.05, 50.0),
    ("Top Width", "NodeSocketFloat", 0.0, 0.0, 100.0),
    ("Top Thickness", "NodeSocketFloat", 0.0, 0.0, 50.0),
    ("Edge Radius", "NodeSocketFloat", 0.25, 0.0, 50.0),
    ("Material", "NodeSocketMaterial", None, None, None),
]


def build_group(name=GROUP_NAME):
    helpers = runpy.run_path(str(Path(__file__).with_name("gn_facet_ring_build.py")))
    ng = helpers["new_group"](name, SOCKETS)
    items = ng.interface.items_tree
    if "Curve" not in items:
        ng.interface.new_socket(name="Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for key in ("Width", "Thickness"):
        items["Top " + key].description = f"Dimension at the crown. Set to zero to use {key}."
    items["Edge Radius"].description = "Limited by the narrowest section. Zero gives a sharp edge."
    items["Curve"].description = "Cyclic outer centerline with the crown halfway along its length."
    b = helpers["Builder"](ng, "Band dimensions")
    m = b.fmath
    g = b.node("NodeGroupInput").outputs
    ri = m("MULTIPLY", g["Inner Diameter"], 0.5)

    def delta(key):
        top = g["Top " + key]
        return b.switch(m("GREATER_THAN", top, 0), 0,
                        m("SUBTRACT", m("MAXIMUM", top, 0.05), g[key]))

    dw = delta("Width")
    dt = delta("Thickness")
    wmin = m("ADD", g["Width"], m("MINIMUM", dw, 0))
    tmin = m("ADD", g["Thickness"], m("MINIMUM", dt, 0))
    limit = m("MULTIPLY", m("MINIMUM", wmin, tmin), 0.49)
    radius = m("MINIMUM", g["Edge Radius"], limit)
    rounded = m("GREATER_THAN", radius, 0.0001)

    def capture(curve, label):
        cap = b.chain(curve, "GeometryNodeCaptureAttribute", domain="POINT")
        cap.capture_items.new("VECTOR", label)
        b.link(b.node("GeometryNodeInputPosition").outputs[0], cap.inputs[label])
        return cap.outputs["Geometry"], b.chain(cap.outputs[label], "ShaderNodeSeparateXYZ", "Vector").outputs

    b.section = "Cyclic path and outward guide"
    path = b.node("GeometryNodeCurvePrimitiveCircle", mode="RADIUS")
    path.inputs["Resolution"].default_value = 384
    circle, xy = capture(path.outputs["Curve"], "Unit circle")
    x, z = m("MULTIPLY", xy[1], -1), m("MULTIPLY", xy[0], -1)
    fraction = m("MULTIPLY", m("ADD", z, 1), 0.5)
    extra_depth = m("MULTIPLY", dt, fraction)
    ro = m("ADD", m("ADD", ri, g["Thickness"]), extra_depth)

    def point(r, y):
        return b.vec(m("MULTIPLY", r, x), y, m("MULTIPLY", r, z))

    guide = b.set_position(circle, point(ro, 0))
    normal = b.chain(guide, "GeometryNodeSetCurveNormal", "Curve")
    normal.inputs["Mode"].default_value = "Free"
    # The outer normal of a tapered band is not exactly radial at the shoulders.
    outward = b.node("ShaderNodeVectorMath", operation="CROSS_PRODUCT")
    b.link(b.node("GeometryNodeInputTangent").outputs[0], outward.inputs[0])
    outward.inputs[1].default_value = (0, 1, 0)
    b.link(outward.outputs[0], normal.inputs["Normal"])

    b.section = "Rounded cross section"
    rect = b.node("GeometryNodeCurvePrimitiveQuadrilateral", mode="RECTANGLE")
    b.link(g["Width"], rect.inputs["Width"])
    b.link(g["Thickness"], rect.inputs["Height"])
    fillet = b.chain(rect.outputs[0], "GeometryNodeFilletCurve", "Curve")
    fillet.inputs["Mode"].default_value = "Poly"
    fillet.inputs["Count"].default_value = 6
    b.link(b.switch(rounded, 0, radius), fillet.inputs["Radius"])
    profile, uv = capture(fillet.outputs[0], "Profile")
    sweep = b.chain(circle, "GeometryNodeCurveToMesh", "Curve")
    b.link(profile, sweep.inputs["Profile Curve"])

    b.section = "Taper and finish"
    # Move each corner as a rigid arc to preserve circular fillets.
    half_change = m("MULTIPLY", m("MULTIPLY", dw, fraction), 0.5)
    y = m("ADD", uv[0], m("MULTIPLY", half_change, m("SIGN", uv[0])))
    r = m("ADD", m("ADD", ri, m("MULTIPLY", g["Thickness"], 0.5)), uv[1])
    r = m("ADD", r, b.switch(m("GREATER_THAN", uv[1], 0), 0, extra_depth))
    band = b.set_position(sweep.outputs[0], point(r, y))
    smooth = b.chain(band, "GeometryNodeSetShadeSmooth", "Mesh", domain="FACE")
    b.link(rounded, smooth.inputs["Shade Smooth"])
    paint = b.chain(smooth.outputs[0], "GeometryNodeSetMaterial")
    b.link(g["Material"], paint.inputs["Material"])
    out = b.node("NodeGroupOutput")
    b.link(paint.outputs[0], out.inputs["Geometry"])
    b.link(normal.outputs["Curve"], out.inputs["Curve"])
    b.layout()
    return ng


if __name__ == "__main__":
    build_group()
