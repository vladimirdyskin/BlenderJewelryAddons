"""
Группы нод открытого файла заменить мастер-версиями из библиотеки ассетов (MyAssets.blend).

Зачем: библиотека лежит в iCloud и приходит на все Mac сама, а сборщики — только через git.
Мастер в библиотеке бывает новее сборщика в репозитории (доработали на другом Mac и не запушили) —
тогда gn_stone_setting_update.py обновить группу не может, а этот скрипт берёт её из библиотеки.
Когда сборщик актуален, лучше он: пересборка на месте не тянет в файл копии помощников.

Что делает main(names):
    1. Для каждой группы из names (и её копий .001, .002) запоминает значения входов на
       модификаторах — по именам сокетов, меню — по имени пункта.
    2. Append группы из библиотеки, пометка ассета с копии снимается.
    3. Все пользователи старой группы переводятся на новую (user_remap), старая удаляется,
       новая получает её имя.
    4. Значения возвращаются по именам; входу, которого раньше не было, ставится default
       (в 5.2 новый вход на существующем модификаторе сам получает 0 / пусто).
    5. Append приносит зависимости группы без коллекции (Unit ..., Outline ..., подгруппы) с
       суффиксом .001, если в файле уже есть одноимённые. Прежний блок, оставшийся без
       пользователей, удаляется, новый получает его имя. Прежний ещё кем-то занят — остаются оба.
       Материалы и картинки — наоборот: остаётся блок файла, пришедший дубль удаляется.

Файл не сохраняется. Группы, которых нет в файле или в библиотеке, пропускаются.
Запуск: Text Editor -> Run Script или через MCP: exec(open(путь).read(), ns); ns["main"]().
"""

import os
import re

import bpy

LIBRARY = "MyAssets.blend"
STACK = ("My_Stone", "My_Stone_Prongs", "My_Stone_Cast", "My_Stone_Cutter", "My_Setting_Bool")
REPLACE_OLD = ("objects", "meshes", "curves", "node_groups")   # пришедший блок заменяет осиротевший прежний
KEEP_LOCAL = ("materials", "images")                           # остаётся блок файла
SUFFIX = re.compile(r"^(.*)\.\d{3}$")


def library_path(library=None):
    paths = [library] if library else [os.path.join(lib.path, LIBRARY) for lib in
                                       bpy.context.preferences.filepaths.asset_libraries]
    path = next((p for p in paths if p and os.path.exists(p)), None)
    if path is None:
        raise RuntimeError("Library %s not found" % LIBRARY)
    return path


def input_items(ng):
    return [it for it in ng.interface.items_tree
            if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.socket_type != "NodeSocketGeometry"]


def panel_key(it):
    return "%s/%s" % (it.parent.name if it.parent and it.parent.name else "", it.name)


def read_values(md):
    """Значения входов модификатора: и по «панель/имя», и по имени (если оно в группе одно)."""
    items = input_items(md.node_group)
    names = [it.name for it in items]
    vals = {}
    for it in items:
        v = getattr(md.properties.inputs, it.identifier).value
        if not isinstance(v, (str, bpy.types.ID)) and hasattr(v, "__len__"):
            v = tuple(v)
        vals[panel_key(it)] = v
        if names.count(it.name) == 1:
            vals[it.name] = v
    return vals


def write_values(md, vals, log):
    items = input_items(md.node_group)
    names = [it.name for it in items]
    for it in items:
        prop = getattr(md.properties.inputs, it.identifier)
        if panel_key(it) in vals:
            v = vals[panel_key(it)]
        elif it.name in vals and names.count(it.name) == 1:
            v = vals[it.name]
        else:
            if hasattr(it, "default_value"):
                prop.value = it.default_value
            log.append("%s / %s: new input %s = default" % (md.id_data.name, md.name, panel_key(it)))
            continue
        try:
            prop.value = v
        except Exception as e:   # сменился тип сокета или пункт меню исчез
            log.append("%s / %s: %s not restored (%s)" % (md.id_data.name, md.name, panel_key(it), e))


def pointers(attr):
    return {i.as_pointer() for i in getattr(bpy.data, attr)}


def tidy_dependencies(before, log):
    """Дубли зависимостей, пришедшие с append: см. п. 5 в описании."""
    for attr in REPLACE_OLD + KEEP_LOCAL:
        coll = getattr(bpy.data, attr)
        for new in [i for i in coll if i.as_pointer() not in before[attr]]:
            m = SUFFIX.match(new.name)
            old = coll.get(m.group(1)) if m else None
            if old is None or old.library is not None or old.as_pointer() not in before[attr]:
                continue
            if attr in KEEP_LOCAL:
                new.user_remap(old)
                coll.remove(new)
                log.append("%s %s: kept the one in the file" % (attr, old.name))
            elif old.users == 0:
                name = old.name
                coll.remove(old)
                new.name = name
                log.append("%s %s: replaced by the library one" % (attr, name))
            else:
                log.append("%s %s: still used, library copy stays as %s" % (attr, old.name, new.name))


def main(names=STACK, library=None):
    path = library_path(library)
    with bpy.data.libraries.load(path) as (src, _dst):
        in_library = set(src.node_groups)
    todo, skipped = {}, []
    for base in names:
        pat = re.compile(re.escape(base) + r"(\.\d+)?$")
        olds = [g for g in bpy.data.node_groups if pat.match(g.name) and g.library is None]
        if olds and base in in_library:
            todo[base] = olds
        elif olds:
            skipped.append(base)
    log = []
    if not todo:
        print("Nothing to replace; not in library: %s" % (", ".join(skipped) or "-"))
        return {"replaced": [], "skipped": skipped, "log": log}

    saved = {}
    for olds in todo.values():
        ptrs = {g.as_pointer() for g in olds}
        for ob in bpy.data.objects:
            for md in ob.modifiers:
                if md.type == "NODES" and md.node_group and md.node_group.as_pointer() in ptrs:
                    saved[(ob.name, md.name)] = read_values(md)

    before = {attr: pointers(attr) for attr in REPLACE_OLD + KEEP_LOCAL}
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.node_groups = list(todo)
    replaced = []
    for (base, olds), ng in zip(todo.items(), dst.node_groups):
        ng.asset_clear()
        ng.use_fake_user = any(g.use_fake_user for g in olds)
        was = ", ".join("%s %d" % (g.name, len(g.nodes)) for g in olds)
        for old in olds:
            old.user_remap(ng)
            bpy.data.node_groups.remove(old)
        ng.name = base
        replaced.append("%s: %s -> %d nodes" % (base, was, len(ng.nodes)))

    for (ob_name, md_name), vals in saved.items():
        ob = bpy.data.objects[ob_name]
        write_values(ob.modifiers[md_name], vals, log)
    tidy_dependencies(before, log)
    for ob in bpy.data.objects:
        ob.update_tag()
    print("Replaced from %s: %s; not in library: %s" % (os.path.basename(path), "; ".join(replaced), ", ".join(skipped) or "-"))
    for line in log:
        print("  " + line)
    return {"replaced": replaced, "skipped": skipped, "log": log}


if __name__ == "__main__":
    main()
