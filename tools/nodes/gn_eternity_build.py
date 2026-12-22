"""
My_Eternity — дорожка (eternity) по кругу: камень + корзинка + перемычка, N раз.
Модификатор на отдельном объекте без меша, ось кольца — Y, круг в плоскости XZ
(как у Circular Instance Array в RingEternity.blend).

Расчёт:
    d   — диаметр камня: ширина Bounding Box объекта Stone по X × его Scale X
          (у камня JewelCraft меш единичный, размер — масштаб объекта)
    R   — радиус центров рундиста = Inner Diameter / 2 + Girdle Height
    Зазор Gap — между ближайшими точками рундистов соседей (край рундиста лежит на
    расстоянии rho = sqrt(R² + d²/4) от оси, на угол atan(d / 2R) от центра камня):
        полшага = atan(d / 2R) + asin(Gap / 2rho)
    Count = 0: N = floor(pi / полшага) — сколько влезет, остаток поровну на зазоры.
    Count > 0: N = Count, зазор какой выйдет.
    Шаг = 2pi / N, первый камень на +X, дальше к +Z.

Оси инстанса (как в исходной сцене): Z — от оси кольца наружу, Y — ось кольца,
X — по касательной назад (к предыдущему камню). Поворот Euler (0, pi/2 - угол, 0).
Объект (Stone / Prong / Link) ставится As Instance со своим масштабом и поворотом,
без своего положения — как у My Instance Face.
    Prong — на угле камня, радиус R + Prong Offset.
    Link  — на полшага дальше, радиус R + Link Offset, плюс Link Rotation (в осях инстанса).

Prong / Link не указаны (пустой Bounding Box) — строятся из параметров тем же конвейером,
что объекты Prong и Cube в RingEternity.blend, в осях камня (Z наружу от рундиста, X по
касательной, Y — ось кольца):
    Корзинка — ломаная кончик (Tip) -> плечо (Mid) -> колено (Low) -> низ (Bottom Z, X = 0),
        зеркало по X со сваркой (направление рёбер как в Prong), на Y = -Prong Gap / 2 -> Subdivision 2 -> Edge Offset (Wire Width,
        Offset 0.5) -> BB_Solidify (Wire Thickness) -> Subdivision 3 -> зеркало по Y.
        Edge Offset и BB_Solidify — группы из файла (без них сборка останавливается).
        Prong Offset тут не участвует: точки уже заданы от рундиста.
    Перемычка — бокс Link Length (по касательной) × Link Width (по оси кольца) × Link Height
        (наружу), crease: рёбра вдоль оси кольца — Link Crease, остальные 1 -> Subdivision 3.
        Центр — на полшага, радиус R + Link Offset; Link Rotation не участвует.
    Metal Material — на построенные корзинку и перемычку (на камень не ставится).
    Smooth Angle — автосмут их же: рёбра с углом не больше Smooth Angle гладкие, остальные
        острые, грани гладкие (Smooth by Angle с Ignore Sharpness). Камень не трогается:
        Set Shade Smooth на камне ломает ссылку на объект для JewelCraft.

На точках камней до инстансов — атрибуты gem_order, gem_up, gem_along, gem_r, gem_size,
gem_mirror (см. tools/nodes/gn_gems_curve_build.py): по ним работает My_Gem_Cutters.
У корзинок и перемычек после Join gem_* = 0, катеры их камнями не считают.

Помощники сборки (B, ensure_interface) — из tools/nodes/gn_prongs_build.py.
Интерфейс: сокеты только добавляются, значения на модификаторах не сбрасываются.
Узлы пересобираются целиком.
"""

import bpy
import importlib.util
import math
import os

GROUP_NAME = "My_Eternity"
PRONGS_PATH = os.path.expanduser("~/GitHub/BlenderJewelryAddons/tools/nodes/gn_prongs_build.py")

# (имя, тип, default, min, max, панель, subtype)
SOCKETS = [
    ("Stone", "NodeSocketObject", None, None, None, None, None),
    ("Inner Diameter", "NodeSocketFloat", 17.0, 1.0, None, None, "DISTANCE"),
    ("Girdle Height", "NodeSocketFloat", 3.0, None, None, None, "DISTANCE"),
    ("Gap", "NodeSocketFloat", 0.2, None, None, None, "DISTANCE"),
    ("Count", "NodeSocketInt", 0, 0, None, None, None),
    ("Prong", "NodeSocketObject", None, None, None, "Prong", None),
    ("Prong Offset", "NodeSocketFloat", -1.0, None, None, "Prong", "DISTANCE"),
    ("Link", "NodeSocketObject", None, None, None, "Link", None),
    ("Link Offset", "NodeSocketFloat", -1.7, None, None, "Link", "DISTANCE"),
    ("Link Rotation", "NodeSocketVector", (0.0, -math.pi / 2, 0.0), None, None, "Link", "EULER"),
    ("Metal Material", "NodeSocketMaterial", None, None, None, None, None),
    # корзинка из параметров (Prong не указан): точки ломаной в осях камня, мм от рундиста
    ("Wire Width", "NodeSocketFloat", 1.4, 0.01, None, "Prong", "DISTANCE"),
    ("Wire Thickness", "NodeSocketFloat", 1.4, 0.01, None, "Prong", "DISTANCE"),
    ("Tip X", "NodeSocketFloat", 2.809, None, None, "Prong", "DISTANCE"),
    ("Tip Z", "NodeSocketFloat", 0.788, None, None, "Prong", "DISTANCE"),
    ("Mid X", "NodeSocketFloat", 2.388, None, None, "Prong", "DISTANCE"),
    ("Mid Z", "NodeSocketFloat", -1.675, None, None, "Prong", "DISTANCE"),
    ("Low X", "NodeSocketFloat", 1.608, None, None, "Prong", "DISTANCE"),
    ("Low Z", "NodeSocketFloat", -2.847, None, None, "Prong", "DISTANCE"),
    ("Bottom Z", "NodeSocketFloat", -3.416, None, None, "Prong", "DISTANCE"),
    ("Prong Gap", "NodeSocketFloat", 1.482, 0.0, None, "Prong", "DISTANCE"),
    # перемычка из параметров (Link не указан)
    ("Link Width", "NodeSocketFloat", 3.302, 0.01, None, "Link", "DISTANCE"),
    ("Link Length", "NodeSocketFloat", 1.795, 0.01, None, "Link", "DISTANCE"),
    ("Link Height", "NodeSocketFloat", 1.158, 0.01, None, "Link", "DISTANCE"),
    ("Link Crease", "NodeSocketFloat", 0.3, 0.0, 1.0, "Link", "FACTOR"),
    # автосмут построенного металла (как модификатор Smooth by Angle)
    ("Smooth Angle", "NodeSocketFloat", math.radians(30.0), 0.0, math.pi, None, "ANGLE"),
]


ATTRS = ("gem_order", "gem_up", "gem_along", "gem_r", "gem_size", "gem_mirror")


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
    ng.nodes.clear()
    pr.ensure_interface(ng)
    b = pr.B(ng, x=-600)

    # --- камень: диаметр и радиус ряда ---
    b.section("Stone Size")
    st_info = b.node("GeometryNodeObjectInfo", 0, 0, transform_space="ORIGINAL")
    b.link(b.g("Stone"), st_info.inputs["Object"])
    st_info.inputs["As Instance"].default_value = False
    bbox = b.node("GeometryNodeBoundBox", 200, 0)
    b.link(st_info.outputs["Geometry"], bbox.inputs["Geometry"])
    width = b.vmath("SUBTRACT", bbox.outputs["Max"], bbox.outputs["Min"], 400, 0)
    w_sep = b.node("ShaderNodeSeparateXYZ", 600, 0)
    b.link(width, w_sep.inputs[0])
    s_sep = b.node("ShaderNodeSeparateXYZ", 600, -160)
    b.link(st_info.outputs["Scale"], s_sep.inputs[0])
    d = b.math("MULTIPLY", w_sep.outputs["X"], s_sep.outputs["X"], 800, 0)
    half_d = b.math("MULTIPLY", d, 0.5, 1000, 0)
    R = b.math("ADD", b.math("MULTIPLY", b.g("Inner Diameter"), 0.5, 800, -300), b.g("Girdle Height"), 1000, -300)

    # --- число камней и шаг ---
    b.section("Count")
    a = b.math("ARCTAN2", half_d, R, 1300, 0)
    rho = b.math("SQRT", b.math("ADD", b.math("MULTIPLY", R, R, 1300, -200),
                                b.math("MULTIPLY", half_d, half_d, 1300, -360), 1500, -200), None, 1700, -200)
    gb = b.math("ARCSINE", b.math("DIVIDE", b.g("Gap"), b.math("MULTIPLY", rho, 2.0, 1900, -200), 2100, -200),
                None, 2300, -200)
    n_auto = b.math("MAXIMUM", b.math("FLOOR", b.math("DIVIDE", math.pi, b.math("ADD", a, gb, 2500, 0), 2700, 0),
                                      None, 2900, 0), 1.0, 3100, 0)
    use_auto = b.cmp("LESS_THAN", b.g("Count"), 1.0, 3100, -200)
    n = b.switch("FLOAT", use_auto, b.g("Count"), n_auto, 3300, 0)
    step = b.math("DIVIDE", 2 * math.pi, n, 3500, 0)

    # --- точки на круге: радиус R + offset, угол i*шаг + phase ---
    def ring(label, radius, phase, y):
        b.section(label)
        idx = b.node("GeometryNodeInputIndex", 3700, y - 200)
        ang = b.math("MULTIPLY", idx.outputs["Index"], step, 3900, y - 200)
        if phase is not None:
            ang = b.math("ADD", ang, phase, 4100, y - 200)
        cos = b.math("COSINE", ang, None, 4300, y - 100)
        sin = b.math("SINE", ang, None, 4300, y - 260)
        pos = b.node("ShaderNodeCombineXYZ", 4500, y - 100)
        b.link(b.math("MULTIPLY", cos, radius, 4700, y - 60), pos.inputs["X"])
        b.link(b.math("MULTIPLY", sin, radius, 4700, y - 220), pos.inputs["Z"])
        pts = b.node("GeometryNodePoints", 4900, y)
        b._set(pts.inputs["Count"], n)
        b.link(pos.outputs[0], pts.inputs["Position"])
        rot = b.node("ShaderNodeCombineXYZ", 4700, y - 400)
        b.link(b.math("SUBTRACT", math.pi / 2, ang, 4500, y - 400), rot.inputs["Y"])
        e2r = b.node("FunctionNodeEulerToRotation", 4900, y - 400)
        b.link(rot.outputs[0], e2r.inputs[0])
        return pts.outputs["Points"], e2r.outputs[0], (cos, sin, idx)

    def place(points, frame, obj_sock, x, y, extra_rot=None):
        info = b.node("GeometryNodeObjectInfo", x, y - 300, transform_space="ORIGINAL")
        b.link(obj_sock, info.inputs["Object"])
        info.inputs["As Instance"].default_value = True
        rot = frame
        if extra_rot is not None:
            e2r = b.node("FunctionNodeEulerToRotation", x, y - 560)
            b.link(extra_rot, e2r.inputs[0])
            rr = b.node("FunctionNodeRotateRotation", x + 200, y - 560, rotation_space="LOCAL")
            b.link(rot, rr.inputs["Rotation"])
            b.link(e2r.outputs[0], rr.inputs["Rotate By"])
            rot = rr.outputs[0]
        # свой поворот объекта — в осях инстанса
        rr2 = b.node("FunctionNodeRotateRotation", x + 400, y - 400, rotation_space="LOCAL")
        b.link(rot, rr2.inputs["Rotation"])
        b.link(info.outputs["Rotation"], rr2.inputs["Rotate By"])
        iop = b.node("GeometryNodeInstanceOnPoints", x + 600, y)
        b.link(points, iop.inputs["Points"])
        b.link(info.outputs["Geometry"], iop.inputs["Instance"])
        b.link(rr2.outputs[0], iop.inputs["Rotation"])
        b.link(info.outputs["Scale"], iop.inputs["Scale"])
        return iop.outputs["Instances"]

    def place_geo(points, frame, geo, x, y):
        iop = b.node("GeometryNodeInstanceOnPoints", x, y)
        b.link(points, iop.inputs["Points"])
        b.link(geo, iop.inputs["Instance"])
        b.link(frame, iop.inputs["Rotation"])
        return iop.outputs["Instances"]

    def has_object(obj_sock, x, y):
        # объект указан — у его геометрии ненулевой Bounding Box
        info = b.node("GeometryNodeObjectInfo", x, y, transform_space="ORIGINAL")
        b.link(obj_sock, info.inputs["Object"])
        bb = b.node("GeometryNodeBoundBox", x + 200, y)
        b.link(info.outputs["Geometry"], bb.inputs["Geometry"])
        size = b.vmath("LENGTH", b.vmath("SUBTRACT", bb.outputs["Max"], bb.outputs["Min"], x + 400, y), None,
                       x + 600, y)
        return b.cmp("GREATER_THAN", size, 0.0, x + 800, y)

    def subdiv(geo, level, x, y):
        # как модификатор Subdivision: Keep Boundaries, All, Limit Surface, crease_edge
        sd = b.node("GeometryNodeSubdivisionSurface", x, y)
        b.link(geo, sd.inputs["Mesh"])
        sd.inputs["Level"].default_value = level
        b.link(b.named("crease_edge", "FLOAT", x - 200, y - 200).outputs["Attribute"], sd.inputs["Edge Crease"])
        return sd.outputs["Mesh"]

    def vec(xs, ys, zs, x, y):
        v = b.node("ShaderNodeCombineXYZ", x, y)
        for sock, val in zip(("X", "Y", "Z"), (xs, ys, zs)):
            if val is not None:
                b._set(v.inputs[sock], val)
        return v.outputs[0]

    def autosmooth(geo, x, y):
        ang = b.node("GeometryNodeInputMeshEdgeAngle", x, y - 200)
        sharp = b.node("GeometryNodeSetShadeSmooth", x + 200, y, domain="EDGE")
        b.link(geo, sharp.inputs["Geometry"])
        b.link(b.cmp("LESS_EQUAL", ang.outputs["Unsigned Angle"], b.g("Smooth Angle"), x, y - 400),
               sharp.inputs["Shade Smooth"])
        faces = b.node("GeometryNodeSetShadeSmooth", x + 400, y, domain="FACE")
        b.link(sharp.outputs["Geometry"], faces.inputs["Geometry"])
        faces.inputs["Shade Smooth"].default_value = True
        return faces.outputs["Geometry"]

    # --- корзинка из параметров: твой конвейер Prong, в осях камня ---
    b.section("Basket")
    X0, Y0 = 0, -6000
    for gname in ("Edge Offset", "BB_Solidify"):
        if gname not in bpy.data.node_groups:
            raise RuntimeError("Node group '%s' not found (needed by basket)" % gname)
    y_cage = b.math("MULTIPLY", b.g("Prong Gap"), 0.5, X0, Y0 - 1200)
    # половина ломаной: кончик -> плечо -> колено -> низ, потом зеркало по X со сваркой.
    # Ломаная на Y = +Prong Gap / 2: Edge Offset ведёт ленту в +Y (наружу от камня), как у Prong
    # на -Y после Mirror Y — сверено замером (до 0.016 мм)
    cage = [(b.g("Tip X"), b.g("Tip Z")), (b.g("Mid X"), b.g("Mid Z")),
            (b.g("Low X"), b.g("Low Z")), (0.0, b.g("Bottom Z"))]
    sw = b.node("GeometryNodeIndexSwitch", X0 + 600, Y0 - 300, data_type="VECTOR")
    while len(sw.index_switch_items) < len(cage):
        sw.index_switch_items.new()
    for k, (cx, cz) in enumerate(cage):
        b.link(vec(cx, y_cage, cz, X0 + 400, Y0 - 300 - k * 160), sw.inputs[k + 1])
    b.link(b.node("GeometryNodeInputIndex", X0 + 400, Y0 - 100).outputs["Index"], sw.inputs["Index"])
    line = b.node("GeometryNodeMeshLine", X0 + 600, Y0, mode="OFFSET")
    line.inputs["Count"].default_value = len(cage)
    setp0 = b.node("GeometryNodeSetPosition", X0 + 800, Y0)
    b.link(line.outputs["Mesh"], setp0.inputs["Geometry"])
    b.link(sw.outputs[0], setp0.inputs["Position"])
    mx = b.node("GeometryNodeTransform", X0 + 800, Y0 - 200)
    b.link(setp0.outputs["Geometry"], mx.inputs["Geometry"])
    mx.inputs["Scale"].default_value = (-1.0, 1.0, 1.0)
    jx = b.node("GeometryNodeJoinGeometry", X0 + 900, Y0)
    b.link(setp0.outputs["Geometry"], jx.inputs["Geometry"])
    b.link(mx.outputs["Geometry"], jx.inputs["Geometry"])
    setp = b.node("GeometryNodeMergeByDistance", X0 + 950, Y0)
    b.link(jx.outputs["Geometry"], setp.inputs["Geometry"])
    setp.inputs["Distance"].default_value = 0.001
    geo = subdiv(setp.outputs["Geometry"], 2, X0 + 1000, Y0)
    eo = b.node("GeometryNodeGroup", X0 + 1200, Y0)
    eo.node_tree = bpy.data.node_groups["Edge Offset"]
    b.link(geo, eo.inputs["Mesh"])
    b.link(b.g("Wire Width"), eo.inputs["Distance"])
    eo.inputs["Offset"].default_value = 0.5
    sol = b.node("GeometryNodeGroup", X0 + 1400, Y0)
    sol.node_tree = bpy.data.node_groups["BB_Solidify"]
    b.link(eo.outputs["Mesh"], sol.inputs["Geometry"])
    b.link(b.g("Wire Thickness"), sol.inputs["Thickness"])
    geo = subdiv(sol.outputs["Geometry"], 3, X0 + 1600, Y0)
    # зеркало по Y (вторая дуга)
    mir = b.node("GeometryNodeTransform", X0 + 1800, Y0 - 200)
    b.link(geo, mir.inputs["Geometry"])
    mir.inputs["Scale"].default_value = (1.0, -1.0, 1.0)
    flip = b.node("GeometryNodeFlipFaces", X0 + 2000, Y0 - 200)
    b.link(mir.outputs["Geometry"], flip.inputs["Mesh"])
    basket = b.node("GeometryNodeJoinGeometry", X0 + 2200, Y0)
    b.link(geo, basket.inputs["Geometry"])
    b.link(flip.outputs["Mesh"], basket.inputs["Geometry"])
    basket_geo = autosmooth(basket.outputs["Geometry"], X0 + 2400, Y0)

    # --- перемычка из параметров: бокс -> Subdivision 3, как Cube ---
    b.section("Link Bar")
    X0, Y0 = 0, -8000
    cube = b.node("GeometryNodeMeshCube", X0, Y0)
    b.link(vec(b.g("Link Length"), b.g("Link Width"), b.g("Link Height"), X0 - 200, Y0), cube.inputs["Size"])
    # рёбра вдоль оси кольца (Y) — Link Crease, остальные (торцы) — 1
    ev = b.node("GeometryNodeInputMeshEdgeVertices", X0, Y0 - 300)
    dy = b.vmath("SUBTRACT", ev.outputs["Position 2"], ev.outputs["Position 1"], X0 + 200, Y0 - 300)
    dy_sep = b.node("ShaderNodeSeparateXYZ", X0 + 400, Y0 - 300)
    b.link(dy, dy_sep.inputs[0])
    along_y = b.cmp("GREATER_THAN", b.math("ABSOLUTE", dy_sep.outputs["Y"], None, X0 + 600, Y0 - 300), 1e-4,
                    X0 + 800, Y0 - 300)
    crease = b.switch("FLOAT", along_y, 1.0, b.g("Link Crease"), X0 + 1000, Y0 - 300)
    st = b.node("GeometryNodeStoreNamedAttribute", X0 + 1200, Y0, data_type="FLOAT", domain="EDGE")
    st.inputs["Name"].default_value = "crease_edge"
    b.link(cube.outputs["Mesh"], st.inputs["Geometry"])
    b.link(crease, b.enabled(st, "Value"))
    bar = autosmooth(subdiv(st.outputs["Geometry"], 3, X0 + 1600, Y0), X0 + 1800, Y0)

    # --- камни + gem_* на точках ---
    pts, frame, (cos, sin, idx) = ring("Stones", R, None, -800)
    up = b.node("ShaderNodeCombineXYZ", 5100, -1100)
    b.link(cos, up.inputs["X"])
    b.link(sin, up.inputs["Z"])
    along = b.node("ShaderNodeCombineXYZ", 5100, -1260)  # ось X камня: (sin, 0, -cos)
    b.link(sin, along.inputs["X"])
    b.link(b.math("MULTIPLY", cos, -1.0, 4900, -1300), along.inputs["Z"])
    geo = pts
    for k, (name, dtype, val) in enumerate((
            ("gem_order", "FLOAT", idx.outputs["Index"]),
            ("gem_up", "FLOAT_VECTOR", up.outputs[0]),
            ("gem_along", "FLOAT_VECTOR", along.outputs[0]),
            ("gem_r", "FLOAT", half_d),
            ("gem_size", "FLOAT", d),
            ("gem_mirror", "FLOAT", 1.0))):
        st = b.node("GeometryNodeStoreNamedAttribute", 5300 + k * 200, -800, data_type=dtype, domain="POINT")
        st.inputs["Name"].default_value = name
        b.link(geo, st.inputs["Geometry"])
        b._set(b.enabled(st, "Value"), val)
        geo = st.outputs["Geometry"]
    stones = place(geo, frame, b.g("Stone"), 6600, -800)

    # --- корзинки: объект Prong или из параметров ---
    pts, frame, _ = ring("Prongs", b.math("ADD", R, b.g("Prong Offset"), 3500, -2000), None, -2400)
    prongs_obj = place(pts, frame, b.g("Prong"), 6600, -2400)
    pts, frame, _ = ring("Baskets", R, None, -3200)
    mat_b = b.node("GeometryNodeSetMaterial", 6400, -3400)
    b.link(basket_geo, mat_b.inputs["Geometry"])
    b.link(b.g("Metal Material"), mat_b.inputs["Material"])
    prongs_gen = place_geo(pts, frame, mat_b.outputs["Geometry"], 6600, -3200)
    prongs = b.switch("GEOMETRY", has_object(b.g("Prong"), 6200, -2000), prongs_gen, prongs_obj, 7200, -2400)

    # --- перемычки на полшага: объект Link или брусок ---
    half_step = b.math("MULTIPLY", step, 0.5, 3500, -3800)
    pts, frame, _ = ring("Links", b.math("ADD", R, b.g("Link Offset"), 3500, -3600), half_step, -4000)
    links_obj = place(pts, frame, b.g("Link"), 6600, -4000, extra_rot=b.g("Link Rotation"))
    mat_l = b.node("GeometryNodeSetMaterial", 6400, -5000)
    b.link(bar, mat_l.inputs["Geometry"])
    b.link(b.g("Metal Material"), mat_l.inputs["Material"])
    links_gen = place_geo(pts, frame, mat_l.outputs["Geometry"], 6600, -4800)
    links = b.switch("GEOMETRY", has_object(b.g("Link"), 6200, -3600), links_gen, links_obj, 7200, -4000)

    b.frame = None
    join = b.node("GeometryNodeJoinGeometry", 7600, -800)
    for s in (stones, prongs, links):
        b.link(s, join.inputs["Geometry"])
    gout = b.node("NodeGroupOutput", 7800, -800)
    b.link(join.outputs["Geometry"], gout.inputs["Geometry"])

    print("Node group '%s' rebuilt: %d nodes" % (GROUP_NAME, len(ng.nodes)))
    return ng


def setup(name="Eternity", collection=None, values=None):
    """Объект без меша с модификатором My_Eternity. values — {имя входа: значение}."""
    ng = build_group()
    obj = bpy.data.objects.get(name)
    if obj is None:
        obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        (collection or bpy.context.scene.collection).objects.link(obj)
    md = next((m for m in obj.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        md = obj.modifiers.new(GROUP_NAME, "NODES")
        md.node_group = ng
    ids = {it.name: it.identifier for it in ng.interface.items_tree
           if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    for k, v in (values or {}).items():
        getattr(md.properties.inputs, ids[k]).value = v
    obj.update_tag()
    print("Object '%s' set up" % obj.name)
    return obj


def main():
    build_group()


if __name__ == "__main__":
    main()
