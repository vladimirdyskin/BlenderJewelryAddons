"""
Island Pick — одна несвязанная часть (остров) меша другого объекта.

Задача: объект после Boolean распался на несколько частей; каждую часть нужно
получить отдельным объектом, не применяя модификаторы исходника.

Граф: Object Info (Original) → Mesh Island: Island Index == Island → Delete Geometry
(остальное). Порядок островов — как его даёт Mesh Island (по топологии исходника),
поэтому номер стабилен, пока не меняется сетка.

Интерфейс:
    Object — исходник (берётся вычисленная геометрия, со всеми модификаторами)
    Island — номер острова, 0..N-1

setup(src_name, count) — объекты <src>.Part0..N-1 в коллекции исходника, с той же
матрицей и материалами; исходник не трогается. Идемпотентно.

publish() — группа ассетом в каталог MyAsset (запуск на MyAssets.blend; файл сохраняет вызывающий).
"""

import bpy

GROUP_NAME = "Island Pick"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset


def build():
    ng = bpy.data.node_groups.get(GROUP_NAME) or bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    names = {s.name for s in ng.interface.items_tree if s.item_type == "SOCKET"}
    if "Geometry" not in names:
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    if "Object" not in names:
        ng.interface.new_socket("Object", in_out="INPUT", socket_type="NodeSocketObject")
    if "Island" not in names:
        s = ng.interface.new_socket("Island", in_out="INPUT", socket_type="NodeSocketInt")
        s.default_value, s.min_value = 0, 0

    N = ng.nodes
    N.clear()
    L = ng.links.new
    gi = N.new("NodeGroupInput"); gi.location = (-600, 0)
    go = N.new("NodeGroupOutput"); go.location = (400, 0)
    oi = N.new("GeometryNodeObjectInfo"); oi.location = (-400, 100)
    oi.transform_space = "ORIGINAL"
    isl = N.new("GeometryNodeInputMeshIsland"); isl.location = (-400, -150)
    cmp = N.new("FunctionNodeCompare"); cmp.location = (-150, -150)
    cmp.data_type = "INT"; cmp.operation = "NOT_EQUAL"
    dl = N.new("GeometryNodeDeleteGeometry"); dl.location = (150, 0)
    dl.domain = "POINT"

    L(gi.outputs["Object"], oi.inputs["Object"])
    a = [s for s in cmp.inputs if s.enabled]
    L(isl.outputs["Island Index"], a[0])
    L(gi.outputs["Island"], a[1])
    L(oi.outputs["Geometry"], dl.inputs["Geometry"])
    L(cmp.outputs[0], dl.inputs["Selection"])
    L(dl.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def setup(src_name="Cylinder", count=2):
    ng = build()
    src = bpy.data.objects[src_name]
    sock = {s.name: s.identifier for s in ng.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "INPUT"}
    coll = src.users_collection[0]
    out = []
    for i in range(count):
        name = f"{src_name}.Part{i}"
        ob = bpy.data.objects.get(name)
        if ob is None:
            me = bpy.data.meshes.new(name)
            for m in src.data.materials:
                me.materials.append(m)
            ob = bpy.data.objects.new(name, me)
            coll.objects.link(ob)
        ob.matrix_world = src.matrix_world.copy()
        md = ob.modifiers.get("Island Pick") or ob.modifiers.new("Island Pick", "NODES")
        md.node_group = ng
        getattr(md.properties.inputs, sock["Object"]).value = src
        getattr(md.properties.inputs, sock["Island"]).value = i
        ob.update_tag()
        out.append(name)
    print(f"Island Pick: {out}")
    return out


def publish():
    ng = build()
    ng.is_modifier = True
    ng.use_fake_user = True
    ng.asset_mark()
    ng.asset_data.catalog_id = CATALOG_ID
    return ng


if __name__ == "__main__":
    setup()
