"""Blender --factory-startup --background --python-exit-code 1 --python tools/tests/test_pave.py

Load only the master Pave Rows dependency from MyAssets.blend. Never write to it.
"""

from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

import bpy


def create_test(group):
    mesh = bpy.data.meshes.new("Pave plate")
    mesh.from_pydata([(-10,-5,0), (10,-5,0), (10,5,0), (-10,5,0)], [], [(0,1,2,3)])
    mesh.update()
    surface = bpy.data.objects.new("Pave plate", mesh)
    bpy.context.collection.objects.link(surface)
    guide = bpy.data.curves.new("Guide", "CURVE")
    guide.dimensions = '3D'
    spline = guide.splines.new('POLY')
    spline.points.add(1)
    spline.points[0].co = (-5,0,1,1)
    spline.points[1].co = (5,0,1,1)
    obj = bpy.data.objects.new("Guide", guide)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new(group.name, "NODES")
    mod.node_group = group

    def put(name, value):
        sock = group.interface.items_tree[name]
        getattr(mod.properties.inputs, sock.identifier).value = value
        obj.update_tag()

    put("Surface", surface)
    put("Gem Size", 1.2)
    put("Seat Offset", 0.1)
    return obj, put


def measure(obj, rows, prongs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    geo = obj.evaluated_get(dg).evaluated_geometry()
    cloud = geo.instances_pointcloud()
    a = cloud.attributes
    flags = [v.value for v in a["pave_stone"].data]
    for key, expected in (("gem_size", 1.2), ("gem_r", 0.6)):
        values = [v.value for v in a[key].data]
        assert len(values) == len(flags)
        assert all(abs(v - (expected if stone else 0)) < 1e-5 for stone, v in zip(flags, values))
    gems, pins = [], []
    for i in dg.object_instances:
        if i.is_instance and i.parent.original == obj:
            assert i.object.original.name in ("SampleGem", "SingleProng"), i.object.name
            bucket = gems if i.object.original.name == "SampleGem" else pins
            bucket.append(i.matrix_world.translation.copy())
    assert len(gems) == sum(flags) > 0
    assert len(pins) == len(flags) - len(gems) and bool(pins) == prongs
    assert len({round(v.y, 3) for v in gems}) == rows
    assert all(abs(v.z - 0.1) < 1e-4 for v in gems)
    print("Pave rows", rows, "gems", len(gems), "prongs", len(pins))
    return len(gems)


def main():
    assert bpy.app.background
    if "Pave Rows" not in bpy.data.node_groups:
        library = Path.home() / "Documents/Blender/AssetLibrary/MyAssets.blend"
        with bpy.data.libraries.load(str(library), link=False) as (_, target):
            target.node_groups = ["Pave Rows"]
    build = runpy.run_path(str(Path(__file__).resolve().parents[1] / "nodes/gn_pave_build.py"))["build_group"]
    group = build()
    n = len(group.nodes)
    assert all(link.is_valid for link in group.links)
    guide, put = create_test(group)
    put("Rows", 1)
    one = measure(guide, 1, True)
    put("Rows", 3)
    three = measure(guide, 3, True)
    assert three > 2 * one
    put("Show Prongs", False)
    assert build() == group and len(group.nodes) == n
    assert measure(guide, 3, False) == three
    with TemporaryDirectory() as folder:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(folder) / "pave.blend"), copy=True)
    print("My_Pave rows, stone attributes and rebuild passed")


if __name__ == "__main__":
    main()
