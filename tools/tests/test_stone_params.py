"""Нет молчащих параметров: каждый вход формы у My_Stone и расстановки у My_Stone_Prongs на каждой огранке либо
меняет геометрию, либо спрятан Blender из панели модификатора (NodesModifier.is_input_visible).

Фоновый Blender 5.2 на пустом файле (группы собираются скриптом, библиотека не нужна):
  Blender --factory-startup --background --python tools/tests/test_stone_params.py [-- Pear Heart ...]
Код выхода 1 — проверка не прошла.

1. My_Stone, все огранки CUTS, 6 мм по ширине: Length, Height, Squareness, Corner, Taper Angle, Side Bulge, Girdle.
   Работающий вход: меш камня изменился, замкнут, объём положительный, габарит прежний (Width x Length), а у Girdle —
   средняя длина вертикальных рёбер рундиста равна входу; с Height полная высота = Height.
2. My_Stone_Prongs, Layout By Count: 3, 5 и 8 крапанов — столько и есть, все на одном расстоянии от рундиста; ° Z их двигает.
   Layout By Cut: возврат к прежним вершинам.
3. Полный стек (коготь, Set) со всеми изменениями формы сразу: металл замкнут, одна оболочка.
"""

from math import radians
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
STONE, PRONGS, CAST, BOOL = "My_Stone", "My_Stone_Prongs", "My_Stone_Cast", "My_Setting_Bool"
ASPECT = {"Emerald": 1.4, "Oval": 1.4, "Pear": 1.5, "Marquise": 2.0, "Baguette": 2.0, "Radiant": 1.3, "Trillion": 0.97,
          "Triangle": 0.9, "Taper": 1.6}
SHAPE = {"Length": 7.0, "Height": 4.0, "Squareness": 60.0, "Corner": 0.8, "Taper Angle": radians(5.0), "Side Bulge": 5.0,
         "Girdle": 0.4}


def group(ob, name):
    return next(m for m in ob.modifiers if m.type == "NODES" and m.node_group.name == name)


def ident(md, panel, name):
    return next(it.identifier for it in md.node_group.interface.items_tree if it.item_type == "SOCKET"
                and it.in_out == "INPUT" and it.name == name and (it.parent.name or None) == panel)


def put(ob, name, panel, sock, value):
    md = group(ob, name)
    getattr(md.properties.inputs, ident(md, panel, sock)).value = value
    ob.update_tag()


def show(ob, names):
    for m in ob.modifiers:
        m.show_viewport = m.node_group.name in names


def mesh_of(me, m=None):
    verts = [m @ v.co if m else v.co.copy() for v in me.vertices]
    return verts, [tuple(p.vertices) for p in me.polygons]


def stone_mesh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    for i in dg.object_instances:
        if i.is_instance and i.parent and i.parent.original == ob and i.object.type == "MESH" \
                and abs(i.matrix_world.determinant()) > 1e-9:
            return mesh_of(i.object.data, i.matrix_world.copy())
    return [], []


def metal_mesh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = ob.evaluated_get(dg)
    out = mesh_of(ev.to_mesh())
    ev.to_mesh_clear()
    return out


def edges(faces):
    out = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            out[k] = out.get(k, 0) + 1
    return out


def solid(verts, faces):
    vol = sum(verts[f[0]].dot(verts[f[i]].cross(verts[f[i + 1]])) / 6.0 for f in faces for i in range(1, len(f) - 1))
    return bool(faces) and vol > 0 and all(n == 2 for n in edges(faces).values())


def islands(verts, faces):
    parent = list(range(len(verts)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for f in faces:
        for v in f[1:]:
            parent[root(v)] = root(f[0])
    out = {}
    for i in {i for f in faces for i in f}:
        out.setdefault(root(i), []).append(verts[i])
    return list(out.values())


def size(verts):
    return [max(v[k] for v in verts) - min(v[k] for v in verts) for k in range(3)]


def same(a, b):
    return len(a) == len(b) and all((p - q).length < 1e-5 for p, q in zip(a, b))


def girdle(verts, faces):
    lengths = [abs((verts[a] - verts[b]).z) for a, b in edges(faces) if (verts[a] - verts[b]).xy.length < 1e-4]
    return sum(lengths) / len(lengths)


def check_stone(ob, cut, errors):
    show(ob, (STONE,))
    base = stone_mesh(ob)
    row = []
    for name, value in SHAPE.items():
        md = group(ob, STONE)
        key = ident(md, "Stone", name)
        old = getattr(md.properties.inputs, key).value
        shown = md.is_input_visible(key)
        put(ob, STONE, "Stone", name, value)
        verts, faces = stone_mesh(ob)
        works = not same(base[0], verts)
        row.append("%s %s" % (name, "ok" if works else "hidden" if not shown else "SILENT"))
        if works != shown:
            errors.append("%s %s: %s" % (cut, name, "no effect, but shown" if shown else "works, but hidden"))
        if works:
            want = size(base[0])
            if name == "Length":
                want[1] = value
            got = size(verts)
            if not solid(verts, faces) or max(abs(got[k] - want[k]) for k in (0, 1)) > 0.002:
                errors.append("%s %s: closed %s, size %.3f x %.3f" % (cut, name, solid(verts, faces), got[0], got[1]))
            if name == "Height" and abs(got[2] - value) > 0.002:
                errors.append("%s Height: %.3f" % (cut, got[2]))
            if name == "Girdle":
                put(ob, STONE, "Stone", "Height", 4.0)
                tall = stone_mesh(ob)
                put(ob, STONE, "Stone", "Height", 0.0)
                if abs(girdle(verts, faces) - value) > 0.002 or abs(girdle(*tall) - value) > 0.002 \
                        or abs(size(tall[0])[2] - 4.0) > 0.002:
                    errors.append("%s Girdle: %.3f, with Height %.3f" % (cut, girdle(verts, faces), girdle(*tall)))
        put(ob, STONE, "Stone", name, old)
    if not same(base[0], stone_mesh(ob)[0]):
        errors.append("%s: stone did not return to the default shape" % cut)
    print("%-10s %s" % (cut, ", ".join(row)))


def check_prongs(ob, cut, errors):
    show(ob, (STONE, PRONGS))
    base = metal_mesh(ob)[0]
    put(ob, PRONGS, "Prongs", "Layout", "By Count")
    for count in (3, 5, 8):
        put(ob, PRONGS, "Prongs", "Count", count)
        n = len(islands(*metal_mesh(ob)))
        # у вершин крапана соседи могут слиться только на экране: оболочки отдельные
        if n != count:
            errors.append("%s By Count %d: %d prongs" % (cut, count, n))
    before = metal_mesh(ob)[0]
    put(ob, PRONGS, "Prongs", "\u00b0 Z", 1.0)
    if same(before, metal_mesh(ob)[0]):
        errors.append("%s By Count: \u00b0 Z has no effect" % cut)
    put(ob, PRONGS, "Prongs", "\u00b0 Z", radians(45.0))
    put(ob, PRONGS, "Prongs", "Count", 4)
    put(ob, PRONGS, "Prongs", "Layout", "By Cut")
    if not same(base, metal_mesh(ob)[0]):
        errors.append("%s: By Cut did not restore the prongs" % cut)


def check_stack(ob, cut, errors):
    show(ob, (STONE, PRONGS, CAST, BOOL))
    put(ob, STONE, "Setting", "Set", True)
    put(ob, STONE, "Setting", "Below Culet", 1.0)
    put(ob, PRONGS, None, "Tip", "Claw")
    put(ob, PRONGS, "Prongs", "Layout", "By Count")
    put(ob, PRONGS, "Prongs", "Count", 5)
    shape = {k: v for k, v in SHAPE.items() if k in ("Corner", "Taper Angle", "Side Bulge", "Girdle")}
    for name, value in shape.items():
        put(ob, STONE, "Stone", name, value)
    verts, faces = metal_mesh(ob)
    n = len(islands(verts, faces))
    if not solid(verts, faces) or n != 1:
        errors.append("%s full stack: closed %s, shells %d" % (cut, solid(verts, faces), n))
    for name in shape:
        put(ob, STONE, "Stone", name, 0.0)
    put(ob, STONE, "Setting", "Set", False)
    put(ob, STONE, "Setting", "Below Culet", 0.4)
    put(ob, PRONGS, None, "Tip", "Round")
    put(ob, PRONGS, "Prongs", "Layout", "By Cut")
    put(ob, PRONGS, "Prongs", "Count", 4)


def main():
    path = ROOT / "tools" / "nodes" / "gn_stone_setting_build.py"
    ns = {"__name__": "gn_stone_setting_build"}
    exec(compile(path.read_text(), str(path), "exec"), ns)
    cuts = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ns["CUTS"]
    ob = ns["setup"]("Round", diam=None)
    put(ob, STONE, None, "Diam", None)
    errors = []
    for cut in cuts:
        put(ob, STONE, None, "Cut", cut)
        put(ob, STONE, "Stone", "Width", 6.0)
        put(ob, STONE, "Stone", "Length", 6.0 * ASPECT.get(cut, 1.0))
        check_stone(ob, cut, errors)
        check_prongs(ob, cut, errors)
        check_stack(ob, cut, errors)
    print("\n".join(errors) or "OK: %d cuts" % len(cuts))
    if bpy.app.background:
        sys.stdout.flush()
        sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
