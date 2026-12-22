"""Run with Blender --factory-startup --background --python-exit-code 1 --python tools/tests/test_ring.py."""
import math
from pathlib import Path
import runpy

import bmesh
import bpy


build_group = runpy.run_path(str(Path(__file__).resolve().parents[1] / "nodes/gn_ring_build.py"))["build_group"]


def measure_guide(group):
    """Sample position, tangent and normal at five points using a separate graph."""
    probe = bpy.data.node_groups.new("Guide probe", "GeometryNodeTree")
    probe.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    new = probe.nodes.new
    link = probe.links.new
    source = new("GeometryNodeGroup")
    source.node_tree = group
    sample = new("GeometryNodeSampleCurve")
    sample.mode = "FACTOR"
    link(source.outputs["Curve"], sample.inputs["Curves"])
    factor = new("ShaderNodeMath")
    factor.operation = "MULTIPLY"
    factor.inputs[1].default_value = 0.25
    link(new("GeometryNodeInputIndex").outputs[0], factor.inputs[0])
    link(factor.outputs[0], sample.inputs["Factor"])
    line = new("GeometryNodeMeshLine")
    line.inputs["Count"].default_value = 5
    pos = new("GeometryNodeSetPosition")
    link(line.outputs[0], pos.inputs["Geometry"])
    link(sample.outputs["Position"], pos.inputs["Position"])
    output = pos.outputs[0]
    for key in ("Tangent", "Normal"):
        store = new("GeometryNodeStoreNamedAttribute")
        store.data_type = "FLOAT_VECTOR"
        store.domain = "POINT"
        store.inputs["Name"].default_value = key
        link(output, store.inputs["Geometry"])
        link(sample.outputs[key], store.inputs["Value"])
        output = store.outputs["Geometry"]
    link(output, new("NodeGroupOutput").inputs["Geometry"])
    return probe, source


def object_with_group(group):
    obj = bpy.data.objects.new(group.name, bpy.data.meshes.new(group.name))
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new(group.name, "NODES")
    mod.node_group = group
    return obj, mod


def check_mesh(mesh, diameter, width, thickness, top_width, top_thickness):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    assert len(bm.faces) and all(e.is_manifold and e.is_contiguous for e in bm.edges)
    assert bm.calc_volume(signed=True) > 0
    assert all(f.calc_area() > 1e-9 for f in bm.faces)
    bm.free()
    points = [v.co for v in mesh.vertices]
    inside = diameter / 2
    assert abs(min(math.hypot(v.x, v.z) for v in points) - inside) < 1e-4
    for sign, w, t in ((-1, width, thickness), (1, top_width, top_thickness)):
        section = [v for v in points if abs(v.x) < 1e-4 and v.z * sign > 0]
        assert abs(max(v.y for v in section) * 2 - w) < 1e-4
        assert abs(max(abs(v.z) for v in section) - inside - t) < 1e-4


def check_path(mesh, diameter, thickness, top_thickness):
    p = [v.co for v in mesh.vertices]
    up = mesh.attributes["Normal"].data
    along = mesh.attributes["Tangent"].data
    assert (p[0] - p[4]).length < 1e-4
    assert abs(p[0].z + diameter / 2 + thickness) < 1e-4
    assert abs(p[2].z - diameter / 2 - top_thickness) < 1e-4
    assert abs(p[2].x) < 1e-4 and along[2].vector.x > 0.999
    for i, v in enumerate(p):
        assert abs(v.y) < 1e-5
        assert v.normalized().dot(up[i].vector) > 0.99
        assert abs(up[i].vector.dot(along[i].vector)) < 0.001


def main():
    group = build_group()
    ids = [i.identifier for i in group.interface.items_tree]
    count = len(group.nodes)
    ob, md = object_with_group(group)
    probe, source = measure_guide(group)
    guide, _ = object_with_group(probe)
    material = bpy.data.materials.new("Test metal")
    for d, w, t, tw, tt, r in ((18, 3, 1.5, 0, 0, 0.25), (15, 2, 1, 5, 2, 0), (22, 4, 2, 1, 1.1, 3)):
        values = {"Inner Diameter": d, "Width": w, "Thickness": t, "Top Width": tw,
                  "Top Thickness": tt, "Edge Radius": r, "Material": material}
        for key, value in values.items():
            ident = group.interface.items_tree[key].identifier
            getattr(md.properties.inputs, ident).value = value
            source.inputs[key].default_value = value
        ob.update_tag()
        assert build_group() == group and len(group.nodes) == count
        assert [i.identifier for i in group.interface.items_tree] == ids
        assert all(link.is_valid for link in group.links)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        mesh = ob.evaluated_get(dg).data
        assert mesh.materials[0].original == material
        check_mesh(mesh, d, w, t, tw or w, tt or t)
        check_path(guide.evaluated_get(dg).data, d, t, tt or t)
        print("Ring verified:", d, w, t, tw, tt, r, len(mesh.vertices))


if __name__ == "__main__":
    main()
