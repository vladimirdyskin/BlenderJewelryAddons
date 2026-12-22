"""My_Ornament: repeat one raised scroll in the local XY plane around Z.

Draw an open spline near the origin. Radius offsets it along +X before
rotation. A zero radius keeps the spline's existing offset from the origin.
Curve point radii vary the width. Realize keeps the copies as separate shells.
"""
import math
from pathlib import Path
import runpy

import bpy


GROUP_NAME = "My_Ornament"
SOCKETS = [
    ("Geometry", "NodeSocketGeometry", None, None, None),
    ("Count", "NodeSocketInt", 8, 1, 512),
    ("Radius", "NodeSocketFloat", 5.0, 0.0, 1000.0),
    ("Width", "NodeSocketFloat", 0.6, 0.01, 100.0),
    ("Thickness", "NodeSocketFloat", 0.3, 0.01, 100.0),
    ("Material", "NodeSocketMaterial", None, None, None),
    ("Realize", "NodeSocketBool", False, None, None),
]


def build_group(name=GROUP_NAME):
    """Reuse the current Scroll Ornament master, building it only when absent."""
    here = Path(__file__).parent
    scroll = bpy.data.node_groups.get("Scroll Ornament")
    if scroll is None:
        scroll = runpy.run_path(str(here / "gn_scroll_ornament_build.py"))["build_group"]()
    helpers = runpy.run_path(str(here / "gn_facet_ring_build.py"))
    ng = helpers["new_group"](name, SOCKETS)
    items = ng.interface.items_tree
    items["Radius"].description = "Shift the input along local X before repeating around Z."
    items["Realize"].description = "Convert instances to a mesh without merging intersecting shells."
    items["Width"].description = "Width where the input curve point radius is 1."
    b = helpers["Builder"](ng, "Scroll profile")
    g = b.node("NodeGroupInput").outputs
    shape = b.node("GeometryNodeGroup", node_tree=scroll)
    for key, src in (("Curve", "Geometry"), ("Width", "Width"), ("Thickness", "Thickness")):
        b.link(g[src], shape.inputs[key])
    for socket in shape.inputs:
        socket.hide = not socket.is_linked
    paint = b.chain(shape.outputs["Mesh"], "GeometryNodeSetMaterial")
    b.link(g["Material"], paint.inputs["Material"])
    offset = b.chain(paint.outputs[0], "GeometryNodeTransform")
    b.link(b.vec(g["Radius"], 0, 0), offset.inputs["Translation"])

    b.section = "Repeat around Z"
    # Coincident points allow one or two copies and zero radius.
    points = b.node("GeometryNodeMeshLine", mode="OFFSET")
    b.link(g["Count"], points.inputs["Count"])
    points.inputs["Offset"].default_value = (0, 0, 0)
    step = b.fmath("DIVIDE", math.tau, g["Count"])
    angle = b.fmath("MULTIPLY", b.node("GeometryNodeInputIndex").outputs[0], step)
    rot = b.node("FunctionNodeAxisAngleToRotation")
    rot.inputs["Axis"].default_value = (0, 0, 1)
    b.link(angle, rot.inputs["Angle"])
    array = b.chain(points.outputs["Mesh"], "GeometryNodeInstanceOnPoints", "Points")
    b.link(offset.outputs[0], array.inputs["Instance"])
    b.link(rot.outputs[0], array.inputs["Rotation"])
    real = b.chain(array.outputs[0], "GeometryNodeRealizeInstances")
    switch = b.node("GeometryNodeSwitch", input_type="GEOMETRY")
    b.link(g["Realize"], switch.inputs["Switch"])
    b.link(array.outputs[0], switch.inputs["False"])
    b.link(real.outputs[0], switch.inputs["True"])
    b.link(switch.outputs[0], b.node("NodeGroupOutput").inputs["Geometry"])
    b.layout()
    return ng


if __name__ == "__main__":
    build_group()
