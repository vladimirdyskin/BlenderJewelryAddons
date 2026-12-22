"""Run with Blender --factory-startup --background --python-exit-code 1 --python tools/tests/test_ornament.py."""
import math
from pathlib import Path
import runpy

import bmesh
import bpy


build_group = runpy.run_path(str(Path(__file__).resolve().parents[1] / "nodes/gn_ornament_build.py"))["build_group"]


def islands(bm):
    unseen = set(bm.verts)
    while unseen:
        pending = [unseen.pop()]
        shell = []
        while pending:
            v = pending.pop()
            shell.append(v.co)
            for edge in v.link_edges:
                other = edge.other_vert(v)
                if other in unseen:
                    unseen.remove(other)
                    pending.append(other)
        yield shell


def check_shells(evaluated, count, radius, height, material):
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        assert mesh.materials[0].original == material
        bm.from_mesh(mesh)
        assert bm.faces and all(e.is_manifold and e.is_contiguous for e in bm.edges)
        assert bm.calc_volume(signed=True) > 0
        shells = list(islands(bm))
        assert len(shells) == count
        sectors = set()
        for points in shells:
            middle = sum(points[1:], points[0].copy()) / len(points)
            index = round(math.atan2(middle.y, middle.x) * count / math.tau) % count
            sectors.add(index)
            assert abs(math.hypot(middle.x, middle.y) - radius) < 1e-4
            assert abs(max(v.z for v in points) - height) < 1e-4
        assert len(sectors) == count
    finally:
        bm.free()
        evaluated.to_mesh_clear()


def main():
    group = build_group()
    previous = [i.identifier for i in group.interface.items_tree]
    size = len(group.nodes)
    scroll = bpy.data.node_groups["Scroll Ornament"]
    curve = bpy.data.curves.new("Motif", "CURVE")
    curve.dimensions = "3D"
    spline = curve.splines.new("POLY")
    spline.points.add(1)
    for p, y in zip(spline.points, (-1, 1)):
        p.co = (0, y, 0, 1)
        p.radius = 1
    ob = bpy.data.objects.new("Motif", curve)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new(group.name, "NODES")
    md.node_group = group
    mat = bpy.data.materials.new("Test metal")

    def set_input(key, value):
        getattr(md.properties.inputs, group.interface.items_tree[key].identifier).value = value
        ob.update_tag()

    set_input("Material", mat)
    for count, radius, height in ((1, 3.0, 0.2), (5, 6.0, 0.3), (12, 10.0, 0.45)):
        set_input("Count", count)
        set_input("Radius", radius)
        set_input("Thickness", height)
        set_input("Realize", False)
        assert build_group() == group and len(group.nodes) == size
        assert [i.identifier for i in group.interface.items_tree] == previous
        assert bpy.data.node_groups["Scroll Ornament"] == scroll
        assert all(link.is_valid for link in group.links)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        copies = sum(i.is_instance and i.parent and i.parent.original == ob for i in dg.object_instances)
        assert copies == count, copies
        set_input("Realize", True)
        bpy.context.view_layer.update()
        check_shells(ob.evaluated_get(dg), count, radius, height, mat)
        print("Ornament verified:", count, radius, height)


if __name__ == "__main__":
    main()
