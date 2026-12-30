# SPDX-License-Identifier: GPL-3.0-or-later

# Камни My_Stone в JewelCraft (Gem Map, Design Report и наш PNG-отчёт, Spacing Overlay, Select Overlaps).
# JewelCraft считает камнем только инстанс объекта со свойством "gem" (lib/asset.py iter_gems). У My_Stone
# с Stone Material (и с Squareness / Corner / Taper Angle / Side Bulge / Girdle) камень — инстанс копии меша, такого JewelCraft
# не видит. Модуль подменяет iter_gems: к камням JewelCraft добавляются инстансы с атрибутом gem_r > 0,
# у которых ссылка — геометрия, а не объект, на любой глубине вложенности: My Instance Face раскладывает
# коллекцию с объектом My_Stone, и камень лежит на несколько уровней ниже. Smooth by Angle после My_Gems_Curve
# меняет ссылку на камень копией меша на уровень ниже gem_r — признак камня передаётся вниз. Огранка — "gem" объекта с именем этой геометрии (Unit Pear,
# RWPRound, свой Diam), иначе атрибут gem_cut; цвет в отчёте — материал, которым покрашены грани камня; размер —
# габарит меша камня на масштаб инстанса. Сцена и файлы JewelCraft не меняются.

from __future__ import annotations

import importlib
import sys

import bpy
from mathutils import Matrix

# как CUTS в tools/nodes/gn_stone_setting_build.py (gem_cut — номер пункта); Taper у JewelCraft нет -> BAGUETTE
CUTS = ("ROUND", "EMERALD", "OVAL", "PEAR", "CUSHION", "MARQUISE", "PRINCESS", "BAGUETTE", "SQUARE", "ASSCHER",
        "RADIANT", "FLANDERS", "OCTAGON", "HEART", "TRILLION", "TRILLIANT", "TRIANGLE", "BAGUETTE")
_PATCHED: list[tuple[object, object]] = []


class _Slot:
    def __init__(self, name: str) -> None:
        self.name = name


def _face_material(mesh):
    """Материал, которым покрашено больше всего граней камня.

    Set Material дописывает материал в конец списка и переводит на него грани, а свой материал
    исходника (у Unit Cushion — слот 0) остаётся в списке первым, хотя гранями уже не занят.
    """
    mats = mesh.materials
    count = len(mesh.polygons)
    if count and len(mats) > 1:
        index = [0] * count
        mesh.polygons.foreach_get("material_index", index)
        for i in sorted(set(index), key=index.count, reverse=True):
            if i < len(mats) and mats[i] is not None:
                return mats[i]
    return next((m for m in mats if m is not None), None)


class _GemProxy:
    """Объект-камень для JewelCraft: только чтение, меш — геометрия инстанса."""

    type = "MESH"
    modifiers = (None,)  # Gem Map не кэширует меш по data.session_uid

    def __init__(self, instancer, gem: dict, mesh, keep) -> None:
        self._gem = gem
        self._mesh = mesh
        self._keep = keep  # evaluated_geometry: пока жив, жив и mesh
        self.original = self
        self.name = instancer.name
        self.session_uid = instancer.session_uid
        self.data = instancer.data
        mat = _face_material(mesh)
        self.material_slots = [_Slot(mat.name)] if mat is not None else []
        co = [v.co for v in mesh.vertices]
        lo = [min(c[i] for c in co) for i in range(3)]
        hi = [max(c[i] for c in co) for i in range(3)]
        self.bound_box = [(x, y, z) for x, y, z in (
            (lo[0], lo[1], lo[2]), (lo[0], lo[1], hi[2]), (lo[0], hi[1], hi[2]), (lo[0], hi[1], lo[2]),
            (hi[0], lo[1], lo[2]), (hi[0], lo[1], hi[2]), (hi[0], hi[1], hi[2]), (hi[0], hi[1], lo[2]))]

    def __contains__(self, key) -> bool:
        return key == "gem"

    def __getitem__(self, key):
        if key == "gem":
            return self._gem
        raise KeyError(key)

    def get(self, key, default=None):
        return self._gem if key == "gem" else default

    def evaluated_get(self, _depsgraph):
        return self

    def to_mesh(self):
        return self._mesh

    def to_mesh_clear(self) -> None:
        pass


class _Dup:
    """Как DepsgraphObjectInstance для gem_dimensions / gem_transform / Gem Map."""

    is_instance = True

    def __init__(self, proxy: _GemProxy, parent, matrix: Matrix, random_id: int) -> None:
        self.instance_object = self.object = proxy
        self.parent = parent
        self.matrix_world = matrix
        self.random_id = random_id


def _gem_of(ref, cut_index: int | None) -> dict | None:
    ob = bpy.data.objects.get(ref.name)
    if ob is not None and "gem" in ob:
        try:
            return dict(ob["gem"])
        except TypeError:
            pass
    if cut_index is None or not 0 <= cut_index < len(CUTS):
        return None
    return {"cut": CUTS[cut_index], "stone": "DIAMOND"}


def _nested(ref, depsgraph, cache):
    """Камни внутри ссылки инстанса — геометрии, объекта или коллекции (My Instance Face с коллекцией)."""
    if ref is None:
        return []
    if not isinstance(ref, bpy.types.ID):
        return _geometry_gems(ref, depsgraph, cache)
    uid = ref.original.session_uid  # у вычисленной копии session_uid всегда 0
    if uid in cache:
        return cache[uid]
    found = cache[uid] = []  # до обхода: вложенность сама в себя не зациклит
    if isinstance(ref, bpy.types.Collection):
        offset = Matrix.Translation(-ref.instance_offset)
        for ob in ref.all_objects:
            if not ob.hide_viewport:
                world = offset @ ob.evaluated_get(depsgraph).matrix_world
                found += [(world @ local, *gem) for local, *gem in _nested(ob, depsgraph, cache)]
    elif isinstance(ref, bpy.types.Object) and "gem" not in ref:  # с "gem" JewelCraft находит сам
        try:
            geo = ref.evaluated_get(depsgraph).evaluated_geometry()
        except (AttributeError, RuntimeError, ReferenceError):
            return found
        found += _geometry_gems(geo, depsgraph, cache)
    return found


def _geometry_gems(geo, depsgraph, cache, in_gem=False, gem_cut=None):
    """[(матрица, gem, меш, keep)] — камни геометрии на любой глубине вложенности инстансов.

    in_gem, gem_cut — от инстанса с gem_r > 0 уровнем выше; свой gem_r на этом уровне важнее.
    """
    pc = geo.instances_pointcloud()
    if pc is None:
        return []
    found = []
    attrs = pc.attributes
    refs = geo.instance_references()
    keep = (geo, refs)
    radius = attrs["gem_r"].data if "gem_r" in attrs else None
    ref_index = attrs[".reference_index"].data if ".reference_index" in attrs else None
    transform = attrs["instance_transform"].data
    cut = attrs["gem_cut"].data if "gem_cut" in attrs else None
    nested = {}
    for i in range(len(transform)):
        index = ref_index[i].value if ref_index is not None else 0
        if not 0 <= index < len(refs):
            continue
        ref = refs[index]
        local = Matrix(transform[i].value)
        if ref is None or abs(local.to_3x3().determinant()) < 1e-12:  # носитель (ShowStone выкл)
            continue
        is_gem = radius[i].value > 0.0 if radius is not None else in_gem
        cut_index = cut[i].value if cut is not None else gem_cut
        if is_gem and not isinstance(ref, bpy.types.ID):
            mesh = ref.mesh
            if mesh is not None and len(mesh.vertices):
                gem = _gem_of(ref, cut_index)
                if gem is not None:
                    found.append((local, gem, mesh, keep))
                continue
            key = (index, cut_index)
            if key not in nested:
                nested[key] = _geometry_gems(ref, depsgraph, cache, True, cut_index)
        else:
            key = index
            if key not in nested:
                nested[key] = _nested(ref, depsgraph, cache)
        found += [(local @ inner, *gem) for inner, *gem in nested[key]]
    return found


def _mesh_gems(depsgraph):
    """Камни-копии меша: инстансы с gem_r > 0, ссылка — геометрия (объекты с "gem" JewelCraft находит сам)."""
    cache = {}
    for dup in depsgraph.object_instances:
        if dup.is_instance:
            continue
        ob = dup.object
        orig = ob.original
        if not any(md.type == "NODES" for md in getattr(orig, "modifiers", ())) or not orig.visible_get():
            continue
        try:
            found = _geometry_gems(ob.evaluated_geometry(), depsgraph, cache)
        except (AttributeError, RuntimeError, ReferenceError):
            continue
        proxies = {}  # один камень, повторённый по касте, — один прокси: габарит меша считается один раз
        for i, (local, gem, mesh, keep) in enumerate(found):
            key = (mesh.as_pointer(), gem["cut"], gem["stone"])
            if key not in proxies:
                proxies[key] = _GemProxy(orig, gem, mesh, keep)
            proxy = proxies[key]
            yield _Dup(proxy, orig, orig.matrix_world @ local, hash((orig.session_uid, i))), proxy, orig


def _jewelcraft_asset():
    for name, module in list(sys.modules.items()):
        if name.endswith(".lib.asset") and "jewelcraft" in name and hasattr(module, "iter_gems"):
            return name[: -len(".lib.asset")], module
    # JewelCraft импортирует lib.asset лениво, внутри операторов: после запуска Blender модуля ещё нет,
    # и подменять нечего, пока не включат Gem Map — а он возьмёт уже неподменённый iter_gems.
    # Импортируем сами, но только у включённого аддона: модуль, импортированный до включения,
    # Blender сочтёт изменившимся на диске и перезагрузит со всеми подмодулями.
    for pkg in bpy.context.preferences.addons.keys():
        if pkg.rsplit(".", 1)[-1] != "jewelcraft":
            continue
        if not getattr(sys.modules.get(pkg), "__addon_enabled__", False):
            continue
        try:
            module = importlib.import_module(pkg + ".lib.asset")
        except Exception:
            continue
        if hasattr(module, "iter_gems"):
            return pkg, module
    return None, None


def _patch() -> None:
    pkg, asset = _jewelcraft_asset()
    if asset is None:
        return
    original = getattr(asset.iter_gems, "_jt_original", asset.iter_gems)

    def iter_gems(depsgraph):
        yield from original(depsgraph)
        yield from _mesh_gems(depsgraph)

    iter_gems._jt_original = original
    # gem_map / spacing берут iter_gems через from-import: подменить и у них
    for name, module in list(sys.modules.items()):
        if module is None or not (name == pkg or name.startswith(pkg + ".")):
            continue
        current = getattr(module, "iter_gems", None)
        if current is original or getattr(current, "_jt_original", None) is original:
            setattr(module, "iter_gems", iter_gems)
            _PATCHED.append((module, original))


def _unpatch() -> None:
    for module, original in _PATCHED:
        module.iter_gems = original
    _PATCHED.clear()


@bpy.app.handlers.persistent
def _on_load(_dummy) -> None:
    _unpatch()
    _patch()


def _deferred_patch():
    _unpatch()
    _patch()
    return None


def register() -> None:
    _patch()
    # JewelCraft может включиться позже нашего модуля
    bpy.app.timers.register(_deferred_patch, first_interval=1.0)
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)


def unregister() -> None:
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    if bpy.app.timers.is_registered(_deferred_patch):
        bpy.app.timers.unregister(_deferred_patch)
    _unpatch()
