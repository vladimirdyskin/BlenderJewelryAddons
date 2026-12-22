"""
My_Gem_Casts — каст под каждым камнем ряда. Модификатор как My_Prongs: после My_Gems_Curve
в стеке или на отдельном объекте (вход Stones — кривая с камнями).

Камни — инстансы с атрибутом gem_r > 0 (см. tools/nodes/gn_gems_curve_build.py). Stones задан
и на нём есть инстансы — камни берутся с него (Object Info Original), в конце Transform Geometry
матрицей Transform у Object Info Relative; иначе — из стека.

Каст: геометрия объекта Cast (SampleCast — каст под камень-единицу ø 1, как SampleGem),
материал Metal Material, на каждый камень — с матрицей камня (положение, поворот, размер,
у зеркальных копий — отражение), умноженной на свою: Scale Z по Z, Z Offset вверх по Z камня.
Как в старой My_Gems_On_Curve (Cast Scale Z, Cast Z Offset): Z Offset в единицах камня,
то есть растёт вместе с его размером. Каст остаётся инстансом (один меш на все).
Атрибуты gem_* с кастов убираются — иначе следующий модификатор (My_Prongs) примет их за камни.

Show Stones пропускает геометрию из стека. Realize — всё в меш, отражённым переворачиваются грани.

Помощники сборки (B, ensure_interface) — из tools/nodes/gn_prongs_build.py.
Интерфейс: сокеты только добавляются, повторный запуск не сбрасывает значения
на модификаторах. Узлы пересобираются целиком.
"""

import bpy
import importlib.util
import os

GROUP_NAME = "My_Gem_Casts"
PRONGS_PATH = os.path.expanduser("~/GitHub/BlenderJewelryAddons/tools/nodes/gn_prongs_build.py")

# (имя, тип, default, min, max, панель, subtype)
SOCKETS = [
    ("Cast", "NodeSocketObject", None, None, None, None, None),
    ("Stones", "NodeSocketObject", None, None, None, None, None),
    ("Metal Material", "NodeSocketMaterial", None, None, None, None, None),
    ("Show Stones", "NodeSocketBool", True, None, None, None, None),
    ("Realize", "NodeSocketBool", False, None, None, None, None),
    ("Scale Z", "NodeSocketFloat", 1.0, 0.0, None, "Cast", None),
    ("Z Offset", "NodeSocketFloat", 0.0, None, None, "Cast", None),
]


def load_prongs():
    # свой экземпляр модуля: подмена SOCKETS не задевает My_Prongs
    spec = importlib.util.spec_from_file_location("gn_prongs_ref", PRONGS_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.SOCKETS = SOCKETS
    return mod


def build_group():
    pr = load_prongs()
    ng = bpy.data.node_groups.get(GROUP_NAME)
    if ng is None:
        ng = bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    pr.ensure_interface(ng)
    ng.nodes.clear()

    b = pr.B(ng, -300)

    # --- камни: с объекта Stones (если на нём есть инстансы) или из стека ---
    b.section("Stones")
    src = b.node("GeometryNodeObjectInfo", 0, 400, transform_space="ORIGINAL")
    b.link(b.g("Stones"), src.inputs["Object"])
    src_n = b.node("GeometryNodeAttributeDomainSize", 200, 400, component="INSTANCES")
    b.link(src.outputs["Geometry"], src_n.inputs["Geometry"])
    use_obj = b.cmp("GREATER_THAN", src_n.outputs["Instance Count"], 0.0, 400, 400)
    source = b.switch("GEOMETRY", use_obj, b.g("Geometry"), src.outputs["Geometry"], 600, 200)

    xf = b.node("GeometryNodeCaptureAttribute", 800, 200, domain="INSTANCE")
    xf.capture_items.new("MATRIX", "Transform")
    b.link(source, xf.inputs["Geometry"])
    b.link(b.node("GeometryNodeInstanceTransform", 600, -60).outputs["Transform"], xf.inputs["Transform"])
    # камень — gem_r > 0 (у крапанов в том же стеке после Join gem_* = 0)
    is_stone = b.cmp("GREATER_THAN", b.named(pr.ATTR_R, "FLOAT", 600, -200).outputs["Attribute"], 0.0, 800, -200)
    to_pts = b.node("GeometryNodeInstancesToPoints", 1000, 200)
    b.link(xf.outputs["Geometry"], to_pts.inputs["Instances"])
    b.link(is_stone, to_pts.inputs["Selection"])

    # --- каст с матрицей камня ---
    b.section("Casts")
    own = b.node("FunctionNodeCombineTransform", 1200, -200)
    lift = b.node("ShaderNodeCombineXYZ", 1000, -200)
    b.link(b.g("Z Offset"), lift.inputs["Z"])
    b.link(lift.outputs["Vector"], own.inputs["Translation"])
    stretch = b.node("ShaderNodeCombineXYZ", 1000, -400)
    stretch.inputs["X"].default_value = 1.0
    stretch.inputs["Y"].default_value = 1.0
    b.link(b.g("Scale Z"), stretch.inputs["Z"])
    b.link(stretch.outputs["Vector"], own.inputs["Scale"])
    mm = b.node("FunctionNodeMatrixMultiply", 1400, -200)
    b.link(xf.outputs["Transform"], mm.inputs[0])
    b.link(own.outputs["Transform"], mm.inputs[1])

    info = b.node("GeometryNodeObjectInfo", 1000, -600, transform_space="ORIGINAL")
    info.inputs["As Instance"].default_value = False
    b.link(b.g("Cast"), info.inputs["Object"])
    mat = b.node("GeometryNodeSetMaterial", 1200, -600)
    b.link(info.outputs["Geometry"], mat.inputs["Geometry"])
    b.link(b.g("Metal Material"), mat.inputs["Material"])

    iop = b.node("GeometryNodeInstanceOnPoints", 1400, 200)
    b.link(to_pts.outputs["Points"], iop.inputs["Points"])
    b.link(mat.outputs["Geometry"], iop.inputs["Instance"])
    set_xf = b.node("GeometryNodeSetInstanceTransform", 1600, 200)
    b.link(iop.outputs["Instances"], set_xf.inputs["Instances"])
    b.link(mm.outputs[0], set_xf.inputs["Transform"])
    rm = b.node("GeometryNodeRemoveAttribute", 1800, 200)
    rm.inputs["Pattern Mode"].default_value = "Wildcard"
    rm.inputs["Name"].default_value = "gem_*"
    b.link(set_xf.outputs["Instances"], rm.inputs["Geometry"])
    # камни с объекта Stones: из его координат в координаты своего объекта
    rel = b.node("GeometryNodeObjectInfo", 1800, -200, transform_space="RELATIVE")
    b.link(b.g("Stones"), rel.inputs["Object"])
    tf = b.node("GeometryNodeTransform", 2000, -60)
    tf.inputs["Mode"].default_value = "Matrix"
    b.link(rm.outputs["Geometry"], tf.inputs["Geometry"])
    b.link(rel.outputs["Transform"], tf.inputs["Transform"])
    casts = b.switch("GEOMETRY", use_obj, rm.outputs["Geometry"], tf.outputs["Geometry"], 2200, 200)

    # --- выход: своя геометрия из стека + касты ---
    b.frame = None
    keep = b.node("GeometryNodeSwitch", 2200, 420, input_type="GEOMETRY")
    b.link(b.g("Show Stones"), keep.inputs["Switch"])
    b.link(b.g("Geometry"), keep.inputs["True"])
    join = b.node("GeometryNodeJoinGeometry", 2400, 200)
    b.link(casts, join.inputs["Geometry"])
    b.link(keep.outputs["Output"], join.inputs["Geometry"])
    done = b.realize(join.outputs["Geometry"], 2600, 200)
    gout = b.node("NodeGroupOutput", 3800, 200)
    b.link(done, gout.inputs["Geometry"])

    print("Node group '%s' rebuilt: %d nodes" % (GROUP_NAME, len(ng.nodes)))
    return ng


def setup(stones, cast=None, name=None):
    """Объект с модификатором в коллекции объекта Stones. Значения входов не сбрасывает."""
    ng = build_group()
    src = bpy.data.objects[stones]
    name = name or "%s Casts" % stones
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        src.users_collection[0].objects.link(ob)
    md = ob.modifiers.get(GROUP_NAME) or ob.modifiers.new(GROUP_NAME, "NODES")
    md.node_group = ng
    ids = {it.name: it.identifier for it in ng.interface.items_tree
           if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    getattr(md.properties.inputs, ids["Stones"]).value = src
    if cast:
        getattr(md.properties.inputs, ids["Cast"]).value = bpy.data.objects[cast]
    ob.update_tag()
    print("Casts object '%s' set up on '%s'" % (ob.name, stones))
    return ob


def main():
    build_group()


if __name__ == "__main__":
    main()
