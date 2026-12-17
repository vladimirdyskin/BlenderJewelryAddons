# SPDX-License-Identifier: GPL-3.0-or-later

# Объекты-образцы (SampleGem, SampleProngs, SampleCast, SampleCastBool...) приходят вместе с ассетом
# GN-группы без коллекции: в сцене их не видно, достать можно только через Blender File.
# Модуль находит объекты без коллекции, на которые ссылаются модификаторы объектов сцены (входы
# GN-модификатора, Boolean и др., Object Info внутри групп; по цепочке — SampleCast → SampleCastBool),
# и кладёт их в коллекцию Proto (если её нет — создаётся скрытой в сцене).

from __future__ import annotations

import bpy

PROTO = "Proto"
_pending = False


def _group_objects(ng, seen: set, out: set) -> None:
    """Объекты, заданные прямо в узлах группы (Object Info и пр.), с вложенными группами."""
    if ng is None or ng in seen:
        return
    seen.add(ng)
    for node in ng.nodes:
        if node.type == "GROUP":
            _group_objects(node.node_tree, seen, out)
        for sock in node.inputs:
            if sock.type == "OBJECT" and not sock.is_linked and sock.default_value:
                out.add(sock.default_value)


def _modifier_objects(obj) -> set:
    out = set()
    groups = set()
    for md in obj.modifiers:
        if md.type == "NODES":
            ng = md.node_group
            if ng is None:
                continue
            for item in ng.interface.items_tree:
                if getattr(item, "in_out", None) == "INPUT" and item.socket_type == "NodeSocketObject":
                    try:
                        value = getattr(md.properties.inputs, item.identifier).value
                    except AttributeError:
                        continue
                    if value is not None:
                        out.add(value)
            _group_objects(ng, groups, out)
        else:
            # Boolean.object, Array.offset_object, Curve.object и т.п.
            for prop in md.bl_rna.properties:
                if prop.type == "POINTER" and getattr(prop, "fixed_type", None) == bpy.types.Object.bl_rna:
                    value = getattr(md, prop.identifier)
                    if value is not None:
                        out.add(value)
    return out


def _orphans_in_use(scene) -> list:
    """Объекты без коллекции, на которые (в т.ч. по цепочке) ссылаются модификаторы объектов сцены."""
    todo = list(scene.objects)
    seen = set(todo)
    found = []
    while todo:
        for ref in _modifier_objects(todo.pop()):
            if ref not in seen:
                seen.add(ref)
                todo.append(ref)
                if not ref.users_collection:
                    found.append(ref)
    return found


def _proto_collection(scene):
    coll = bpy.data.collections.get(PROTO)
    if coll is None:
        coll = bpy.data.collections.new(PROTO)
        coll.hide_render = True
    if coll not in scene.collection.children_recursive:
        scene.collection.children.link(coll)
        for layer in scene.view_layers:
            lc = _find_layer_collection(layer.layer_collection, coll)
            if lc is not None:
                lc.hide_viewport = True
    return coll


def _find_layer_collection(lc, coll):
    if lc.collection == coll:
        return lc
    for child in lc.children:
        found = _find_layer_collection(child, coll)
        if found is not None:
            return found
    return None


def collect(scene=None) -> list[str]:
    scene = scene or bpy.context.scene
    orphans = _orphans_in_use(scene)
    if not orphans:
        return []
    coll = _proto_collection(scene)
    for obj in orphans:
        coll.objects.link(obj)
    names = [o.name for o in orphans]
    print(f"Proto: linked {', '.join(names)}")
    return names


def _run():
    global _pending
    _pending = False
    try:
        if bpy.context.scene is not None:
            collect()
    except Exception as exc:
        print(f"Proto: failed ({exc})")
    return None


def _schedule() -> None:
    # данные меняем не внутри обработчика depsgraph, а таймером сразу после него
    global _pending
    if not _pending:
        _pending = True
        bpy.app.timers.register(_run, first_interval=0.0)


_known_orphans: frozenset = frozenset()


@bpy.app.handlers.persistent
def _on_update(_scene, _depsgraph=None) -> None:
    # дешёвая проверка: полный обход (~10 мс) — только когда появились новые объекты без коллекции
    # (пришли с ассетом); неиспользуемые сироты, оставшиеся в файле, обход не повторяют
    global _known_orphans
    orphans = frozenset(o.as_pointer() for o in bpy.data.objects if not o.users_collection)
    if orphans - _known_orphans:
        _schedule()
    _known_orphans = orphans


@bpy.app.handlers.persistent
def _on_load(_dummy) -> None:
    global _known_orphans
    _known_orphans = frozenset()
    _schedule()


_HANDLERS = ((bpy.app.handlers.depsgraph_update_post, _on_update),
             (bpy.app.handlers.load_post, _on_load))


def register() -> None:
    for handlers, fn in _HANDLERS:
        if fn not in handlers:
            handlers.append(fn)
    _schedule()


def unregister() -> None:
    global _pending
    for handlers, fn in _HANDLERS:
        if fn in handlers:
            handlers.remove(fn)
    if bpy.app.timers.is_registered(_run):
        bpy.app.timers.unregister(_run)
    _pending = False
