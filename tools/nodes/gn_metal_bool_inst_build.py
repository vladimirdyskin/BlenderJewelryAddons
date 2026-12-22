"""
My_Metal_Bool_Inst — булеан металла, который лежит внутри инстансов; камни не трогаются.

Обёртка над My_Metal_Bool (тот режет только меш-компоненту). Модификатор в конец стека объекта,
где касты и камни разложены инстансами (Circular Instance Array + My Instance Face и т.п.).

Repeat Zone разворачивает вложенные инстансы по одному уровню, Depth раз:
    камень (инстанс с атрибутом gem_r > 0, его ставят My_Stone и My_Gems_Curve) не разворачивается никогда;
    металл, ставший мешем, уходит в My_Metal_Bool (острова объединяются, из них вычитаются резаки);
    у зеркальных инстансов (det < 0) грани после Realize вывернуты — Flip Faces;
    металл глубже Depth остаётся инстансами и НЕ режется (например, шарики гризанта).

Material ставится на весь результат реза: Manifold сбивает индексы материалов, если среди слотов
есть пустой (замер: стенки каста получали материал камня). Вход пуст — металл без материала.

Камни без gem_r (обычный SampleGem) при достаточном Depth станут мешем — для них нода не годится.

Запуск: exec(open(путь).read(), ns); ns["setup"](объект, резак, материал).
"""

import importlib.util
import os

import bpy

REPO = os.path.expanduser("~/GitHub/BlenderJewelryAddons")
METAL_PATH = os.path.join(REPO, "tools", "nodes", "gn_metal_bool_build.py")

GROUP_NAME = "My_Metal_Bool_Inst"
# (имя, тип, default, min, max, панель, subtype)
SOCKETS = [
    ("BoolObject", "NodeSocketObject", None, None, None, None, None),
    ("BoolCollection", "NodeSocketCollection", None, None, None, None, None),
    ("Smooth", "NodeSocketBool", True, None, None, None, None),
    ("Depth", "NodeSocketInt", 3, 0, 10, None, None),
    ("Material", "NodeSocketMaterial", None, None, None, None, None),
]


def metal_builder():
    spec = importlib.util.spec_from_file_location("gn_metal_bool_ref", METAL_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_group():
    mb = metal_builder()
    ss = mb.stone_builder()
    metal_ng = bpy.data.node_groups.get(mb.GROUP_NAME) or mb.build_group()
    ss.SOCKETS[GROUP_NAME] = SOCKETS
    ng, b, gi = ss.begin(GROUP_NAME)

    # --- уровень за уровнем: металл в меш, камни остаются инстансами ---
    b.section("Unwrap")
    r_in = b.node("GeometryNodeRepeatInput", 0, 0)
    r_out = b.node("GeometryNodeRepeatOutput", 1800, 0)
    r_in.pair_with_output(r_out)
    r_out.repeat_items.clear()
    r_out.repeat_items.new("GEOMETRY", "Geometry")
    r_out.repeat_items.new("GEOMETRY", "Metal")
    b.link(gi(None, "Depth"), r_in.inputs["Iterations"])
    b.link(b.g("Geometry"), r_in.inputs["Geometry"])

    det = b.node("FunctionNodeMatrixDeterminant", 200, -300)
    b.link(b.node("GeometryNodeInstanceTransform", 0, -300).outputs["Transform"], det.inputs[0])
    cap = b.node("GeometryNodeCaptureAttribute", 600, 0, domain="INSTANCE")
    cap.capture_items.new("BOOLEAN", "Mirrored")
    b.link(r_in.outputs["Geometry"], cap.inputs["Geometry"])
    b.link(b.cmp("LESS_THAN", det.outputs[0], 0.0, 400, -300), cap.inputs["Mirrored"])
    not_gem = b.cmp("LESS_EQUAL", b.enabled_out(b.named("gem_r", "FLOAT", 400, -500), "Attribute"), 0.0, 600, -500)
    real = b.node("GeometryNodeRealizeInstances", 800, 0)
    real.inputs["Realize All"].default_value = False
    real.inputs["Depth"].default_value = 1
    b.link(cap.outputs["Geometry"], real.inputs["Geometry"])
    b.link(not_gem, real.inputs["Selection"])
    parts = b.node("GeometryNodeSeparateComponents", 1000, 0)
    b.link(real.outputs[0], parts.inputs["Geometry"])
    flip = b.node("GeometryNodeFlipFaces", 1200, 200)
    b.link(parts.outputs["Mesh"], flip.inputs["Mesh"])
    b.link(cap.outputs["Mirrored"], flip.inputs["Selection"])
    b.link(ss.join(b, [s for s in parts.outputs if s.name != "Mesh"], 1400, -200), r_out.inputs["Geometry"])
    b.link(ss.join(b, [r_in.outputs["Metal"], flip.outputs[0]], 1400, 200), r_out.inputs["Metal"])

    # --- булеан металла, остальное присоединяется в конце ---
    b.section("Boolean")
    cut = b.node("GeometryNodeGroup", 2100, 200)
    cut.node_tree = metal_ng
    b.link(r_out.outputs["Metal"], cut.inputs["Geometry"])
    for name in ("BoolObject", "BoolCollection", "Smooth"):
        b.link(gi(None, name), cut.inputs[name])
    paint = b.node("GeometryNodeSetMaterial", 2300, 200)
    b.link(cut.outputs["Geometry"], paint.inputs["Geometry"])
    b.link(gi(None, "Material"), paint.inputs["Material"])
    out = ss.join(b, [paint.outputs["Geometry"], r_out.outputs["Geometry"]], 2500, 0)
    return ss.finish(b, ng, out, 2700)


def setup(ob, cutter=None, material=None, depth=None):
    """Модификатор в конце стека объекта (уже есть — тот же)."""
    ng = bpy.data.node_groups.get(GROUP_NAME) or build_group()
    ob = bpy.data.objects[ob] if isinstance(ob, str) else ob
    md = next((m for m in ob.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        md = ob.modifiers.new(GROUP_NAME, "NODES")
        md.node_group = ng
    keys = {i.name: i.identifier for i in ng.interface.items_tree
            if i.item_type == "SOCKET" and i.in_out == "INPUT"}
    if cutter is not None:
        cutter = bpy.data.objects[cutter] if isinstance(cutter, str) else cutter
        getattr(md.properties.inputs, keys["BoolObject"]).value = cutter
    if material is not None:
        material = bpy.data.materials[material] if isinstance(material, str) else material
        getattr(md.properties.inputs, keys["Material"]).value = material
    if depth is not None:
        getattr(md.properties.inputs, keys["Depth"]).value = depth
    ob.update_tag()
    print("Instanced metal boolean set up on '%s'" % ob.name)
    return md


def main():
    build_group()


if __name__ == "__main__":
    main()
