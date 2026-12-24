# SPDX-License-Identifier: GPL-3.0-or-later
"""Patch the local My_Stone_Prongs group without rebuilding the stone library."""

import bpy


def build():
    group = bpy.data.node_groups["My_Stone_Prongs"]
    if group.library:
        raise RuntimeError("A local copy of My_Stone_Prongs is required")
    if group.get("jewel_prong_overrides") == 1:
        return group
    nodes = group.nodes
    connect = group.links.new
    # Snapshot the sockets before rewiring. Shared V and automatic placement
    # calculations must stay outside the per-point evaluation zone.
    edges = [(l.from_socket, l.to_socket) for l in group.links]
    source = {b: a for a, b in edges}

    def frame(n):
        return n.parent.label if n.parent else ""

    def unique(items):
        item, = items
        return item

    gi = unique(n for n in nodes if n.type == "GROUP_INPUT")
    place = unique(n for n in nodes if n.type == "INSTANCE_ON_POINTS" and frame(n) != "V Prong")
    tip = unique(n for n in nodes if n.type == "MENU_SWITCH" and "Claw" in n.inputs)   # not Layout
    assert [i.name for i in tip.inputs[1:4]] == ["Round", "Claw", "Tab"]
    stone = {source[n.inputs["Value"]].node.inputs["Name"].default_value: n.outputs["Value"]
             for n in nodes if n.type == "SAMPLE_INDEX" and frame(n) == "Stone Attributes"}
    controls = {
        "above": ("FLOAT", gi.outputs["Above Table"]),
        "diameter": ("FLOAT", gi.outputs["ø"]),
        "tilt": ("FLOAT", stone["set_tilt"]),
        "set": ("BOOLEAN", stone["set_on"]),
        "cover": ("FLOAT", gi.outputs["Set Cover"]),
        "height": ("FLOAT", gi.outputs["Set Height"]),
        "tip": ("INT", tip.outputs["Output"]),
    }
    reach = unique(b.node for a, b in edges if a == gi.outputs["ø"] and frame(b.node) == "Prong Sites")
    keep = unique(source[i] for i in reach.inputs if i.is_linked and source[i] != gi.outputs["ø"])
    heights = {a for a, b in edges if frame(a.node) == "Heights" and frame(b.node) == "V Prong"}
    bottom = unique(s for s in heights if s.node.operation == "SUBTRACT")
    dome = unique(s for s in heights if s.node.operation == "ADD")
    flat = source[bottom.node.inputs[0]]
    points = source[place.inputs["Points"]]
    selection = source[place.inputs["Selection"]]
    rotation = source[place.inputs["Rotation"]]
    realized = unique(b.node for a, b in edges if a.node == place)

    def node(kind, x, y, **props):
        n = nodes.new(kind)
        for key, val in props.items():
            setattr(n, key, val)
        n.location = x, y
        n.select = False
        return n

    def math(op, left, right, x, y):
        n = node("ShaderNodeMath", x, y, operation=op)
        connect(left, n.inputs[0])
        if right is not None:
            connect(right, n.inputs[1])
        return n.outputs[0]

    start = node("GeometryNodeForeachGeometryElementInput", -850, 430)
    end = node("GeometryNodeForeachGeometryElementOutput", 4000, 850, domain="POINT")
    start.pair_with_output(end)
    start.label = end.label = "Individual Prongs"
    end.generation_items[0].name = "Prongs"
    end.input_items.new("ROTATION", "Orientation")
    for key, (kind, _) in controls.items():
        end.input_items.new(kind, key.title())
    connect(points, start.inputs["Geometry"])
    connect(selection, start.inputs["Selection"])
    connect(rotation, start.inputs["Orientation"])
    connect(start.outputs["Element"], place.inputs["Points"])
    connect(start.outputs["Orientation"], place.inputs["Rotation"])
    group.links.remove(place.inputs["Selection"].links[0])
    place.inputs["Selection"].default_value = True
    connect(realized.outputs["Geometry"], end.inputs["Prongs"])
    for a, b in edges:
        if a.node == realized:
            group.links.remove(next(link for link in b.links if link.from_socket == a))
            connect(end.outputs["Prongs"], b)

    fields = {}
    for index, (key, (kind, default)) in enumerate(controls.items()):
        y = 2900 - index * 550
        name = "jt_prong_" + key
        enabled = node("GeometryNodeInputNamedAttribute", -1530, y, data_type="BOOLEAN")
        enabled.inputs["Name"].default_value = name + "_use"
        attr = node("GeometryNodeInputNamedAttribute", -1530, y - 230, data_type=kind)
        attr.inputs["Name"].default_value = name
        switch = node("GeometryNodeSwitch", -1220, y, input_type=kind)
        switch.label = key.title()
        connect(enabled.outputs["Attribute"], switch.inputs["Switch"])
        connect(default, switch.inputs["False"])
        connect(attr.outputs["Attribute"], switch.inputs["True"])
        fields[key] = switch.outputs["Output"]
        connect(fields[key], start.inputs[key.title()])

    # Radius for the point offset is evaluated on the outline itself. The
    # automatic Round/Emerald branches still use the original group diameter.
    axis = math("MULTIPLY", fields["diameter"], keep, -970, -1200)
    local = {key: start.outputs[key.title()] for key in controls}
    tab = math("MULTIPLY", local["diameter"], keep, -550, -800)
    angle = math("ABSOLUTE", local["tilt"], None, -550, -1100)
    tangent = math("TANGENT", angle, None, -350, -1100)
    depth = math("MULTIPLY", local["diameter"], tangent, -150, -1100)
    floor = math("SUBTRACT", flat, depth, 50, -1100)
    top = math("ADD", stone["gem_table"], local["above"], -550, -1400)
    replacements = {default: local[key] for key, (_, default) in controls.items()}
    replacements.update({bottom: floor, dome: top})
    for a, b in edges:
        section = frame(b.node)
        if a.node == reach and section in {"Tab", "Outline Sites"}:
            connect(tab if section == "Tab" else axis, b)
        elif a in replacements and section != "V Prong" and b.node != reach:
            # Preserve the old scalar height chain for V corners.
            if section == "Heights" and b.node.operation != "COSINE":
                continue
            connect(replacements[a], b)
    bad = [link.to_node.name for link in group.links if not link.is_valid]
    if bad:
        raise RuntimeError("Invalid links after the patch: %s" % bad)
    group["jewel_prong_overrides"] = 1
    group.update_tag()
    return group
