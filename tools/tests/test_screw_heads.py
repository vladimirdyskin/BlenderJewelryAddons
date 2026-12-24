"""Background regression for My_Screw_Heads: closed mesh, removed volume, depth on resized bands."""
import math
from pathlib import Path
import runpy

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
RING = runpy.run_path(str(ROOT / "tools/nodes/gn_ring_build.py"))
SCREW = runpy.run_path(str(ROOT / "tools/nodes/gn_screw_heads_build.py"))
WOMAN = {"Inner Diameter": 15.756, "Width": 5.0, "Thickness": 1.5, "Edge Radius": 0.25}
DEFAULTS = {name: default for name, _, default, _, _ in SCREW["SOCKETS"] if default is not None}


def make(band, screws=None):
    ob = bpy.data.objects.new("Band", bpy.data.meshes.new("Band"))
    bpy.context.collection.objects.link(ob)
    md = ob.modifiers.new("Ring", "NODES")
    md.node_group = bpy.data.node_groups.get("My_Ring") or RING["build_group"]()
    for k, v in band.items():
        getattr(md.properties.inputs, md.node_group.interface.items_tree[k].identifier).value = v
    if screws is not None:
        # items_tree содержит и вход, и выход Geometry, поэтому значения ставит setup()
        SCREW["setup"](ob, {**DEFAULTS, **screws})
    return ob


def measure(ob):
    """Объём и функция «радиус поверхности в точке (угол, сдвиг по окружности, y)»."""
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    bm.from_mesh(ev.data)
    assert len(bm.faces), "empty result"
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges), "open mesh"
    volume = bm.calc_volume(signed=True)
    bm.free()

    def height(theta, t, y):
        """Высота вдоль оси винта theta."""
        n = Vector((math.sin(theta), 0, math.cos(theta)))
        side = Vector((math.cos(theta), 0, -math.sin(theta)))
        ok, hit, _, _ = ev.ray_cast(n * 60 + side * t + Vector((0, y, 0)), -n)
        assert ok
        return hit.dot(n)
    return volume, height


def check(band, screws=None):
    plain, h0 = measure(make(band))
    s = {**DEFAULTS, **(screws or {})}
    vol, h1 = measure(make(band, screws or {}))
    r_mid = s["Diameter"] / 2 - s["Groove Width"] / 2
    for i in range(s["Count"]):
        a = 2 * math.pi * i / s["Count"]
        top = h0(a, 0.0013, 0.0017)
        assert abs(top - h1(a, 0.0013, 0.0017) - s["Slot Depth"]) < 0.01, (i, "slot depth")
        assert abs(top - h1(a, 0.0013, r_mid) - s["Groove Depth"]) < 0.01, (i, "groove depth")
        # головка между шлицем и канавкой — исходная поверхность
        y = (s["Slot Width"] / 2 + s["Diameter"] / 2 - s["Groove Width"]) / 2
        assert abs(h0(a, 0.0013, y) - h1(a, 0.0013, y)) < 1e-4, (i, "head")
        # ширины: чуть внутри и чуть снаружи каждой стенки
        for y, cut in ((s["Slot Width"] / 2 - 0.01, 1), (s["Slot Width"] / 2 + 0.01, 0),
                       (s["Diameter"] / 2 - 0.01, 1), (s["Diameter"] / 2 + 0.01, 0),
                       (s["Diameter"] / 2 - s["Groove Width"] + 0.01, 1),
                       (s["Diameter"] / 2 - s["Groove Width"] - 0.01, 0)):
            assert (h0(a, 0.0013, y) - h1(a, 0.0013, y) > 0.1) == bool(cut), (i, y, "width")
    print("OK band=%s screws=%s removed=%.3f" % (band, screws, plain - vol))
    return plain - vol


SCREW["build_group"]()
SCREW["build_group"]()          # повторная сборка не плодит сокеты
assert len(bpy.data.node_groups["My_Screw_Heads"].interface.items_tree) == len(SCREW["SOCKETS"]) + 1

removed = check(WOMAN)
for count in (1, 5, 12):
    assert abs(check(WOMAN, {"Count": count}) / count - removed / 8) < 0.01
check({**WOMAN, "Inner Diameter": 19.1, "Thickness": 1.4, "Width": 4.4})
check({**WOMAN, "Thickness": 2.5})
check({**WOMAN, "Top Thickness": 3.0, "Top Width": 7.0})
check(WOMAN, {"Diameter": 2.4, "Groove Width": 0.2, "Slot Width": 0.5})
check(WOMAN, {"Groove Depth": 0.6, "Slot Depth": 0.6})
check(WOMAN, {"Diameter": 4.2, "Groove Width": 0.6, "Slot Width": 0.8})

# дно шлица — как у ручного катера в ObrCartier5mm (x: расстояние от оси кольца)
_, floor = measure(make(WOMAN, {}))
for x, z in {0.2: 8.763, 0.5: 8.792, 0.8: 8.840, 1.0: 8.878, 1.2: 8.920, 1.28: 8.938}.items():
    for a in (0, math.pi / 2):
        for side in (x, -x):
            assert abs(floor(a, side, 0.1) - z) < 0.003, (x, floor(a, side, 0.1), z)
# размеры из рабочего файла: у концов шлиц остаётся открытым
SLIM = {"Diameter": 3.37, "Groove Depth": 0.55, "Slot Depth": 0.44}
band = {**WOMAN, "Thickness": 1.9}
check(band, SLIM)
end = measure(make(band))[1](0, 1.36, 0.1) - measure(make(band, SLIM))[1](0, 1.36, 0.1)
print("slot depth at ends %.3f" % end)
assert end > 0.15

plain, _ = measure(make(WOMAN))
for off in ({"Count": 0}, {"Groove Width": 0.0, "Slot Width": 0.0}, {"Groove Depth": 0.0, "Slot Depth": 0.0}):
    assert abs(measure(make(WOMAN, off))[0] - plain) < 1e-3, off
for one in ({"Slot Width": 0.0}, {"Groove Width": 0.0}, {"Groove Depth": 0.0}, {"Slot Depth": 0.0},
            {"Count": 30}, {"Groove Width": 5.0}, {"Slot Width": 5.0}, {"Diameter": 6.0}):
    vol = measure(make(WOMAN, one))[0]
    assert 0 < vol < plain, one

# материал кольца остаётся и на стенках пропилов
gold = bpy.data.materials.new("Gold")
ob = make({**WOMAN, "Material": gold}, {})
bpy.context.view_layer.update()
mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
assert {mesh.materials[p.material_index].name for p in mesh.polygons} == {gold.name}, list(mesh.materials)
assert "_sh_cut" not in mesh.attributes
print("ALL OK")
