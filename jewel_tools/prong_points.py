# SPDX-License-Identifier: GPL-3.0-or-later

"""
Места крапанов -> меш объекта (связка My_Stone, tools/nodes/gn_stone_setting_build.py).

У связки места крапанов — вершины без рёбер в меше самого объекта; пустой меш — места по умолчанию.
Кнопка записывает места по умолчанию в меш выделенных объектов, чтобы их двигать, а не ставить с нуля.

Откуда берутся места: вход Outline модификатора My_Stone, иначе встроенный контур «Outline <Cut>»
(вершины без рёбер, единичные координаты) * (Width, Length). Round без Outline — Count и ° Z
модификатора My_Stone_Prongs на окружности рундиста. Layout = By Count — Count мест поровну по контуру. Уже записанные точки заменяются, остальной меш
не трогается.
"""

from __future__ import annotations

import re
from math import atan2, cos, dist, pi, sin

import bmesh
import bpy
from bpy.types import Operator

from . import gem_outline

_STONE = re.compile(r"My_Stone(\.\d+)?$")
_PRONGS = re.compile(r"My_Stone_Prongs(\.\d+)?$")


def _modifier(ob: bpy.types.Object, pattern: re.Pattern):
    return next((m for m in ob.modifiers if m.type == "NODES" and m.node_group and pattern.match(m.node_group.name)),
                None)


def _value(md, name: str):
    item = next((it for it in md.node_group.interface.items_tree
                 if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == name), None)
    return getattr(md.properties.inputs, item.identifier).value if item else None


def prong_source(ob):
    own = _modifier(ob, _PRONGS)
    if own or not _modifier(ob, _STONE):
        return own
    # Site vertices live on the stone carrier for both modifier arrangements.
    for candidate in bpy.context.scene.objects:
        for md in candidate.modifiers:
            if md.type == 'NODES' and md.node_group and md.node_group.get('jewel_prong_overrides'):
                if md.node_group.name.startswith('My_Part_Prongs') and _value(md, 'Stone') == ob:
                    return md
    return None


def even_points(outline: bpy.types.Object, width: float, length: float, count: int, angle: float) -> list[tuple[float, float]]:
    """Layout = By Count: места поровну по длине контура, как count_sites в gn_stone_setting_build.py. angle (° Z):
    0 — от точки контура на +X, 90° — от +Y; место ближе 3 % ширины к острому углу садится на угол."""
    mesh = outline.data
    link = {}
    for e in mesh.edges:
        a, c = e.vertices
        link.setdefault(a, []).append(c)
        link.setdefault(c, []).append(a)
    order, last = [min(link)], None
    while len(order) < len(link):
        last, here = (order[-2] if len(order) > 1 else None), order[-1]
        order.append(next(v for v in link[here] if v != last))
    corner = mesh.attributes.get("corner")
    loop = [(mesh.vertices[v].co.x * width, mesh.vertices[v].co.y * length, bool(corner and corner.data[v].value > 0.5))
            for v in order]
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(loop, loop[1:] + loop[:1])) < 0.0:
        loop.reverse()
    pts = [(p[0], p[1]) for p in gem_outline.limit_curve(loop)]
    run = [0.0]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        run.append(run[-1] + dist(p, q))
    start = run[min(range(len(pts)), key=lambda i: abs(atan2(pts[i][0], pts[i][1])))]
    sharp = [(x, y) for x, y, c in loop if c]
    out = []
    for k in range(count):
        at = ((k / count + angle / (2.0 * pi) - 0.25) * run[-1] + start) % run[-1]
        i = max(j for j in range(len(pts)) if run[j] <= at)
        t = (at - run[i]) / ((run[i + 1] - run[i]) or 1.0)
        p, q = pts[i], pts[(i + 1) % len(pts)]
        site = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        near = min(sharp, key=lambda c: dist(c, site), default=None)
        out.append(near if near and dist(near, site) < 0.03 * width else site)
    return out


def default_points(ob: bpy.types.Object) -> list[tuple[float, float]] | None:
    """Места крапанов по умолчанию в мм, в координатах объекта. None — контур огранки не найден."""
    md = _modifier(ob, _STONE)
    cut = _value(md, "Cut") or "Round"
    width = _value(md, "Width")
    length = width if cut == "Round" else _value(md, "Length")
    outline = _value(md, "Outline")
    if outline is None and cut == "Round":
        prongs = prong_source(ob)
        count = _value(prongs, "Count") if prongs else 4
        angle = _value(prongs, "° Z") if prongs else pi / 4
        return [(0.5 * width * cos(angle + 2 * pi * k / count), 0.5 * width * sin(angle + 2 * pi * k / count))
                for k in range(count)]
    outline = outline or bpy.data.objects.get("Outline " + cut)
    if outline is None or outline.type != "MESH":
        return None
    prongs = prong_source(ob)
    if prongs and _value(prongs, "Layout") == "By Count":
        return even_points(outline, width, length, _value(prongs, "Count"), _value(prongs, "° Z"))
    mesh = outline.data
    used = {v for e in mesh.edges for v in e.vertices}
    sites = [v.index for v in mesh.vertices if v.index not in used]
    tag = mesh.attributes.get("site_n")
    if tag is not None:
        # наборы мест по Count (как site_pick в gn_stone_setting_build.py): ближайший по числу, поровну — меньший
        count = _value(prongs, "Count") if prongs else 4
        cost = {i: abs(tag.data[i].value - (count - 0.25)) for i in sites}
        sites = [i for i in sites if cost[i] <= min(cost.values()) + 0.01]
    return [(mesh.vertices[i].co.x * width, mesh.vertices[i].co.y * length) for i in sites]


def write_points(ob: bpy.types.Object, points: list[tuple[float, float]]) -> None:
    """Вершины без рёбер меша заменить на points (z = 0)."""
    mesh = ob.data
    edit = ob.mode == "EDIT"
    bm = bmesh.from_edit_mesh(mesh) if edit else bmesh.new()
    if not edit:
        bm.from_mesh(mesh)
    for v in [v for v in bm.verts if not v.link_edges]:
        bm.verts.remove(v)
    for x, y in points:
        bm.verts.new((x, y, 0.0))
    if edit:
        bmesh.update_edit_mesh(mesh)
    else:
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()


class OBJECT_OT_prong_points_to_mesh(Operator):
    bl_idname = "object.prong_points_to_mesh"
    bl_label = "Prong Points to Mesh"
    bl_description = ("Write the default prong places of the stone setting (My_Stone) into the object's own "
                      "mesh as loose vertices, ready to be moved, added or deleted")
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        return any(o.type == "MESH" and _modifier(o, _STONE) for o in context.selected_objects)

    def execute(self, context: bpy.types.Context):
        done = 0
        for ob in context.selected_objects:
            if ob.type != "MESH" or _modifier(ob, _STONE) is None:
                continue
            points = default_points(ob)
            if points is None:
                self.report({"WARNING"}, "%s: outline of the cut not found" % ob.name)
                continue
            write_points(ob, points)
            prongs = prong_source(ob)
            if prongs and _value(prongs, "Layout") == "By Count":     # By Count точек из меша не читает
                item = prongs.node_group.interface.items_tree["Layout"]
                getattr(prongs.properties.inputs, item.identifier).value = "By Cut"
                prongs.id_data.update_tag()
            done += 1
            print("Prong points: %s, %d" % (ob.name, len(points)))
        if not done:
            return {"CANCELLED"}
        self.report({"INFO"}, "Prong points written: %d object(s)" % done)
        return {"FINISHED"}


_CLASSES = (OBJECT_OT_prong_points_to_mesh,)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
