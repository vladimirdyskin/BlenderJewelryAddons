"""Exercise the validator in a disposable Blender 5.2 factory-startup scene."""
from pathlib import Path
import runpy

import bpy

assert bpy.app.background and not bpy.data.filepath
nodes = Path(__file__).resolve().parents[1] / "nodes"
validation = runpy.run_path(str(nodes / "gn_validation_build.py"))
build = validation["build_group"]
ng = build()
count = len(ng.nodes)
assert build() == ng and len(ng.nodes) == count
assert all(l.is_valid for l in ng.links)


def box(name, open_top=False):
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.scene.collection.objects.link(o)
    faces = [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if not open_top:
        faces.append((4, 5, 6, 7))
    o.data.from_pydata([(x, y, z) for z in (-0.1, 0.1) for x,y in ((0,0), (2,0), (2,2), (0,2))], [], faces)
    o.data.update()
    return o


def evaluate(obj):
    obj.update_tag()
    bpy.context.view_layer.update()
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get())


def warnings(modifier):
    return {w.message for w in modifier.node_warnings}


stock = box("Stock")
md = stock.modifiers.new("Check stock", "NODES")
md.node_group = ng
e = evaluate(stock)
assert [v.co[:] for v in e.data.vertices] == [v.co[:] for v in stock.data.vertices]
assert warnings(md) == {validation["WALL_WARNING"]}
getattr(md.properties.inputs, ng.interface.items_tree["Min Wall"].identifier).value = 0.2
evaluate(stock)
assert not warnings(md)
open_box = box("Open box", True)
check = open_box.modifiers.new("Check edges", "NODES")
check.node_group = ng
evaluate(open_box)
assert validation["EDGE_WARNING"] in warnings(check)

# Read scalar outputs as attributes on a disposable carrier.
wrapper = bpy.data.node_groups.new("Counters", "GeometryNodeTree")
wrapper.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
wrapper.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
valid = wrapper.nodes.new("GeometryNodeGroup")
valid.node_tree = ng
mesh = wrapper.nodes.new("NodeGroupInput").outputs[0]
wrapper.links.new(mesh, valid.inputs["Geometry"])
result = wrapper.nodes.new("GeometryNodeMeshCube").outputs[0]
fields = ("Non-Manifold Edges", "Thin Faces", "Close Pairs", "Gap Skipped")
for key in fields:
    store = wrapper.nodes.new("GeometryNodeStoreNamedAttribute")
    store.data_type = "INT"
    store.inputs["Name"].default_value = key
    wrapper.links.new(result, store.inputs[0])
    wrapper.links.new(valid.outputs[key], store.inputs["Value"])
    result = store.outputs[0]
wrapper.links.new(result, wrapper.nodes.new("NodeGroupOutput").inputs[0])


def counters(obj):
    mesh = evaluate(obj).data
    return tuple(mesh.attributes[key].data[0].value for key in fields)


md.node_group = wrapper
check.node_group = wrapper
assert counters(stock) == (0, 2, 0, 0), counters(stock)
assert counters(open_box)[0] == 4

bpy.ops.mesh.primitive_cube_add(size=1.)
gem = bpy.context.object
gem.name = "SampleGem"
curve = bpy.data.curves.new("Guide", "CURVE")
curve.dimensions = "3D"
spline = curve.splines.new("POLY")
spline.points.add(1)
spline.points[0].co = (-200, 0, 0, 1)
spline.points[1].co = (200, 0, 0, 1)
guide = bpy.data.objects.new("Metal and stones", curve)
bpy.context.scene.collection.objects.link(guide)
layout = guide.modifiers.new("Layout", "NODES")
layout.node_group = runpy.run_path(str(nodes / "gn_gems_list_build.py"))["build_group"]()
validate = guide.modifiers.new("Validation", "NODES")
validate.node_group = ng


def stones(text, gap, expected):
    for name, value in (("List", text), ("Gap", gap)):
        getattr(layout.properties.inputs, layout.node_group.interface.items_tree[name].identifier).value = value
    e = evaluate(guide)
    assert warnings(validate) == expected, warnings(validate)
    geometry = e.evaluated_geometry()
    return len(geometry.instances_pointcloud().points)


assert stones("1x3", 0.1, set()) == 3
assert stones("1x3", 0.01, {validation["GAP_WARNING"]}) == 3
assert stones("1x256", 0.1, set()) == 256
assert stones("1x257", 0.01, {validation["SKIP_WARNING"]}) == 257

# Append a mesh modifier to expose counts on a mesh host, using the same layout as input.
source = wrapper.nodes.new("GeometryNodeObjectInfo")
source.inputs["Object"].default_value = guide
wrapper.links.new(source.outputs["Geometry"], valid.inputs["Geometry"])
assert counters(stock) == (0, 0, 0, 1), counters(stock)
stones("1x4", 0.01, {validation["GAP_WARNING"]})
assert counters(stock) == (0, 0, 3, 0), counters(stock)
print("My_Validation checks passed")
