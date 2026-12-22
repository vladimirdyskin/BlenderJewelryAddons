# SPDX-License-Identifier: GPL-3.0-or-later
"""Run in factory-startup background Blender with -- <MyAssets.blend> [QA folder]."""

import sys
from pathlib import Path

import bpy
import bmesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from jewel_tools import prong_overrides as ui
from tools.nodes.gn_prong_overrides import build


def fixture(name, coords):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], [])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for group in ("My_Stone", "My_Stone_Prongs"):
        mod = obj.modifiers.new(group, "NODES")
        mod.node_group = bpy.data.node_groups[group]
    return obj


def geometry(obj):
    bpy.context.view_layer.update()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(mesh.vertices) > 0
    return sorted(tuple(round(x, 5) for x in v.co) for v in mesh.vertices)


def param(mod, key, value):
    item = mod.node_group.interface.items_tree[key]
    getattr(mod.properties.inputs, item.identifier).value = value
    mod.id_data.update_tag()


def apply(obj, key, value=None, selected=(0,)):
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(obj.data)
    for v in bm.verts:
        v.select_set(v.index in selected)
    kwargs = {"reset": True} if value is None else {key: value}
    assert bpy.ops.mesh.jewel_prong_override(key=key, **kwargs) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    return geometry(obj)


def save_qa(obj, folder):
    for other in bpy.context.scene.objects:
        if other != obj:
            other.hide_render = True
            other.hide_set(True)
    scene = bpy.context.scene
    camera = bpy.data.objects.new("Top", bpy.data.cameras.new("Top"))
    scene.collection.objects.link(camera)
    camera.location = (0, 0, 10)
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 4.4
    scene.camera = camera
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.render.filepath = str(folder / "top.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "prongs.blend"))
    bpy.ops.render.render(write_still=True)


def main(library, output=None):
    with bpy.data.libraries.load(str(Path(library).resolve()), link=False) as (_, dst):
        dst.node_groups = ["My_Stone", "My_Stone_Prongs"]
    bpy.ops.object.select_all(action='DESELECT')
    obj = fixture("Individual Prongs", [(1, 0, 0), (-1, 0, 0)])
    auto = fixture("Automatic", [])
    corners = fixture("Corners", [])
    param(corners.modifiers[0], "Cut", "Princess")
    param(corners.modifiers[1], "V at Corners", True)
    baseline = [geometry(o) for o in (obj, auto, corners)]
    group = build()
    count = len(group.nodes)
    assert build() == group and len(group.nodes) == count
    assert all(l.is_valid for l in group.links)
    for o, before in zip((obj, auto, corners), baseline):
        assert geometry(o) == before, o.name

    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    ui.register()
    try:
        before = baseline[0]
        assert ui._default(obj, "tip") == "Round"
        for key, value in [("above", 0.4), ("diameter", 0.8), ("tilt", 0.15), ("tip", "Claw"),
                           ("set", True), ("cover", 60), ("height", 105), ("tip", "Tab")]:
            after = apply(obj, key, value)
            assert after != before, key
            assert [p for p in after if p[0] < 0] == [p for p in before if p[0] < 0], key
            before = after
        assert apply(obj, "all") == baseline[0]
        apply(obj, "above", 0.4, (0, 1))
        apply(obj, "above")
        param(obj.modifiers[1], "Above Table", 0.2)
        pts = geometry(obj)
        left, right = [max(p[2] for p in pts if p[0]*sign > 0) for sign in (-1, 1)]
        assert abs(left - right - 0.2) < 0.001
        apply(obj, "all", selected=(0, 1))
        if output:
            param(obj.modifiers[1], "Above Table", 0)
            apply(obj, "tip", "Claw")
            apply(obj, "set", True)
            apply(obj, "diameter", 0.65)
            apply(obj, "cover", 75)
            save_qa(obj, Path(output).resolve())
    finally:
        ui.unregister()
    print("PASS: shared defaults, individual overrides, resets and multi-selection")


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:])
