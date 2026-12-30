"""Background regression: stones of My_Gems_Curve stay visible to Gem Map after Smooth by Angle."""
import os
from pathlib import Path
import runpy

import bpy

ROOT = Path(__file__).resolve().parents[2]
CURVE = runpy.run_path(str(ROOT / "tools/nodes/gn_gems_curve_build.py"))
JC = runpy.run_path(str(ROOT / "jewel_tools/jc_gem_instances.py"))


def smooth_group():
    lib = os.path.join(bpy.utils.system_resource("DATAFILES"), "assets/nodes/geometry_nodes_essentials.blend")
    with bpy.data.libraries.load(lib) as (_, dst):
        dst.node_groups = ["Smooth by Angle"]
    return dst.node_groups[0]


def stone(name, tagged):
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.5, depth=0.6)
    ob = bpy.context.object
    ob.name = name
    if tagged:
        ob["gem"] = {"cut": "OVAL", "stone": "RUBY"}
    return ob


def row(gem, **values):
    bpy.ops.curve.primitive_bezier_curve_add(radius=6)
    ob = bpy.context.object
    md = ob.modifiers.new("Gems", "NODES")
    md.node_group = bpy.data.node_groups["My_Gems_Curve"]
    for item in md.node_group.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name in {"Diam", *values}:
            value = gem if item.name == "Diam" else values[item.name]
            getattr(md.properties.inputs, item.identifier).value = value
    return ob


def gems(ob):
    """Камни объекта: найденные самим JewelCraft (инстанс объекта с "gem") и нашим модулем."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = [d.matrix_world.copy() for d in dg.object_instances
           if d.is_instance and d.parent.original == ob and "gem" in d.instance_object]
    ours = [(d.matrix_world.copy(), p["gem"]["cut"], p["gem"]["stone"])
            for d, p, parent in JC["_mesh_gems"](dg) if parent == ob]
    return out, ours


def places(matrices):
    return sorted(tuple(round(v, 4) for r in m for v in r) for m in matrices)


def check(smooth, name, values):
    ob = row(stone(name, True), **values)
    native, ours = gems(ob)
    assert native and not ours, (name, len(native), len(ours))
    for _ in range(2):  # второй Smooth by Angle ничего не меняет
        ob.modifiers.new("Smooth", "NODES").node_group = smooth
        ob.update_tag()
        after, ours = gems(ob)
        assert not after, "Smooth by Angle keeps the object reference: test no longer covers the case"
        assert places(m for m, _, _ in ours) == places(native), (name, len(native), len(ours))
        assert {(c, s) for _, c, s in ours} == {("OVAL", "RUBY")}
    print(name, len(ours), "stones")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    CURVE["build_group"]()
    smooth = smooth_group()
    check(smooth, "Plain", {})
    check(smooth, "Mirrored", {"XMirror": True, "Gem Size": 0.8})
    check(smooth, "Auto", {"Auto Size": True, "Curve R Min": 0.5, "Curve R Max": 1.0})

    # без метки "gem" объект — не камень ни до, ни после Smooth by Angle
    ob = row(stone("Bead", False))
    ob.modifiers.new("Smooth", "NODES").node_group = smooth
    assert gems(ob) == ([], [])
    print("JC GEM INSTANCES OK")


main()
