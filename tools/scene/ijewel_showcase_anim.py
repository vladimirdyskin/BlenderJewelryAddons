"""Рекламная анимация витрины изделий для экспорта в iJewel (GLB).

Каждое изделие — объект-инстансер (плоскость с My Instance Face) — получает
пустышку-пивот в центре изделия; анимируются только трансформы пивотов,
поэтому анимация переживает экспорт glTF (модификаторы и ноды не трогаем).
Иерархия: Showcase (статичный корень, на него экспортёр пишет авто-масштаб)
→ Showcase <имя> (анимированный пивот) → плоскость.

Сценарий (25 к/с, петля 0..300 = 12 с, кадр 300 совпадает с 0):
  0–40     появление: из нуля с полуоборотом и подъёмом, лёгкий перелёт масштаба
  60–180   по очереди: подъём + полный оборот (волна слева направо)
  190–240  все вместе кивают к камере (−Y), показывая камни сверху
  250–300  уход: обратное появлению, к исходному состоянию кадра 0

Запуск через MCP: exec(open(path).read(), ns); ns["main"]().
Откат: ns["remove"]() — плоскости возвращаются на место без родителя.
"""
import math

import bpy
from bpy_extras import anim_utils
from mathutils import Vector

FPS = 25
FRAME_END = 300
ROOT = "Showcase"
PREFIX = "Showcase "
COLLECTION = "Render"

STAGGER = 6        # кадров между изделиями во входе/выходе
LIFT_IN = 6.0      # мм, подъём при появлении
HERO_LIFT = 4.0    # мм, подъём в волне
BOW = math.radians(15.0)
EPS_SCALE = 0.001  # glTF не любит нулевой масштаб


def _instancers():
    """Плоскости-инстансеры из коллекции Render, слева направо по X центра изделия."""
    out = []
    for ob in bpy.data.collections[COLLECTION].objects:
        if ob.type == 'MESH' and any(m.type == 'NODES' for m in ob.modifiers):
            out.append(ob)
    centers = _centers(out)
    out.sort(key=lambda o: centers[o.name].x)
    return out, centers


def _centers(objs):
    """Центр bbox вычисленной геометрии (инстансов) каждого инстансера, в мире."""
    names = {o.name for o in objs}
    dg = bpy.context.evaluated_depsgraph_get()
    lo = {n: Vector((1e9,) * 3) for n in names}
    hi = {n: Vector((-1e9,) * 3) for n in names}
    for inst in dg.object_instances:
        p = inst.parent
        if not inst.is_instance or p is None or p.original.name not in names:
            continue
        if inst.object.type != 'MESH':
            continue
        n = p.original.name
        for c in inst.object.bound_box:
            w = inst.matrix_world @ Vector(c)
            lo[n] = Vector(map(min, lo[n], w))
            hi[n] = Vector(map(max, hi[n], w))
    return {n: (lo[n] + hi[n]) / 2 for n in names}


def _empty(name, coll):
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_type = 'PLAIN_AXES'
        ob.empty_display_size = 3.0
    if coll not in ob.users_collection:
        coll.objects.link(ob)
    return ob


def _set_parent(child, parent):
    """Родитель без сдвига в мире."""
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw


def _key(ob, f, loc, rot, scl, interp='BEZIER', easing='AUTO'):
    """Ключ loc/rot/scale; interp/easing — для отрезка ПОСЛЕ этого ключа."""
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = (scl,) * 3
    for path in ("location", "rotation_euler", "scale"):
        ob.keyframe_insert(path, frame=f)
    ad = ob.animation_data
    bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    for fc in bag.fcurves:
        for kp in fc.keyframe_points:
            if int(round(kp.co.x)) == f:
                kp.interpolation = interp
                kp.easing = easing


def _animate(pv, i, n, home):
    """Ключи одного пивота. i — порядковый номер слева, n — всего изделий."""
    if pv.animation_data:
        pv.animation_data_clear()
    x, y, z = home
    up = lambda h: (x, y, z + h)
    rest = (0.0, 0.0, 0.0)
    half = math.pi
    full = 2 * math.pi

    # Появление: ноль, полуоборот против, приподнят → на место с перелётом (BACK)
    d = i * STAGGER
    if d:
        _key(pv, 0, up(LIFT_IN), (0, 0, -half), EPS_SCALE, 'CONSTANT')
    _key(pv, d, up(LIFT_IN), (0, 0, -half), EPS_SCALE, 'BACK', 'EASE_OUT')
    _key(pv, d + 28, home, rest, 1.0)

    # Волна: подъём + полный оборот, по очереди
    w0 = 60 + i * 28
    _key(pv, w0, home, rest, 1.0)
    _key(pv, w0 + 18, up(HERO_LIFT), (0, 0, half), 1.0)
    _key(pv, w0 + 36, home, (0, 0, full), 1.0)

    # Поклон к камере всем вместе (поворот вокруг X — верх уходит к −Y)
    _key(pv, 190, home, (0, 0, full), 1.0)
    _key(pv, 210, home, (BOW, 0, full), 1.0)
    _key(pv, 222, home, (BOW, 0, full), 1.0)
    _key(pv, 240, home, (0, 0, full), 1.0)

    # Уход: обратный порядок, конец ровно в состоянии кадра 0 (−π ≡ π + 2π)
    e = FRAME_END - 28 - (n - 1 - i) * STAGGER
    _key(pv, e, home, (0, 0, full), 1.0, 'BACK', 'EASE_IN')
    _key(pv, e + 28, up(LIFT_IN), (0, 0, full + half), EPS_SCALE)
    if e + 28 < FRAME_END:
        _key(pv, FRAME_END, up(LIFT_IN), (0, 0, full + half), EPS_SCALE)


def main():
    sc = bpy.context.scene
    coll = bpy.data.collections[COLLECTION]
    # Повторный прогон: сначала вернуть всё как было (центры считаем без анимации)
    if bpy.data.objects.get(ROOT) or any(o.name.startswith(PREFIX) for o in bpy.data.objects):
        remove()
    objs, centers = _instancers()
    if not objs:
        print("No instancers in", COLLECTION)
        return

    root = _empty(ROOT, coll)
    root.parent = None
    root.matrix_world.identity()

    for i, ob in enumerate(objs):
        pv = _empty(PREFIX + ob.name, coll)
        if pv.animation_data:
            pv.animation_data_clear()
        # Пивот ставим заново в центр изделия: сначала отцепить плоскость
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        pv.parent = root
        pv.matrix_parent_inverse.identity()
        c = centers[ob.name]
        pv.location = c
        pv["showcase_home"] = tuple(c)
        pv.rotation_euler = (0, 0, 0)
        pv.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        _set_parent(ob, pv)
        _animate(pv, i, len(objs), tuple(c))

    sc.render.fps = FPS
    sc.frame_start = 0
    sc.frame_end = FRAME_END
    sc.frame_set(0)
    print("Showcase anim:", [o.name for o in objs], "frames 0-%d" % FRAME_END)


def remove():
    """Снять анимацию: плоскости без родителя на исходном месте, пустышки удалить."""
    sc = bpy.context.scene
    sc.frame_set(0)
    for pv in [o for o in bpy.data.objects if o.name.startswith(PREFIX)]:
        if pv.animation_data:
            pv.animation_data_clear()
    # исходное положение = состояние пивотов без анимации (на месте, масштаб 1)
    for pv in [o for o in bpy.data.objects if o.name.startswith(PREFIX)]:
        pv.location = tuple(pv["showcase_home"])
        pv.rotation_euler = (0, 0, 0)
        pv.scale = (1, 1, 1)
    bpy.context.view_layer.update()
    for ob in list(bpy.data.objects):
        if ob.parent and ob.parent.name.startswith(PREFIX):
            mw = ob.matrix_world.copy()
            ob.parent = None
            ob.matrix_world = mw
    for name in [o.name for o in bpy.data.objects if o.name.startswith(PREFIX) or o.name == ROOT]:
        bpy.data.objects.remove(bpy.data.objects[name])
    print("Showcase anim removed")
