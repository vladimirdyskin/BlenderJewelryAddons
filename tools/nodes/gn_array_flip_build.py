"""
My Array Flip — линейный массив, в котором каждая вторая копия отражена по Y.

Задача: звенья теннисного браслета с грушами — одно звено как есть, следующее
зеркально по Y, дальше снова как есть. Штатный Array (Blender 5.2) для этого
не годится: Scale копится линейно (1, -1, -3, -5 ...), а не чередуется.

Граф:
    Mesh Line (Count, Offset) — точки массива, первая в origin объекта
    Instance on Points        — вся входная геометрия одной копией на точку
    Scale у Instance on Points — (1, -1, 1) на нечётных точках, (1, 1, 1) на чётных

Отражение идёт относительно точки массива (origin объекта + шаг), в осях объекта.
Вход не реализуется: вложенные инстансы (камни как ссылки на объект) остаются
инстансами. У отражённых копий масштаб отрицательный — после Realize Instances
их грани вывернуты, нужен Flip Faces.

Интерфейс группы:
    Geometry — вход (обычно инстансы от предыдущего модификатора)
    Count    — число копий
    Offset   — шаг между соседними копиями

Скрипт идемпотентен: повторный запуск пересобирает узлы группы с тем же именем;
сокеты интерфейса только добавляются, если их нет — значения на модификаторах сохраняются.

Мастер-версия — ассет (каталог MyAsset) в MyAssets.blend. Публикация и обновление —
publish() фоновым Blender на самом MyAssets.blend, чтобы не трогать открытую сессию:

    BLENDER_USER_RESOURCES=<временная папка>/5.2 Blender --factory-startup --background \\
        ".../AssetLibrary/MyAssets.blend" --python tools/nodes/gn_array_flip_build.py -- publish
"""

import os
import sys

import bpy

GROUP_NAME = "My Array Flip"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset
ASSET_FILE = "MyAssets.blend"
SAVE_VERSIONS = 3                                       # factory-startup держит только .blend1


def ensure_interface(ng):
    """Сокеты по именам: недостающие добавить, существующие не трогать."""
    names = {(it.name, it.in_out) for it in ng.interface.items_tree if it.item_type == "SOCKET"}
    if ("Geometry", "INPUT") not in names:
        ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    if ("Count", "INPUT") not in names:
        s = ng.interface.new_socket("Count", in_out="INPUT", socket_type="NodeSocketInt")
        s.default_value = 2
        s.min_value = 1
        s.max_value = 10000
    if ("Offset", "INPUT") not in names:
        s = ng.interface.new_socket("Offset", in_out="INPUT", socket_type="NodeSocketVector")
        s.default_value = (1.0, 0.0, 0.0)
    if ("Geometry", "OUTPUT") not in names:
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")


def build_group(name=GROUP_NAME):
    """Собрать (или пересобрать) node group. Возвращает готовую группу."""
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.nodes.clear()  # datablock и интерфейс оставляем — ссылки и значения модификаторов живут
    ng.is_modifier = True
    ensure_interface(ng)

    n = ng.nodes.new
    L = ng.links.new

    gin = n("NodeGroupInput"); gin.location = (-600, 0)

    line = n("GeometryNodeMeshLine"); line.location = (-300, 150)
    line.mode = "OFFSET"
    line.count_mode = "TOTAL"

    # нечётная точка -> отражение по Y
    index = n("GeometryNodeInputIndex"); index.location = (-600, -250)
    odd = n("ShaderNodeMath"); odd.location = (-400, -250)
    odd.operation = "MODULO"
    odd.inputs[1].default_value = 2.0
    scale = n("GeometryNodeSwitch"); scale.location = (-200, -250)
    scale.input_type = "VECTOR"
    en = lambda nm: next(s for s in scale.inputs if s.name == nm and s.enabled)
    en("False").default_value = (1.0, 1.0, 1.0)
    en("True").default_value = (1.0, -1.0, 1.0)

    inst = n("GeometryNodeInstanceOnPoints"); inst.location = (50, 0)
    gout = n("NodeGroupOutput"); gout.location = (300, 0)

    L(gin.outputs["Count"], line.inputs["Count"])
    L(gin.outputs["Offset"], line.inputs["Offset"])
    L(index.outputs["Index"], odd.inputs[0])
    L(odd.outputs["Value"], scale.inputs["Switch"])
    L(line.outputs["Mesh"], inst.inputs["Points"])
    L(gin.outputs["Geometry"], inst.inputs["Instance"])
    L(next(s for s in scale.outputs if s.enabled), inst.inputs["Scale"])
    L(inst.outputs["Instances"], gout.inputs["Geometry"])

    print("Node group '%s' rebuilt: %d nodes" % (name, len(ng.nodes)))
    return ng


def attach(obj_name, count=2, offset=(1.0, 0.0, 0.0)):
    """Повесить группу на объект последним модификатором. Модификатор переиспользуется, если уже есть."""
    obj = bpy.data.objects[obj_name]
    ng = bpy.data.node_groups[GROUP_NAME]
    md = next((m for m in obj.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        md = obj.modifiers.new(GROUP_NAME, "NODES")
        md.node_group = ng
    ids = {s.name: s.identifier for s in ng.interface.items_tree
           if s.item_type == "SOCKET" and s.in_out == "INPUT"}
    getattr(md.properties.inputs, ids["Count"]).value = count
    getattr(md.properties.inputs, ids["Offset"]).value = offset
    obj.update_tag()
    print("Modifier attached to %s: count=%d offset=%s" % (obj_name, count, tuple(offset)))
    return md


def publish():
    """Собрать группу в открытом MyAssets.blend, пометить ассетом в каталоге MyAsset и сохранить файл."""
    assert os.path.basename(bpy.data.filepath) == ASSET_FILE, "open %s first" % ASSET_FILE
    ng = build_group()
    ng.use_fake_user = True
    ng.asset_mark()
    ng.asset_data.catalog_id = CATALOG_ID
    bpy.context.preferences.filepaths.save_version = SAVE_VERSIONS
    bpy.ops.wm.save_mainfile()
    print("Published '%s' to %s" % (ng.name, ASSET_FILE))


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "publish" in args:
        publish()
    else:
        build_group()


if __name__ == "__main__":
    main()
