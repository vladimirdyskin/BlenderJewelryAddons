"""My_Chain: alternating elliptical wire links along open or cyclic splines.

Dimensions are outer dimensions. Clearance shortens the straight, fully
extended pitch (length - 2 * wire). Open rows are centered. Closed rows
use an even count and share slack over the whole loop. Use smooth paths
with a bend radius large compared with link length. Tight bends, sharp
corners and crossing paths require a separate interference check.
"""

import bpy

GROUP_NAME = "My_Chain"
SIZES = (
    ("Link Length", 5.0, 0.1, "Outer length along the curve tangent"),
    ("Link Width", 3.2, 0.1, "Outer width across the link"),
    ("Wire Diameter", 0.6, 0.01, "Round wire thickness"),
    ("Clearance", 0.12, 0.0, "Shorten the taut pitch by this distance on straight runs"),
)


def build_group():
    g = bpy.data.node_groups.get(GROUP_NAME) or bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    g.is_modifier = True
    g.nodes.clear()
    existing = {(s.in_out, s.name) for s in g.interface.items_tree if s.item_type == "SOCKET"}

    def socket(name, kind, direction="INPUT"):
        if (direction, name) not in existing:
            return g.interface.new_socket(name, in_out=direction, socket_type="NodeSocket" + kind)

    socket("Geometry", "Geometry")
    for name, default, minimum, description in SIZES:
        s = socket(name, "Float")
        if s is not None:
            s.default_value, s.min_value, s.description = default, minimum, description
            s.subtype = "DISTANCE"
    socket("Material", "Material")
    socket("Realize", "Bool")
    socket("Geometry", "Geometry", "OUTPUT")

    def node(kind, x, y, **params):
        nd = g.nodes.new(kind)
        nd.location = (x, y)
        for key, value in params.items():
            setattr(nd, key, value)
        return nd

    def put(nd, key, value):
        # Duplicate socket names occur on Trim Curve.
        inp = (nd.inputs[key] if isinstance(key, int) else
               next(i for i in nd.inputs if i.name == key and i.enabled))
        if isinstance(value, bpy.types.NodeSocket):
            g.links.new(value, inp)
        else:
            inp.default_value = value

    def math(op, a, b, x, y, label=""):
        nd = node("ShaderNodeMath", x, y, operation=op, label=label)
        put(nd, 0, a)
        if b is not None:
            put(nd, 1, b)
        return nd.outputs[0]

    def switch(kind, cond, a, b, x, y):
        nd = node("GeometryNodeSwitch", x, y, input_type=kind)
        put(nd, "Switch", cond)
        put(nd, "False", a)
        put(nd, "True", b)
        return nd.outputs[0]

    inputs = node("NodeGroupInput", -2600, 200).outputs
    length, width, wire, slack = (inputs[k] for k, *_ in SIZES)
    # Keep the opposite links separated even at high slack. The width
    # floor also bounds curvature of the ellipse at its narrow ends.
    minimum = math("MULTIPLY", wire, 4.2, -2400, 200)
    length = math("MAXIMUM", length, minimum, -2200, 200, "Usable length")
    major = math("SUBTRACT", length, wire, -2000, 0)
    limit = math("SUBTRACT", major, wire, -1800, 0, "Taut pitch")
    pitch = math("SUBTRACT", limit, slack, -1600, 0)
    floor = math("MULTIPLY", length, 0.5, -1800, -220)
    pitch = math("MAXIMUM", pitch, floor, -1400, 0, "Link pitch")

    # Measure each original spline before trimming the open ends.
    size = node("GeometryNodeSplineLength", -2000, 1000).outputs["Length"]
    loop = node("GeometryNodeInputSplineCyclic", -2000, 1250).outputs[0]
    minimum_loop = math("MULTIPLY", length, 4, -1800, 1550)
    needed = switch("FLOAT", loop, length, minimum_loop, -1600, 1550)
    short = math("LESS_THAN", size, needed, -1400, 1550)
    delete = node("GeometryNodeDeleteGeometry", -1200, 1550, domain="CURVE")
    put(delete, "Geometry", inputs["Geometry"])
    put(delete, "Selection", short)
    free = math("SUBTRACT", size, length, -1200, 600)
    steps = math("DIVIDE", free, pitch, -1000, 600)
    steps = math("FLOOR", steps, None, -800, 600)
    span = math("MULTIPLY", steps, pitch, -600, 350)
    excess = math("SUBTRACT", size, span, -400, 350)
    margin = math("MULTIPLY", excess, 0.5, -200, 350, "End margin")
    # Preserve a tangent when only one link fits on an open spline.
    end = math("SUBTRACT", size, margin, 0, 350)
    end = switch("FLOAT", steps, size, end, 200, 100)
    count = math("ADD", steps, 1, -600, 650)
    pair = math("MULTIPLY", pitch, 2, -1200, 950)
    pairs = math("DIVIDE", size, pair, -1000, 950)
    pairs = math("CEIL", pairs, None, -800, 950)
    even = math("MULTIPLY", pairs, 2, -600, 950, "Even count")
    count = switch("INT", loop, count, even, -400, 1000)
    cap = node("GeometryNodeCaptureAttribute", -200, 1500, domain="CURVE")
    cap.capture_items.new("INT", "Count")
    put(cap, "Geometry", delete.outputs[0])
    put(cap, "Count", count)
    opened = node("FunctionNodeBooleanMath", 0, 850, operation="NOT")
    put(opened, 0, loop)
    trim = node("GeometryNodeTrimCurve", 200, 1400, mode="LENGTH")
    put(trim, "Curve", cap.outputs["Geometry"])
    put(trim, "Selection", opened.outputs[0])
    put(trim, "Start", margin)
    put(trim, "End", end)
    points = node("GeometryNodeCurveToPoints", 400, 1400, mode="COUNT")
    put(points, "Curve", trim.outputs[0])
    put(points, "Count", cap.outputs["Count"])

    # Scale only the path of the ellipse, leaving the wire circular.
    minor = math("MINIMUM", width, length, -2000, -500)
    minor = math("SUBTRACT", minor, wire, -1800, -500)
    bound = math("MULTIPLY", wire, major, -1800, -750)
    bound = math("SQRT", bound, None, -1600, -750)
    bound = math("MULTIPLY", bound, 1.15, -1400, -750)
    minor = math("MAXIMUM", minor, bound, -1200, -500, "Minimum bend radius")
    wh = node("ShaderNodeCombineXYZ", -1000, -350)
    put(wh, "X", major)
    put(wh, "Y", minor)
    pos = node("GeometryNodeInputPosition", -1000, -600)
    xy = node("ShaderNodeVectorMath", -800, -350, operation="MULTIPLY")
    put(xy, 0, pos.outputs[0])
    put(xy, 1, wh.outputs[0])
    circle = node("GeometryNodeCurvePrimitiveCircle", -800, -50)
    put(circle, "Resolution", 64)
    put(circle, "Radius", 0.5)
    path = node("GeometryNodeSetPosition", -600, -50)
    put(path, "Geometry", circle.outputs["Curve"])
    put(path, "Position", xy.outputs[0])
    radius = math("MULTIPLY", wire, 0.5, -800, -750)
    section = node("GeometryNodeCurvePrimitiveCircle", -600, -500)
    put(section, "Resolution", 16)
    put(section, "Radius", radius)
    tube = node("GeometryNodeCurveToMesh", -400, -50)
    put(tube, "Curve", path.outputs[0])
    put(tube, "Profile Curve", section.outputs["Curve"])
    smooth = node("GeometryNodeSetShadeSmooth", -200, -50, domain="FACE")
    put(smooth, 0, tube.outputs[0])
    mat = node("GeometryNodeSetMaterial", 0, -50)
    put(mat, "Geometry", smooth.outputs[0])
    put(mat, "Material", inputs["Material"])

    # Frame each link with X tangent and Z alternating normal/binormal.
    index = node("GeometryNodeInputIndex", 400, 750)
    odd = math("MODULO", index.outputs[0], 2, 600, 750)
    cross = node("ShaderNodeVectorMath", 600, 1050, operation="CROSS_PRODUCT")
    put(cross, 0, points.outputs["Tangent"])
    put(cross, 1, points.outputs["Normal"])
    up = switch("VECTOR", odd, points.outputs["Normal"], cross.outputs[0], 800, 950)
    rot = node("FunctionNodeAxesToRotation", 1000, 950, primary_axis="X", secondary_axis="Z")
    put(rot, "Primary Axis", points.outputs["Tangent"])
    put(rot, "Secondary Axis", up)
    inst = node("GeometryNodeInstanceOnPoints", 1200, 1400)
    put(inst, "Points", points.outputs["Points"])
    put(inst, "Instance", mat.outputs[0])
    put(inst, "Rotation", rot.outputs[0])
    real = node("GeometryNodeRealizeInstances", 1400, 1000)
    put(real, "Geometry", inst.outputs[0])
    geo = switch("GEOMETRY", inputs["Realize"], inst.outputs[0], real.outputs[0], 1600, 1400)
    out = node("NodeGroupOutput", 1800, 1400)
    put(out, "Geometry", geo)
    return g


if __name__ == "__main__":
    build_group()
