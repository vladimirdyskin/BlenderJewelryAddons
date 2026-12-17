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

Prong / Link не указаны (пустой Bounding Box) — строятся из параметров, в осях камня
(Z наружу от рундиста, X по касательной, Y — ось кольца):
    Корзинка — две дуги на Y = ±Prong Gap / 2. Осевая линия — четверть эллипса на сторону:
        x = Spread * sin t,  z = z_e - (z_e - z_b) * cos t,  t от -pi/2 до pi/2
        z_e = Prong Height - Wire Thickness / 2 (кончик), z_b = -Basket Depth + Wire Thickness / 2
        (низ): Height — верх кончика над рундистом, Depth — низ проволоки под ним,
        Spread — ось крапана от оси камня. Такой эллипс ложится на осевую твоей корзинки
        (Subsurf ломаной) с точностью ~0.02 мм. Сечение — прямоугольник Wire Width (вдоль оси
        кольца) × Wire Thickness со скруглением Wire Round, на кончиках — эллипсоид под сечение.
        Prong Offset тут не участвует: корзинка стоит прямо на рундисте.
    Перемычка — брусок Link Length (по касательной) × Link Height (наружу) × Link Width (по оси
        кольца), скругление Link Round по длинным рёбрам, торцы плоские (уходят в проволоку).
    Metal Material — на построенные корзинку и перемычку (на камень не ставится).
        Центр — на полшага, радиус R + Link Offset; Link Rotation не участвует.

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
    # корзинка из параметров (Prong не указан); всё от рундиста камня, мм
    ("Metal Material", "NodeSocketMaterial", None, None, None, None, None),
    ("Wire Width", "NodeSocketFloat", 1.14, 0.01, None, "Prong", "DISTANCE"),
    ("Wire Thickness", "NodeSocketFloat", 1.14, 0.01, None, "Prong", "DISTANCE"),
    ("Wire Round", "NodeSocketFloat", 0.7, 0.0, 1.0, "Prong", "FACTOR"),
    ("Prong Height", "NodeSocketFloat", -0.18, None, None, "Prong", "DISTANCE"),
    ("Prong Spread", "NodeSocketFloat", 1.9, 0.0, None, "Prong", "DISTANCE"),
    ("Basket Depth", "NodeSocketFloat", 3.67, 0.0, None, "Prong", "DISTANCE"),
    ("Prong Gap", "NodeSocketFloat", 2.72, 0.0, None, "Prong", "DISTANCE"),
    # перемычка из параметров (Link не указан)
    ("Link Width", "NodeSocketFloat", 3.3, 0.01, None, "Link", "DISTANCE"),
    ("Link Length", "NodeSocketFloat", 1.78, 0.01, None, "Link", "DISTANCE"),
    ("Link Height", "NodeSocketFloat", 1.15, 0.01, None, "Link", "DISTANCE"),
    ("Link Round", "NodeSocketFloat", 0.8, 0.0, 1.0, "Link", "FACTOR"),
]

ARC_POINTS = 33    # точек на дуге корзинки
FILLET_COUNT = 6   # точек на скругление угла сечения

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

    def sweep(curve, normal, w, h, rnd, x, y):
        """Curve to Mesh: X сечения (w) — по нормали пути, Y (h) — поперёк."""
        nrm = b.node("GeometryNodeSetCurveNormal", x, y)
        b.link(curve, nrm.inputs["Curve"])
        nrm.inputs["Mode"].default_value = "Free"
        nrm.inputs["Normal"].default_value = normal
        rect = b.node("GeometryNodeCurvePrimitiveQuadrilateral", x, y - 300, mode="RECTANGLE")
        b.link(w, rect.inputs["Width"])
        b.link(h, rect.inputs["Height"])
        fil = b.node("GeometryNodeFilletCurve", x + 200, y - 300)
        b.link(rect.outputs["Curve"], fil.inputs["Curve"])
        fil.inputs["Mode"].default_value = "Poly"
        fil.inputs["Count"].default_value = FILLET_COUNT
        fil.inputs["Limit Radius"].default_value = True
        half_min = b.math("MULTIPLY", b.math("MINIMUM", w, h, x, y - 500), 0.5, x + 200, y - 500)
        b.link(b.math("MULTIPLY", rnd, half_min, x + 400, y - 500), fil.inputs["Radius"])
        c2m = b.node("GeometryNodeCurveToMesh", x + 400, y)
        b.link(nrm.outputs["Curve"], c2m.inputs["Curve"])
        b.link(fil.outputs["Curve"], c2m.inputs["Profile Curve"])
        c2m.inputs["Fill Caps"].default_value = True
        return c2m.outputs["Mesh"]

    # --- корзинка из параметров, в осях камня ---
    b.section("Basket")
    X0, Y0 = 0, -6000
    W, T = b.g("Wire Width"), b.g("Wire Thickness")
    half_t = b.math("MULTIPLY", T, 0.5, X0, Y0 - 400)
    z_e = b.math("SUBTRACT", b.g("Prong Height"), half_t, X0 + 200, Y0 - 300)
    z_b = b.math("SUBTRACT", half_t, b.g("Basket Depth"), X0 + 200, Y0 - 500)
    line = b.node("GeometryNodeMeshLine", X0, Y0, mode="OFFSET")
    line.inputs["Count"].default_value = ARC_POINTS
    a_idx = b.node("GeometryNodeInputIndex", X0, Y0 - 700)
    t = b.math("MULTIPLY", b.math("SUBTRACT", b.math("DIVIDE", a_idx.outputs["Index"], ARC_POINTS - 1,
                                                     X0 + 200, Y0 - 700), 0.5, X0 + 400, Y0 - 700),
               math.pi, X0 + 600, Y0 - 700)
    a_pos = b.node("ShaderNodeCombineXYZ", X0 + 1200, Y0 - 700)
    b.link(b.math("MULTIPLY", b.math("SINE", t, None, X0 + 800, Y0 - 650), b.g("Prong Spread"), X0 + 1000, Y0 - 650),
           a_pos.inputs["X"])
    drop = b.math("MULTIPLY", b.math("SUBTRACT", z_e, z_b, X0 + 800, Y0 - 450),
                  b.math("COSINE", t, None, X0 + 800, Y0 - 800), X0 + 1000, Y0 - 800)
    b.link(b.math("SUBTRACT", z_e, drop, X0 + 1100, Y0 - 900), a_pos.inputs["Z"])
    a_set = b.node("GeometryNodeSetPosition", X0 + 1400, Y0)
    b.link(line.outputs["Mesh"], a_set.inputs["Geometry"])
    b.link(a_pos.outputs[0], a_set.inputs["Position"])
    a_curve = b.node("GeometryNodeMeshToCurve", X0 + 1600, Y0)
    b.link(a_set.outputs["Geometry"], a_curve.inputs["Mesh"])
    arc = sweep(a_curve.outputs["Curve"], (0.0, 1.0, 0.0), W, T, b.g("Wire Round"), X0 + 1800, Y0)
    # кончики — эллипсоид под сечение
    sph = b.node("GeometryNodeMeshUVSphere", X0 + 1800, Y0 - 900)
    sph.inputs["Segments"].default_value = 24
    sph.inputs["Rings"].default_value = 12
    sph.inputs["Radius"].default_value = 0.5
    sph_scale = b.node("ShaderNodeCombineXYZ", X0 + 1800, Y0 - 1100)
    b.link(T, sph_scale.inputs["X"])
    b.link(W, sph_scale.inputs["Y"])
    b.link(T, sph_scale.inputs["Z"])
    arc_join = b.node("GeometryNodeJoinGeometry", X0 + 2800, Y0)
    b.link(arc, arc_join.inputs["Geometry"])
    for k, sign in enumerate((1.0, -1.0)):
        tip = b.node("ShaderNodeCombineXYZ", X0 + 2200, Y0 - 900 - k * 200)
        b.link(b.math("MULTIPLY", b.g("Prong Spread"), sign, X0 + 2000, Y0 - 900 - k * 200), tip.inputs["X"])
        b.link(z_e, tip.inputs["Z"])
        tr = b.node("GeometryNodeTransform", X0 + 2400, Y0 - 900 - k * 200)
        b.link(sph.outputs["Mesh"], tr.inputs["Geometry"])
        b.link(tip.outputs[0], tr.inputs["Translation"])
        b.link(sph_scale.outputs[0], tr.inputs["Scale"])
        b.link(tr.outputs["Geometry"], arc_join.inputs["Geometry"])
    basket = b.node("GeometryNodeJoinGeometry", X0 + 3400, Y0)
    half_gap = b.math("MULTIPLY", b.g("Prong Gap"), 0.5, X0 + 2800, Y0 - 400)
    for k, sign in enumerate((1.0, -1.0)):
        off = b.node("ShaderNodeCombineXYZ", X0 + 3000, Y0 - 300 - k * 200)
        b.link(b.math("MULTIPLY", half_gap, sign, X0 + 2800, Y0 - 600 - k * 200), off.inputs["Y"])
        tr = b.node("GeometryNodeTransform", X0 + 3200, Y0 - k * 200)
        b.link(arc_join.outputs["Geometry"], tr.inputs["Geometry"])
        b.link(off.outputs[0], tr.inputs["Translation"])
        b.link(tr.outputs["Geometry"], basket.inputs["Geometry"])

    # --- перемычка из параметров: брусок вдоль оси кольца ---
    b.section("Link Bar")
    X0, Y0 = 0, -8000
    lw_half = b.math("MULTIPLY", b.g("Link Width"), 0.5, X0, Y0 - 200)
    l_start = b.node("ShaderNodeCombineXYZ", X0 + 200, Y0 - 200)
    b.link(b.math("MULTIPLY", lw_half, -1.0, X0, Y0 - 350), l_start.inputs["Y"])
    l_end = b.node("ShaderNodeCombineXYZ", X0 + 200, Y0 - 400)
    b.link(lw_half, l_end.inputs["Y"])
    l_line = b.node("GeometryNodeCurvePrimitiveLine", X0 + 400, Y0)
    b.link(l_start.outputs[0], l_line.inputs["Start"])
    b.link(l_end.outputs[0], l_line.inputs["End"])
    bar = sweep(l_line.outputs["Curve"], (1.0, 0.0, 0.0), b.g("Link Length"), b.g("Link Height"),
                b.g("Link Round"), X0 + 600, Y0)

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
    b.link(basket.outputs["Geometry"], mat_b.inputs["Geometry"])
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
