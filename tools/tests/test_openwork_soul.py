"""Background regression and top-view contact sheet for the eight openwork layouts."""
import math
from pathlib import Path
import runpy

import bmesh
import bpy
from mathutils import geometry

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dist/qa/openwork"
BUILD = runpy.run_path(str(ROOT / "tools/nodes/gn_openwork_build.py"))
BAR = 0.6
FRAME = 1.0
X, Y = 12.7, 8.3


def set_inputs(ob, values):
    md = ob.modifiers[0]
    for key, value in values.items():
        ident = md.node_group.interface.items_tree[key].identifier
        getattr(md.properties.inputs, ident).value = value
    ob.update_tag()


def evaluate(ob, cutter):
    set_inputs(ob, {"Show Cutter": cutter})
    bpy.context.view_layer.update()
    mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges), ob.name
    if not cutter:
        volume = bm.calc_volume(signed=True)
        assert 0 < volume < 4 * X * Y
        bm.free()
        return volume
    unseen = set(bm.verts)
    holes = []
    while unseen:
        stack = [unseen.pop()]
        points = []
        while stack:
            v = stack.pop()
            if v.co.z > 0:
                points.append(v.co.xy)
            for e in v.link_edges:
                other = e.other_vert(v)
                if other in unseen:
                    unseen.remove(other)
                    stack.append(other)
        hull = [points[i] for i in geometry.convex_hull_2d(points)]
        area = abs(sum(a.cross(b) for a, b in zip(hull, hull[1:] + hull[:1]))) / 2
        holes.append((area, hull))
    bm.free()
    return holes


def gap(a, b):
    best = math.inf
    for p in a:
        for u, v in zip(b, b[1:] + b[:1]):
            delta = v - u
            t = max(0, min(1, (p - u).dot(delta) / delta.length_squared))
            best = min(best, (p - (u + delta * t)).length)
    return best


def verify(ob, shape, staggered, angle):
    holes = evaluate(ob, True)
    frame = min(min(X - abs(v.x), Y - abs(v.y)) for _, pts in holes for v in pts)
    assert frame >= FRAME - 1e-4, (ob.name, frame)
    biggest = max(area for area, _ in holes)
    full = [pts for area, pts in holes if abs(area - biggest) < 1e-4]
    rows = {}
    for pts in full:
        x = (max(p.x for p in pts) + min(p.x for p in pts)) / 2
        y = (max(p.y for p in pts) + min(p.y for p in pts)) / 2
        rows.setdefault(round(y, 4), []).append((x, pts))
    row1, row2 = [sorted(rows[y]) for y in sorted(rows)[:2]]
    pitch = row1[1][0] - row1[0][0]
    offset = abs(math.remainder(row1[0][0] - row2[0][0], pitch))
    assert abs(offset - (pitch / 2 if staggered else 0)) < 1e-4
    x0, first = row1[1]
    candidates = [row1[0][1]] + [pts for x, pts in row2 if abs(x - x0) < pitch * 0.75]
    web = min(min(gap(first, neighbor), gap(neighbor, first)) for neighbor in candidates)
    assert web >= BAR - 1e-4, web
    if not angle:
        assert abs(web - BAR) < 1e-4, web
    if shape in ("Diamond", "Oval"):
        for a, size in ((angle, 3.1), (angle + math.pi / 2, 2.0)):
            proj = [p.x * math.cos(a) + p.y * math.sin(a) for p in first]
            assert abs(max(proj) - min(proj) - size) < 1e-4
    else:
        assert len(first) == (4 if shape == "Square" else 48)
        assert abs(pitch - BAR - 3.1) < 1e-4
    cutoff = 0.8 * biggest
    set_inputs(ob, {"Min Hole Area": cutoff})
    filtered = evaluate(ob, True)
    assert len(filtered) == sum(area >= cutoff for area, _ in holes)
    set_inputs(ob, {"Min Hole Area": 0.2})
    volume = evaluate(ob, False)
    expected = 4 * X * Y - sum(area for area, _ in holes if area >= 0.2)
    assert abs(volume - expected) < 1e-3, (volume, expected)
    print(ob.name, f"holes={len(holes)} filtered={len(filtered)} frame={frame:.4f} web={web:.4f} volume={volume:.3f}")
    return len(filtered) < len(holes)


def main():
    assert bpy.app.background and not bpy.data.filepath
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "NONE"
    OUT.mkdir(exist_ok=True, parents=True)
    with bpy.data.libraries.load(str(ROOT / "jewelry_suite/assets/JewelryParts.blend")) as (_, data):
        data.node_groups = ["My_Openwork"]
    ng = data.node_groups[0]
    old = {s.name: s.identifier for s in ng.interface.items_tree}
    assert BUILD["build_group"]() == ng
    ids = [s.identifier for s in ng.interface.items_tree]
    assert BUILD["build_group"]() == ng
    assert ids == [s.identifier for s in ng.interface.items_tree]
    assert all(ng.interface.items_tree[k].identifier == v for k, v in old.items() if k != "Geometry")
    assert all(link.is_valid for link in ng.links)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "openwork.blend"))
    clipped = 0
    for i, shape in enumerate(BUILD["SHAPES"]):
        for j, staggered in enumerate((False, True)):
            bpy.ops.mesh.primitive_cube_add(location=((i - 1.5) * 27, (0.5 - j) * 18, 0))
            ob = bpy.context.object
            ob.name = shape + (" Staggered" if staggered else " Straight")
            ob.dimensions = (2 * X, 2 * Y, 1)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            ob.color = (0.75, 0.47, 0.19, 1)
            ob.modifiers.new("My_Openwork", "NODES").node_group = ng
            angle = math.radians(27) if shape in ("Diamond", "Oval") else 0.0
            if shape == "Diamond" and staggered:
                assert evaluate(ob, False) > 0
                holes = evaluate(ob, True)
                k = 1 - 0.8 * math.hypot(4.8, 4) / (4.8 * 4)
                assert abs(max(a for a, _ in holes) - 4.8 * 4 * k * k / 2) < 1e-4
            set_inputs(ob, {"Shape": shape, "Staggered": staggered, "Hole Angle": angle,
                            "Hole Length": 3.1, "Hole Width": 2.0, "Min Hole Area": 0.0,
                            "Frame Width": FRAME, "Bar Width": BAR})
            if shape == "Oval" and not staggered:
                set_inputs(ob, {"Hole Angle": math.radians(-62)})
                verify(ob, shape, staggered, math.radians(-62))
                set_inputs(ob, {"Hole Angle": angle, "Min Hole Area": 0.0})
            if shape == "Diamond" and staggered:
                set_inputs(ob, {"Hole Angle": 0.0})
                set_inputs(ob, {"Fast Solver": False})
                verify(ob, shape, staggered, 0)
                set_inputs(ob, {"Fast Solver": True})
                set_inputs(ob, {"Hole Angle": angle, "Min Hole Area": 0.0})
            clipped += verify(ob, shape, staggered, angle)
    assert clipped
    bpy.ops.object.camera_add(location=(0, 0, 60))
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 110
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "OBJECT"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = 1760
    scene.render.resolution_y = 620
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(OUT / "top.png")
    bpy.ops.wm.save_mainfile()
    bpy.ops.render.render(write_still=True)
    print("Openwork regression passed")


if __name__ == "__main__":
    main()
