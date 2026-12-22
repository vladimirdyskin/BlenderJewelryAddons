"""Run in Blender with --factory-startup --background --python-exit-code 1."""
from pathlib import Path
import runpy
import bpy

assert bpy.app.background and not bpy.data.filepath
build = runpy.run_path(str(Path(__file__).resolve().parents[1] / "nodes" / "gn_gems_list_build.py"))["build_group"]
bpy.ops.mesh.primitive_cube_add(size=1)
gem = bpy.context.object
gem.name = "SampleGem"
curve = bpy.data.curves.new("GemTestCurve", "CURVE")
curve.dimensions = "3D"
spline = curve.splines.new("POLY")
spline.points.add(1)
spline.points[0].co = (-10, 0, 0, 1)
spline.points[1].co = (10, 0, 0, 1)
guide = bpy.data.objects.new("GemTestCurve", curve)
collection = bpy.data.collections.new("GemListTest")
bpy.context.scene.collection.children.link(collection)
collection.objects.link(guide)
ng = build()
modifier = guide.modifiers.new("Gems", "NODES")
modifier.node_group = ng
keys = {i.name: i.identifier for i in ng.interface.items_tree if i.item_type == "SOCKET" and i.in_out == "INPUT"}


def row(text, gap=0.1, offset=0.0):
    for name, value in (("List", text), ("Gap", gap), ("Offset", offset)):
        getattr(modifier.properties.inputs, keys[name]).value = value
    guide.update_tag()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    values = []
    for i in dg.object_instances:
        if not i.is_instance or i.parent.original != guide:
            continue
        assert i.object.original == gem
        values.append((round(i.matrix_world.translation.x, 4), round(i.matrix_world.to_scale().x, 4)))
    assert not list(guide.evaluated_get(dg).modifiers[0].node_warnings)
    return sorted(values)


assert row("1.2x6, 1.6x2") == [(-4.95, 1.2), (-3.65, 1.2), (-2.35, 1.2), (-0.85, 1.6),
                               (0.85, 1.6), (2.35, 1.2), (3.65, 1.2), (4.95, 1.2)]
assert row(" 2 X 1, 1x2 ", 0.2, 1.) == [(-0.7, 1.), (1., 2.), (2.7, 1.)]
assert row("2x1", offset=2.) == [(2., 2.)]
for invalid in ("", "2x", "x3", "bad", "5x8", "1x2, 2x-1", "2x1.2", "2x1x3", "2x3a", "0x2", "1x0"):
    assert row(invalid) == []
assert row("10x2", 0.) == [(-5., 10.), (5., 10.)]
assert row("10x2", 0., 0.5) == []
assert row("1x3") == [(-1.1, 1.), (0., 1.), (1.1, 1.)]
size = len(ng.nodes)
assert build() == ng and len(ng.nodes) == size
assert getattr(modifier.properties.inputs, keys["List"]).value == "1x3"
assert not any(not link.is_valid for link in ng.links)
assert row("0.01x256, 0.01x257", 0.) == []
assert row(",".join(["0.01x1"] * 129), 0.) == []
assert row("0.5x2, 2x2, 1x2", 0.) == [(-3.25, 0.5), (-2.5, 1.), (-1., 2.),
                                      (1., 2.), (2.5, 1.), (3.25, 0.5)]

# Direct link from the shank centerline, with no copied guide geometry.
ring = runpy.run_path(str(Path(__file__).resolve().parents[1] / "nodes" / "gn_ring_build.py"))["build_group"]()
fixture = bpy.data.node_groups.new("GemListTest", "GeometryNodeTree")
fixture.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
band = fixture.nodes.new("GeometryNodeGroup")
band.node_tree = ring
layout = fixture.nodes.new("GeometryNodeGroup")
layout.node_tree = ng
out = fixture.nodes.new("NodeGroupOutput")
fixture.links.new(band.outputs["Curve"], layout.inputs["Geometry"])
fixture.links.new(layout.outputs["Geometry"], out.inputs[0])
modifier.node_group = fixture

for diameter in (18., 20.):
    band.inputs["Inner Diameter"].default_value = diameter
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    geo = guide.evaluated_get(dg).evaluated_geometry()
    pc = geo.instances_pointcloud()
    attrs = pc.attributes
    assert [i.value for i in attrs["gem_order"].data] == list(range(8))
    assert [round(i.value, 3) for i in attrs["gem_size"].data] == [1.2]*3 + [1.6]*2 + [1.2]*3
    assert [round(i.value, 3) for i in attrs["gem_r"].data] == [0.6]*3 + [0.8]*2 + [0.6]*3
    assert [i.value for i in attrs["gem_mirror"].data] == [1.]*8
    centers = [i.matrix_world.translation.copy() for i in dg.object_instances
               if i.is_instance and i.parent.original == guide]
    assert len(centers) == 8
    for j, p in enumerate(centers):
        q = centers[-1-j]
        assert abs(p.x + q.x) < 1e-4 and abs(p.z - q.z) < 1e-4 and p.z > 0
        assert abs(p.length - (diameter/2 + 1.5)) < 0.001
        assert attrs["gem_up"].data[j].vector.dot(p.normalized()) > 0.9999
        assert abs(attrs["gem_along"].data[j].vector.dot(p.normalized())) < 0.001
print("Gems List on Curve checks passed")
