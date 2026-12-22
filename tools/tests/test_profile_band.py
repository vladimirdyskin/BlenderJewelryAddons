"""Run in a disposable Blender process with --factory-startup --background."""
import math
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

import bpy
import bmesh

HERE = Path(__file__).resolve().parent
build_group = runpy.run_path(str(HERE.parent / "nodes" / "gn_profile_band_build.py"))["build_group"]
ring_tests = runpy.run_path(str(HERE / "test_ring.py"))


def sketch(points, cyclic=True):
    cu = bpy.data.curves.new("Section", "CURVE")
    cu.dimensions = "3D"
    spline = cu.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for p, (x, y) in zip(spline.points, points):
        p.co = (x, y, 0., 1.)
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new("Profile", cu)
    obj.location = (13, 20, -23)
    bpy.context.collection.objects.link(obj)
    return obj


def inspect(mesh, opening, diameter, width, thickness):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        assert len(bm.faces) and all(e.is_manifold and e.is_contiguous for e in bm.edges)
        assert all(v.is_manifold for v in bm.verts)
        # A closed band is a torus. A clean through-cut yields one genus-zero solid.
        assert len(bm.verts) - len(bm.edges) + len(bm.faces) == (2 if opening else 0)
        volume = bm.calc_volume(signed=True)
        assert volume > 0
        bottom = [v.co for v in bm.verts if abs(v.co.x) < 1e-4 and v.co.z < 0]
        assert abs(max(v.y for v in bottom) - min(v.y for v in bottom) - width) < 1e-4
        assert abs(min(v.z for v in bottom) + diameter / 2 + thickness) < 1e-4
        assert abs(max(v.z for v in bottom) + diameter / 2) < 1e-4
        if opening:
            half = min(opening, diameter * 0.99) / 2
            assert min(abs(v.co.x) for v in bm.verts if v.co.z > 0) > half - 1e-4
            for sign in (-1, 1):
                caps = [f for f in bm.faces
                        if all(abs(v.co.x - sign * half) < 1e-4 and v.co.z > 0 for v in f.verts)]
                assert caps and all(f.normal.x * sign < -0.999 for f in caps if f.calc_area() > 1e-8)
                assert sum(f.calc_area() for f in caps) > 0.01
        print("Band", diameter, "opening", opening, "verts", len(bm.verts), "volume", round(volume, 5))
        return volume
    finally:
        bm.free()


def main():
    assert bpy.app.background and not bpy.data.filepath
    ng = build_group()
    obj, md = ring_tests["object_with_group"](ng)
    probe, source = ring_tests["measure_guide"](ng)
    guide, _ = ring_tests["object_with_group"](probe)
    ids = {s.name: s.identifier for s in ng.interface.items_tree}
    nodes = len(ng.nodes)
    mat = bpy.data.materials.new("Metal")
    settings = {"Width": 2.4, "Thickness": 1.5, "Inner Diameter": 18., "Material": mat,
                "Opening": 0., "Top Width": 0., "Top Thickness": 0., "Profile": None}

    def check(**kw):
        settings.update(kw)
        for key, val in settings.items():
            getattr(md.properties.inputs, ids[key]).value = val
            source.inputs[key].default_value = val
        obj.update_tag()
        guide.update_tag()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        mesh = obj.evaluated_get(dg).data
        assert all(mesh.materials[idx].original == mat for idx in {p.material_index for p in mesh.polygons})
        d, w, t = settings["Inner Diameter"], settings["Width"], settings["Thickness"]
        ring_tests["check_path"](guide.evaluated_get(dg).data, d, t, settings["Top Thickness"] or t)
        return inspect(mesh, settings["Opening"], d, w, t)

    base = check()
    assert check(Opening=4.) < base
    points = [(3., 5.), (9., 5.), (6., 9.)]
    triangle = check(Profile=sketch(points), Opening=0.)
    # Pappus's theorem for a triangular section, centroid one third of the way up.
    reference = math.tau * (9 + 1.5 / 3) * 0.5 * 1.5 * 2.4
    assert abs(triangle / reference - 1) < 1e-4
    assert abs(check(Profile=sketch(points[::-1])) - triangle) < 1e-4
    assert check(Opening=4.) < triangle
    assert abs(check(Profile=sketch(points, cyclic=False), Opening=0.) - base) < 1e-4
    check(Profile=None, Opening=5.2, **{"Inner Diameter": 17., "Top Thickness": 2.1, "Top Width": 4.})
    check(Opening=20.)
    oval = sketch([(math.cos(i * math.tau / 32), math.sin(i * math.tau / 32)) for i in range(32)])
    check(Profile=oval, Opening=3.25, **{"Inner Diameter": 21., "Top Thickness": 1.1, "Top Width": 1.5})
    assert build_group() == ng and len(ng.nodes) == nodes
    assert all(link.is_valid for link in ng.links)
    assert {s.name: s.identifier for s in ng.interface.items_tree} == ids
    assert getattr(md.properties.inputs, ids["Profile"]).value == oval
    assert getattr(md.properties.inputs, ids["Opening"]).value == 3.25
    check()
    with TemporaryDirectory() as folder:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(folder) / "ProfileBand.blend"), copy=True)
    print("Profile, cut planes, topology, guide, material and rebuild verified")


if __name__ == "__main__":
    main()
