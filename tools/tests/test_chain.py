"""Blender --factory-startup --background --python-exit-code 1 --python tools/tests/test_chain.py"""

from math import cos, sin, pi
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils.bvhtree import BVHTree


def make_curve(group, points, cyclic=False):
    curve = bpy.data.curves.new("Chain guide", "CURVE")
    curve.dimensions = '3D'
    spline = curve.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for p, co in zip(spline.points, points):
        p.co = (*co, 1)
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new("Chain", curve)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new('Chain', 'NODES')
    mod.node_group = group
    return obj


def set_param(obj, key, value):
    mod = obj.modifiers[0]
    socket = mod.node_group.interface.items_tree[key]
    getattr(mod.properties.inputs, socket.identifier).value = value
    obj.update_tag()


def links(obj):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return [i.matrix_world.copy() for i in dg.object_instances
            if i.is_instance and i.parent.original == obj]


def check_mesh(obj, count, material=None):
    set_param(obj, "Realize", True)
    bpy.context.view_layer.update()
    e = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = e.to_mesh()
    try:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        assert bm.calc_volume(signed=True) > 0
        assert all(edge.is_manifold for edge in bm.edges)
        assert len(mesh.vertices) == count * 64 * 16, len(mesh.vertices)
        if material:
            assert material in mesh.materials[:]
        bm.free()
        trees = []
        for i in range(count):
            start = i * 64 * 16
            points = [v.co.copy() for v in mesh.vertices[start:start + 64 * 16]]
            faces = [[j - start for j in f.vertices] for f in mesh.polygons[start:start + 64 * 16]]
            tree = BVHTree.FromPolygons(points, faces)
            for j, other in enumerate(trees):
                assert not tree.overlap(other), (i, j, "Wire collision")
            trees.append(tree)
    finally:
        e.to_mesh_clear()


def main():
    assert bpy.app.background
    build = runpy.run_path(str(Path(__file__).resolve().parents[1] / "nodes/gn_chain_build.py"))["build_group"]
    group = build()
    size = len(group.nodes)
    assert all(link.is_valid for link in group.links)
    line = make_curve(group, [(0, 0, 0), (30, 0, 0)])
    transforms = links(line)
    assert len(transforms) == 7, transforms
    for a, b in zip(transforms, transforms[1:]):
        pitch = (a.translation - b.translation).length
        assert abs(pitch - 3.68) < 1e-5
        assert abs(a.col[2].dot(b.col[2])) < 1e-5
        # One of the next centerline's two intersections with the
        # preceding link plane is inside its hole, the other outside.
        inner, outer = 2.5 - 0.6, 2.5
        assert abs(pitch - 2.2) + 0.3 < inner and pitch + 2.2 - 0.3 > outer
    assert abs(transforms[0].translation.x + transforms[-1].translation.x - 30) < 1e-5
    metal = bpy.data.materials.new("Wire")
    set_param(line, "Material", metal)
    check_mesh(line, 7, metal)
    assert build() == group and len(group.nodes) == size
    assert len(links(line)) <= 1
    check_mesh(line, 7, metal)
    set_param(line, "Realize", False)
    set_param(line, "Link Length", 6.0)
    assert len(links(line)) == 6
    for extent, count in [(0.1, 0), (5, 1), (6, 1), (9, 2)]:
        obj = make_curve(group, [(0, 0, 0), (0, extent, 0)])
        frames = links(obj)
        assert len(frames) == count, (extent, len(frames))
        if count == 1:
            assert abs(frames[0].translation.y - extent / 2) < 1e-5
            assert abs(frames[0].col[0].y) > 0.99, frames[0]
    for full, n, expected in [(False, 129, 8), (True, 256, 18)]:
        xy = [(10 * cos(i*pi/128), 10 * sin(i*pi/128), 0) for i in range(n)]
        chain = make_curve(group, xy, full)
        positions = links(chain)
        assert len(positions) == expected, (full, len(positions))
        assert all(abs(t.translation.length - 10) < 0.002 for t in positions)
        check_mesh(chain, expected)
    with TemporaryDirectory() as folder:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(folder) / "chain.blend"), copy=True)
    print("My_Chain: straight, arc, loop, short paths, rebuild and mesh checks passed")


if __name__ == '__main__':
    main()
