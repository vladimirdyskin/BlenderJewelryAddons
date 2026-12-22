"""My_Pave: single-spline guide projected onto a mesh by Pave Rows.

Keep pave_stone for Pave Cutters. gem_r and gem_size identify the unit
SampleGem instances for downstream metal tools. The remaining instances
are prongs and have zero gem radius and size.
"""

import bpy


GROUP_NAME = "My_Pave"
CONTROLS = (
    "Surface", "Rows", "Gem Size", "Gap", "Row Gap", "Seat Offset",
    "Row Offset", "Flip Normal", "Show Prongs", "Prong Size",
    "Prong Height", "Prong Z Offset", "Eraser",
)


def build_group():
    rows = bpy.data.node_groups["Pave Rows"]
    gem = bpy.data.objects["SampleGem"]
    prong = bpy.data.objects["SingleProng"]
    source = {s.name: s for s in rows.interface.items_tree
              if s.item_type == "SOCKET" and s.in_out == "INPUT"}
    g = bpy.data.node_groups.get(GROUP_NAME) or bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    g.is_modifier = True
    existing = {(s.in_out, s.name) for s in g.interface.items_tree if s.item_type == "SOCKET"}
    if ("OUTPUT", "Geometry") not in existing:
        g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for key in ("Geometry", *CONTROLS):
        if ("INPUT", key) in existing:
            continue
        src = source[key]
        dst = g.interface.new_socket(key, in_out="INPUT", socket_type=src.socket_type)
        for prop in ("min_value", "max_value", "default_value", "description"):
            if hasattr(src, prop):
                setattr(dst, prop, getattr(src, prop))
    g.nodes.clear()

    def node(kind, x, y):
        n = g.nodes.new(kind)
        n.location = (x, y)
        return n

    link = g.links.new
    inp = node("NodeGroupInput", -600, 0)
    pave = node("GeometryNodeGroup", -360, 0)
    pave.node_tree = rows
    pave.width = 185
    pave.inputs["Diam"].default_value = gem
    pave.inputs["Prongs"].default_value = prong
    pave.inputs["Realize"].default_value = False
    for name in ("Geometry", *CONTROLS):
        link(inp.outputs[name], pave.inputs[name])

    flag = node("GeometryNodeInputNamedAttribute", -100, -300)
    flag.data_type = "BOOLEAN"
    flag.inputs["Name"].default_value = "pave_stone"
    size = node("GeometryNodeSwitch", 100, -300)
    size.input_type = "FLOAT"
    link(flag.outputs["Attribute"], size.inputs["Switch"])
    size.inputs["False"].default_value = 0.0
    link(inp.outputs["Gem Size"], size.inputs["True"])
    radius = node("ShaderNodeMath", 300, -300)
    radius.operation = "MULTIPLY"
    link(size.outputs["Output"], radius.inputs[0])
    radius.inputs[1].default_value = 0.5
    geo = pave.outputs["Geometry"]
    for x, key, value in ((300, "gem_size", size.outputs["Output"]), (500, "gem_r", radius.outputs[0])):
        store = node("GeometryNodeStoreNamedAttribute", x, 0)
        store.domain = "INSTANCE"
        store.data_type = "FLOAT"
        store.inputs["Name"].default_value = key
        link(geo, store.inputs["Geometry"])
        link(value, store.inputs["Value"])
        geo = store.outputs["Geometry"]
    out = node("NodeGroupOutput", 700, 0)
    link(geo, out.inputs["Geometry"])
    return g


if __name__ == "__main__":
    build_group()
