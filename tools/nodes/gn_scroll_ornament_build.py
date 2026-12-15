"""
Scroll Ornament — объёмный ювелирный завиток по кривой (модификатор на объекте-кривой).

Задача: нарисованная кривая превращается в замкнутый меш-завиток. Радиус точки
кривой (Alt+S) меняет только ширину в плоскости XY объекта, высота по локальной Z
задаётся отдельно и от радиуса не зависит. Штатный Bevel кривой масштабирует
профиль по обеим осям, поэтому здесь профиль расставляется своей формулой.

Как устроено:
    1. На сплайн (Capture, домен CURVE): длина L, длины кончиков c0 / c1
       (= полуширина на конце, вместе не больше 0.9 L), число сечений.
    2. Resample Curve даёт нужное число точек на сплайн; место каждого сечения
       вдоль исходной кривой считается заново и берётся через Sample Curve:
           кончик:  s = c * (1 - cos a), множитель m = sin a, a = 0..pi/2
                    (в плане полукруг, по высоте сходит на нет)
           тело:    равномерно между кончиками, m = 1
       На точку (Capture, POINT): центр, бок = normalize(Z x касательная),
       полуширина = radius * Width / 2 * m, высота = Thickness * m, метка кончика.
    3. Curve to Mesh с единичной окружностью, у которой захвачены её (px, py).
       Число точек окружности кратно 4 — есть вершина ровно на верху профиля.
    4. Сечение — вектор (x, z, центр) из Menu Switch; точка меша:
           P = центр_кривой + бок * x * полуширина + Z * (центр * Thickness + z * высота)
       Dome                (px, max(py, 0), 0)            купол, плоская спинка на Z = 0
       Oval                (px, py / 2, 0.5)              эллипс, лежит на Z = 0
       Rounded Rectangle   суперэллипс |x|^e, y^e, e = Corner Roundness
       Rectangle + Dome    стенка Wall Height + тот же купол над ней
       Rectangle + Ridge   стенка + два ската с острым ребром по центру:
                           h = (1 - |x|)^q, q = 2.5^(-Slope Bulge)
       У сечений со стенкой две крайние нижние точки окружности встают в углы
       спинки (x = +-1) — стенка строго вертикальна при любом числе точек.
    5. Merge by Distance (Connected, только кольцо кончика) закрывает кончики.
       End Segments = 0 — плоский срез (Fill Caps).
    6. Mirror: половина отражается через локальную плоскость YZ (X = 0) и сваривается
       с отражением в одно тело. Сторона, которая остаётся, — та, где середина сплайна.
       Вершина, зашедшая за плоскость, сдвигается вдоль касательной своего сечения
       точно на плоскость (стык «на ус»: у прямого участка все дорожки сходятся в свои
       точки пересечения с плоскостью). Конец сплайна ближе полуширины к плоскости —
       стык: кончик там не скругляется, крайнее сечение целиком ложится на плоскость
       (недотянутая кривая дотягивается по касательной). Грани, оказавшиеся в плоскости
       (торцы, схлопнутые кольца), удаляются, шов сваривает Merge by Distance.
       Сдвиг ограничен 4 полуширинами: если кривая идёт почти вдоль плоскости,
       остаток добирается сдвигом по X.
    7. Shade Smooth; острые рёбра — где угол между гранями > 60 градусов и где
       третья компонента вектора сечения равна -1 (гребень, верх стенки у
       невыпуклых скатов): гребень остаётся острым и на плоской широкой ленте.

«Вверх» — локальная Z объекта, наклон (Tilt) кривой не учитывается. Несколько
сплайнов дают отдельные замкнутые тела, перекрытия между ними не склеиваются.
Острый угол внутри одного сплайна (Vector-ручки) не обрабатывается — только стык у зеркала.

Интерфейс группы:
    Curve             — вход
    Width             — полная ширина там, где радиус точки = 1
    Thickness         — высота по локальной Z
    Section           — сечение (меню)
    Corner Roundness  — Rounded Rectangle: 0 острые верхние рёбра, 1 = Dome
    Wall Height       — Rectangle + Dome / Ridge: доля Thickness под стенку
    Slope Bulge       — Rectangle + Ridge: -1 вогнутые скаты, 0 прямые, +1 выпуклые
    Step              — шаг сечений вдоль кривой
    Profile Segments  — точек в сечении (округляется вверх до кратного 4)
    End Segments      — колец в скруглённом кончике, 0 = плоский срез
    Mirror            — зеркало через локальную X = 0 со сваркой половин

Скрипт идемпотентен: повторный запуск пересобирает узлы группы с тем же именем;
сокеты интерфейса только добавляются, если их нет — значения на модификаторах
сохраняются (выбранное сечение запоминается по имени и возвращается после сборки).

Мастер-версия — ассет (каталог MyAsset) в MyAssets.blend. Публикация и обновление —
publish() фоновым Blender на самом MyAssets.blend, чтобы не трогать открытую сессию:

    BLENDER_USER_RESOURCES=<временная папка>/5.2 Blender --factory-startup --background \\
        ".../AssetLibrary/MyAssets.blend" --python tools/nodes/gn_scroll_ornament_build.py -- publish
"""

import os
import sys
from math import pi

import bpy

GROUP_NAME = "Scroll Ornament"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset
ASSET_FILE = "MyAssets.blend"
SAVE_VERSIONS = 3                                       # factory-startup держит только .blend1
ASSET_DESCRIPTION = ("Curve to raised scroll ornament. Curve point radius (Alt+S) changes the width only; "
                     "Thickness is the height along local Z.")
SECTIONS = ["Dome", "Oval", "Rounded Rectangle", "Rectangle + Dome", "Rectangle + Ridge"]
BULGE_BASE = 2.5       # Slope Bulge = +-1 -> показатель ската 1 / 2.5 и 2.5
SHARP_ANGLE = pi / 3   # ребро острее этого угла между гранями — sharp
MERGE_DIST = 1e-5
PLANE_EPS = 1e-5       # ближе этого к плоскости зеркала — «на плоскости»
SEAM_DIST = 1e-4       # сварка шва зеркала
SLIDE_LIMIT = 4.0      # сдвиг на плоскость вдоль касательной — не дальше стольких полуширин

# (имя, тип, default, min, max, subtype, подсказка)
SOCKETS = [
    ("Width", "NodeSocketFloat", 0.6, 0.0, None, "DISTANCE", "Full width where the curve radius is 1.0"),
    ("Thickness", "NodeSocketFloat", 0.3, 0.0, None, "DISTANCE",
     "Height along local Z, independent of the curve radius"),
    ("Section", "NodeSocketMenu", SECTIONS[0], None, None, None, "Cross-section shape"),
    ("Corner Roundness", "NodeSocketFloat", 0.4, 0.05, 1.0, "FACTOR",
     "Rounded Rectangle only: 0 = sharp top corners, 1 = same as Dome"),
    ("Wall Height", "NodeSocketFloat", 0.4, 0.05, 1.0, "FACTOR",
     "Rectangle + Dome / Ridge: part of Thickness taken by the vertical wall"),
    ("Slope Bulge", "NodeSocketFloat", 0.0, -1.0, 1.0, "FACTOR",
     "Rectangle + Ridge only: -1 concave slopes, 0 straight, 1 convex"),
    ("Step", "NodeSocketFloat", 0.1, 0.01, None, "DISTANCE", "Distance between cross-sections along the curve"),
    ("Profile Segments", "NodeSocketInt", 16, 8, 128, None,
     "Points in the cross-section (rounded up to a multiple of 4)"),
    ("End Segments", "NodeSocketInt", 6, 0, 32, None, "Rings in the rounded tip; 0 = flat cut"),
    ("Mirror", "NodeSocketBool", False, None, None, None,
     "Mirror across local X = 0; parts crossing the plane are cut on it and the halves are welded"),
]


def ensure_interface(ng):
    """Сокеты по именам: недостающие добавить, существующие не трогать; порядок — как в SOCKETS.
    Возвращает [(identifier, default)] добавленных — их значения проставляются на модификаторы."""
    items = {(it.name, it.in_out): it for it in ng.interface.items_tree if it.item_type == "SOCKET"}
    added = []
    if ("Curve", "INPUT") not in items:
        items[("Curve", "INPUT")] = ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    if ("Mesh", "OUTPUT") not in items:
        ng.interface.new_socket("Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for name, kind, default, mn, mx, subtype, desc in SOCKETS:
        if (name, "INPUT") in items:
            continue
        s = ng.interface.new_socket(name, in_out="INPUT", socket_type=kind)
        s.description = desc
        if kind != "NodeSocketMenu":   # default меню — после сборки, когда известны пункты
            if subtype:
                s.subtype = subtype
            s.default_value = default
            if mn is not None:
                s.min_value = mn
            if mx is not None:
                s.max_value = mx
        items[(name, "INPUT")] = s
        added.append((s.identifier, default))
    for name in reversed(["Curve"] + [s[0] for s in SOCKETS]):
        ng.interface.move(items[(name, "INPUT")], 0)
    return added


def build_group(name=GROUP_NAME):
    """Собрать (или пересобрать) node group. Возвращает готовую группу."""
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    users = [md for obj in bpy.data.objects for md in obj.modifiers if md.type == "NODES" and md.node_group == ng]
    # пункты нового Menu Switch получают другие внутренние id, а модификатор хранит id —
    # без этого после пересборки сечение на модификаторах само меняется; запоминаем его по имени
    sec_id = next((it.identifier for it in ng.interface.items_tree
                   if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == "Section"), None)
    kept = [(md, getattr(md.properties.inputs, sec_id).value) for md in users] if sec_id else []
    ng.nodes.clear()
    added = ensure_interface(ng)
    ng.is_modifier = True
    nodes, links = ng.nodes, ng.links
    gi = nodes.new("NodeGroupInput")
    go = nodes.new("NodeGroupOutput")

    # ---------- помощники ----------
    def put(sock, v):
        if v is None:
            return
        if hasattr(v, "is_linked"):  # это сокет
            links.new(v, sock)
        else:
            sock.default_value = v

    def math(op, a=None, b=None, label=""):
        n = nodes.new("ShaderNodeMath")
        n.operation, n.hide, n.label = op, True, label
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def clamp(v, lo, hi, label=""):
        return math("MINIMUM", math("MAXIMUM", v, lo), hi, label)

    def vmath(op, a=None, b=None, scale=None, label=""):
        n = nodes.new("ShaderNodeVectorMath")
        n.operation, n.hide, n.label = op, True, label
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        if scale is not None:   # сокет Scale есть только у операции SCALE
            put(n.inputs["Scale"], scale)
        return n.outputs[0]

    def switch(cond, false_v, true_v, label=""):
        n = nodes.new("GeometryNodeSwitch")
        n.input_type, n.hide, n.label = "FLOAT", True, label
        put(n.inputs["Switch"], cond)
        put(n.inputs["False"], false_v)
        put(n.inputs["True"], true_v)
        return n.outputs[0]

    def vswitch(cond, false_v, true_v, label=""):
        n = nodes.new("GeometryNodeSwitch")
        n.input_type, n.hide, n.label = "VECTOR", True, label
        put(n.inputs["Switch"], cond)
        put(n.inputs["False"], false_v)
        put(n.inputs["True"], true_v)
        return n.outputs[0]

    def sep_xyz(v):
        n = nodes.new("ShaderNodeSeparateXYZ")
        n.hide = True
        links.new(v, n.inputs[0])
        return n.outputs

    def xyz(x=None, y=None, z=None, label=""):
        n = nodes.new("ShaderNodeCombineXYZ")
        n.hide, n.label = True, label
        for sock, v in zip(n.inputs, (x, y, z)):
            put(sock, v)
        return n.outputs[0]

    def capture(geo, domain, items, label):
        n = nodes.new("GeometryNodeCaptureAttribute")
        n.domain, n.label = domain, label
        links.new(geo, n.inputs["Geometry"])
        outs = {}
        for typ, nm, sock in items:
            n.capture_items.new(typ, nm)
            links.new(sock, n.inputs[nm])
            outs[nm] = n.outputs[nm]
        return n.outputs["Geometry"], outs

    def sample_curve(mode, value, param, curve_index, label):
        n = nodes.new("GeometryNodeSampleCurve")
        n.mode, n.data_type, n.use_all_curves, n.label = mode, "FLOAT", False, label
        links.new(gi.outputs["Curve"], n.inputs["Curves"])
        links.new(value, n.inputs["Value"])
        put(n.inputs["Factor" if mode == "FACTOR" else "Length"], param)
        links.new(curve_index, n.inputs["Curve Index"])
        return n

    W, T = gi.outputs["Width"], gi.outputs["Thickness"]
    step, pseg, eseg = gi.outputs["Step"], gi.outputs["Profile Segments"], gi.outputs["End Segments"]
    radius = nodes.new("GeometryNodeInputRadius").outputs[0]
    half_w = math("MULTIPLY", W, 0.5, "half width")

    # ---------- 1. данные на сплайн ----------
    L = nodes.new("GeometryNodeSplineLength").outputs["Length"]
    cyc = nodes.new("GeometryNodeInputSplineCyclic").outputs[0]
    idx = nodes.new("GeometryNodeInputIndex").outputs[0]
    mirror = gi.outputs["Mirror"]
    e0 = sample_curve("FACTOR", radius, 0.0, idx, "spline start")
    e1 = sample_curve("FACTOR", radius, 1.0, idx, "spline end")
    r0, r1 = e0.outputs["Value"], e1.outputs["Value"]
    is_open = math("SUBTRACT", 1.0, cyc, "open spline")
    # зеркало: остаётся сторона, где середина сплайна; конец ближе полуширины к плоскости — стык
    mid = sample_curve("FACTOR", radius, 0.5, idx, "spline middle")
    sgn = switch(math("LESS_THAN", sep_xyz(mid.outputs["Position"])["X"], 0.0), 1.0, -1.0, "kept side: +1 / -1")
    join = []
    for e, r_end, nm in ((e0, r0, "start"), (e1, r1, "end")):
        near = math("LESS_THAN", math("MULTIPLY", sep_xyz(e.outputs["Position"])["X"], sgn),
                    math("ADD", math("MULTIPLY", r_end, half_w), PLANE_EPS), "%s within half width of the plane" % nm)
        join.append(math("MULTIPLY", math("MULTIPLY", mirror, is_open), near, "join %s to the mirror plane" % nm))
    round_tips = math("MULTIPLY", is_open, math("GREATER_THAN", eseg, 0.5), "open spline & round tips")
    cap0 = math("MULTIPLY", round_tips, math("SUBTRACT", 1.0, join[0]), "round tip at start")
    cap1 = math("MULTIPLY", round_tips, math("SUBTRACT", 1.0, join[1]), "round tip at end")
    c0r = switch(cap0, 0.0, math("MULTIPLY", r0, half_w))
    c1r = switch(cap1, 0.0, math("MULTIPLY", r1, half_w))
    # кончики вместе не длиннее 90% сплайна
    k = math("MINIMUM", 1.0, math("DIVIDE", math("MULTIPLY", L, 0.9), math("MAXIMUM", math("ADD", c0r, c1r), 1e-9)),
             "fit tips")
    c0 = math("MULTIPLY", c0r, k, "tip length start")
    c1 = math("MULTIPLY", c1r, k, "tip length end")
    body = math("SUBTRACT", math("SUBTRACT", L, c0), c1, "body length")
    nb = math("MAXIMUM", 1.0, math("CEIL", math("DIVIDE", body, math("MAXIMUM", step, 1e-4))), "body segments")
    nc0 = switch(cap0, 0.0, eseg, "tip rings at start")
    nc1 = switch(cap1, 0.0, eseg, "tip rings at end")
    count = switch(cyc, math("ADD", math("ADD", nb, 1.0), math("ADD", nc0, nc1)), math("MAXIMUM", nb, 3.0),
                   "ring count")
    geo1, a = capture(gi.outputs["Curve"], "CURVE", [
        ("FLOAT", "Length", L), ("FLOAT", "Tip Start", c0), ("FLOAT", "Tip End", c1),
        ("FLOAT", "Body Segments", nb), ("FLOAT", "Tip Rings Start", nc0), ("FLOAT", "Tip Rings End", nc1),
        ("INT", "Spline Index", idx), ("BOOLEAN", "Cyclic", cyc),
        ("FLOAT", "Side Sign", sgn), ("BOOLEAN", "Join Start", join[0]), ("BOOLEAN", "Join End", join[1])],
        "per spline")
    res = nodes.new("GeometryNodeResampleCurve")
    res.inputs["Mode"].default_value = "Count"
    links.new(geo1, res.inputs["Curve"])
    links.new(count, res.inputs["Count"])

    # ---------- 2. расстановка сечений вдоль сплайна ----------
    i = nodes.new("GeometryNodeSplineParameter").outputs["Index"]
    npts = nodes.new("GeometryNodeSplineLength").outputs["Point Count"]
    j = math("SUBTRACT", math("SUBTRACT", npts, 1.0), i, "index from end")
    in_s = math("LESS_THAN", i, a["Tip Rings Start"], "in start tip")
    in_e = math("LESS_THAN", j, a["Tip Rings End"], "in end tip")
    th_s = math("MULTIPLY", math("DIVIDE", i, math("MAXIMUM", a["Tip Rings Start"], 1.0)), pi / 2)
    th_e = math("MULTIPLY", math("DIVIDE", j, math("MAXIMUM", a["Tip Rings End"], 1.0)), pi / 2)
    s_s = math("MULTIPLY", a["Tip Start"], math("SUBTRACT", 1.0, math("COSINE", th_s)))
    s_e = math("SUBTRACT", a["Length"], math("MULTIPLY", a["Tip End"], math("SUBTRACT", 1.0, math("COSINE", th_e))))
    body_c = math("SUBTRACT", math("SUBTRACT", a["Length"], a["Tip Start"]), a["Tip End"])
    s_open = math("ADD", a["Tip Start"],
                  math("MULTIPLY", math("DIVIDE", math("SUBTRACT", i, a["Tip Rings Start"]), a["Body Segments"]), body_c))
    s_cyc = math("MULTIPLY", math("DIVIDE", i, npts), a["Length"])
    s = switch(in_s, switch(in_e, switch(a["Cyclic"], s_open, s_cyc), s_e), s_s, "length along spline")
    m = switch(in_s, switch(in_e, 1.0, math("SINE", th_e)), math("SINE", th_s), "tip factor")
    smp = sample_curve("LENGTH", radius, s, a["Spline Index"], "sample original curve")
    side = vmath("NORMALIZE", vmath("CROSS_PRODUCT", (0.0, 0.0, 1.0), smp.outputs["Tangent"]), label="side (in XY)")
    hw_full = math("MULTIPLY", smp.outputs["Value"], half_w, "half width without tip factor")
    hw = math("MULTIPLY", hw_full, m, "half width = radius * W/2")
    ht = math("MULTIPLY", T, m, "height (no radius!)")
    tip = math("MAXIMUM", math("MULTIPLY", in_s, math("LESS_THAN", i, 0.5)),
               math("MULTIPLY", in_e, math("LESS_THAN", j, 0.5)), "tip point")
    # крайнее сечение у стыка с зеркалом целиком ложится на плоскость
    on_seam = math("MAXIMUM", math("MULTIPLY", a["Join Start"], math("LESS_THAN", i, 0.5)),
                   math("MULTIPLY", a["Join End"], math("LESS_THAN", j, 0.5)), "end ring on the mirror plane")
    geo2, b = capture(res.outputs["Curve"], "POINT", [
        ("VECTOR", "Center", smp.outputs["Position"]), ("VECTOR", "Side", side),
        ("FLOAT", "Half Width", hw), ("FLOAT", "Height", ht), ("BOOLEAN", "Tip", tip),
        ("VECTOR", "Tangent", smp.outputs["Tangent"]), ("FLOAT", "Slide Limit", math("MULTIPLY", hw_full, SLIDE_LIMIT)),
        ("BOOLEAN", "On Seam", on_seam), ("FLOAT", "Side Sign", a["Side Sign"])], "per ring")

    # ---------- 3. профиль ----------
    circ = nodes.new("GeometryNodeCurvePrimitiveCircle")
    circ.mode = "RADIUS"
    circ.inputs["Radius"].default_value = 1.0
    ppts = math("MULTIPLY", math("MAXIMUM", math("CEIL", math("DIVIDE", pseg, 4.0)), 2.0), 4.0, "profile points")
    links.new(ppts, circ.inputs["Resolution"])
    ppos = nodes.new("GeometryNodeInputPosition").outputs[0]
    geo3, p = capture(circ.outputs["Curve"], "POINT", [("VECTOR", "Profile", ppos)], "profile xy")
    c2m = nodes.new("GeometryNodeCurveToMesh")
    links.new(geo2, c2m.inputs["Curve"])
    links.new(geo3, c2m.inputs["Profile Curve"])
    c2m.inputs["Scale"].default_value = 1.0
    links.new(math("LESS_THAN", eseg, 0.5, "flat cut -> fill caps"), c2m.inputs["Fill Caps"])

    # ---------- 4. сечения: вектор (x, z относительно центра, центр по z в долях толщины) ----------
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.hide = True
    links.new(p["Profile"], sep.inputs[0])
    px, py = sep.outputs["X"], sep.outputs["Y"]
    top = math("MAXIMUM", py, 0.0, "flat back (y >= 0)")
    vec = {"Dome": xyz(px, top, 0.0, "dome"),
           "Oval": xyz(px, math("MULTIPLY", py, 0.5), 0.5, "oval")}

    # прямоугольник со скруглением = суперэллипс: |x|^e, y^e
    e = math("MAXIMUM", gi.outputs["Corner Roundness"], 0.05)
    vec["Rounded Rectangle"] = xyz(math("MULTIPLY", math("SIGN", px), math("POWER", math("ABSOLUTE", px), e)),
                                   math("POWER", top, e), 0.0, "rounded rectangle")

    # сечения со стенкой: две крайние нижние точки встают в углы спинки (x = +-1) — стенка вертикальна
    wall = math("MAXIMUM", gi.outputs["Wall Height"], 0.05, "wall part")
    rest = math("SUBTRACT", 1.0, wall, "part above the wall")
    below = math("LESS_THAN", py, -1e-4, "back points")
    x_back = clamp(math("DIVIDE", px, math("COSINE", math("DIVIDE", 2 * pi, ppts))), -1.0, 1.0, "back x, corners at +-1")
    vec["Rectangle + Dome"] = xyz(switch(below, px, x_back),
                                  switch(below, math("ADD", wall, math("MULTIPLY", rest, top), "wall + dome"), 0.0),
                                  0.0, "rectangle + dome")

    # скаты с острым ребром: h = (1-|x|)^q, q = BULGE_BASE^(-bulge);
    # точки ставятся по t (0 у стенки, 1 на гребне): |x| = 1 - t^(1/r), h = t^r, r = sqrt(q)
    bulge = clamp(gi.outputs["Slope Bulge"], -1.0, 1.0, "bulge -1..1")
    r = math("POWER", BULGE_BASE, math("MULTIPLY", bulge, -0.5), "sqrt of slope exponent")
    theta = math("ARCCOSINE", clamp(px, -1.0, 1.0), label="profile angle 0..pi")
    sgn = math("SUBTRACT", 1.0, math("MULTIPLY", theta, 2 / pi), "1 at right wall, -1 at left")
    t = math("MAXIMUM", math("SUBTRACT", 1.0, math("ABSOLUTE", sgn)), 0.0, "0 at wall, 1 at ridge")
    x_slope = math("MULTIPLY", math("SIGN", sgn), math("SUBTRACT", 1.0, math("POWER", t, math("DIVIDE", 1.0, r))),
                   "slope x")
    z_slope = math("ADD", wall, math("MULTIPLY", rest, math("POWER", t, r)), "wall + slope")
    # острые продольные рёбра: гребень всегда; верх стенки — пока скаты не выпуклые
    ridge = math("MULTIPLY", math("LESS_THAN", math("ABSOLUTE", px), 1e-3), math("GREATER_THAN", py, 0.5), "ridge point")
    wall_top = math("MULTIPLY", math("MULTIPLY", math("GREATER_THAN", math("ABSOLUTE", px), 0.999),
                                     math("LESS_THAN", math("ABSOLUTE", py), 1e-4)),
                    math("LESS_THAN", bulge, 0.25), "wall top, slopes not convex")
    vec["Rectangle + Ridge"] = xyz(switch(below, x_slope, x_back), switch(below, z_slope, 0.0),
                                   math("MULTIPLY", math("MAXIMUM", ridge, wall_top), -1.0, "sharp mark = -1"),
                                   "rectangle + ridge")

    msw = nodes.new("GeometryNodeMenuSwitch")
    msw.data_type, msw.label = "VECTOR", "section"
    msw.enum_items.clear()
    for nm in SECTIONS:
        msw.enum_items.new(nm)
    links.new(gi.outputs["Section"], msw.inputs["Menu"])
    for nm in SECTIONS:
        links.new(vec[nm], msw.inputs[nm])
    sec = nodes.new("ShaderNodeSeparateXYZ")
    sec.hide = True
    links.new(msw.outputs["Output"], sec.inputs[0])

    # ---------- точка = центр + бок*x*полуширина + Z*(центр*T + z*высота) ----------
    center = math("MAXIMUM", sec.outputs["Z"], 0.0, "center (sharp mark removed)")
    up = xyz(z=math("ADD", math("MULTIPLY", center, T), math("MULTIPLY", sec.outputs["Y"], b["Height"])))
    pos = vmath("ADD", vmath("ADD", b["Center"],
                             vmath("SCALE", b["Side"], scale=math("MULTIPLY", sec.outputs["X"], b["Half Width"]))),
                up, label="final position")
    # зеркало: вершина за плоскостью (и всё крайнее сечение у стыка) едет вдоль касательной на плоскость
    xs = math("MULTIPLY", sep_xyz(pos)["X"], b["Side Sign"], "distance into the kept side")
    tx = math("MULTIPLY", sep_xyz(b["Tangent"])["X"], b["Side Sign"], "tangent across the plane")
    tx_safe = switch(math("LESS_THAN", math("ABSOLUTE", tx), 1e-3), tx, 1e-3, "no division by zero")
    lim = b["Slide Limit"]
    slide = clamp(math("DIVIDE", math("MULTIPLY", xs, -1.0), tx_safe), math("MULTIPLY", lim, -1.0), lim, "slide along tangent")
    slid = sep_xyz(vmath("ADD", pos, vmath("SCALE", b["Tangent"], scale=slide)))
    to_plane = math("MULTIPLY", mirror, math("MAXIMUM", math("LESS_THAN", xs, 0.0), b["On Seam"]), "move to the mirror plane")
    pos = vswitch(to_plane, pos, xyz(0.0, slid["Y"], slid["Z"]), "position with mirror cut")
    setp = nodes.new("GeometryNodeSetPosition")
    links.new(c2m.outputs["Mesh"], setp.inputs["Geometry"])
    links.new(pos, setp.inputs["Position"])
    mrg = nodes.new("GeometryNodeMergeByDistance")
    mrg.label = "close tips"
    mrg.inputs["Mode"].default_value = "Connected"
    mrg.inputs["Distance"].default_value = MERGE_DIST
    links.new(setp.outputs["Geometry"], mrg.inputs["Geometry"])
    links.new(b["Tip"], mrg.inputs["Selection"])

    # ---------- 5. зеркало: грани в плоскости убрать, половину отразить, шов сварить ----------
    # за плоскостью вершин уже нет, поэтому центр грани на плоскости = вся грань в плоскости
    fpos = nodes.new("GeometryNodeInputPosition").outputs[0]
    dele = nodes.new("GeometryNodeDeleteGeometry")
    dele.domain, dele.mode, dele.label = "FACE", "ALL", "faces in the mirror plane"
    links.new(mrg.outputs["Geometry"], dele.inputs["Geometry"])
    links.new(math("LESS_THAN", math("ABSOLUTE", sep_xyz(fpos)["X"]), PLANE_EPS, "face in the plane"), dele.inputs["Selection"])
    flip_x = nodes.new("GeometryNodeTransform")
    flip_x.label = "mirror X"
    flip_x.inputs["Scale"].default_value = (-1.0, 1.0, 1.0)
    links.new(dele.outputs["Geometry"], flip_x.inputs["Geometry"])
    flip_f = nodes.new("GeometryNodeFlipFaces")
    links.new(flip_x.outputs["Geometry"], flip_f.inputs["Mesh"])
    both = nodes.new("GeometryNodeJoinGeometry")
    links.new(dele.outputs["Geometry"], both.inputs["Geometry"])
    links.new(flip_f.outputs["Mesh"], both.inputs["Geometry"])
    weld = nodes.new("GeometryNodeMergeByDistance")
    weld.label = "weld mirror seam"
    weld.inputs["Mode"].default_value = "All"
    weld.inputs["Distance"].default_value = SEAM_DIST
    links.new(both.outputs["Geometry"], weld.inputs["Geometry"])
    spos = nodes.new("GeometryNodeInputPosition").outputs[0]
    links.new(math("LESS_THAN", math("ABSOLUTE", sep_xyz(spos)["X"]), SEAM_DIST, "seam vertex"), weld.inputs["Selection"])
    msw_geo = nodes.new("GeometryNodeSwitch")
    msw_geo.input_type, msw_geo.label = "GEOMETRY", "mirror on / off"
    links.new(mirror, msw_geo.inputs["Switch"])
    links.new(mrg.outputs["Geometry"], msw_geo.inputs["False"])
    links.new(weld.outputs["Geometry"], msw_geo.inputs["True"])

    # ---------- 6. сглаживание и острые рёбра ----------
    sm = nodes.new("GeometryNodeSetShadeSmooth")
    sm.domain = "FACE"
    links.new(msw_geo.outputs["Output"], sm.inputs[0])
    ang = nodes.new("GeometryNodeInputMeshEdgeAngle")
    sh = nodes.new("GeometryNodeSetShadeSmooth")
    sh.domain = "EDGE"
    sh.inputs["Shade Smooth"].default_value = False
    links.new(sm.outputs[0], sh.inputs[0])
    links.new(math("MAXIMUM", math("GREATER_THAN", ang.outputs["Unsigned Angle"], SHARP_ANGLE, "edge > 60 deg"),
                   math("LESS_THAN", sec.outputs["Z"], -0.75, "marked edge"), "sharp: angle or mark"),
              sh.inputs["Selection"])
    links.new(sh.outputs[0], go.inputs["Mesh"])
    _layout(ng)

    # default меню задаётся, когда пункты уже известны (после связи с Menu Switch)
    ng.interface_update(bpy.context)
    section = next(it for it in ng.interface.items_tree
                   if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == "Section")
    section.default_value = SECTIONS[0]
    # новый сокет на уже существующем модификаторе в 5.2 получает 0 / пусто, а не default
    for md in users:
        for ident, default in added:
            getattr(md.properties.inputs, ident).value = default
    for md, value in kept:
        if value in SECTIONS:
            getattr(md.properties.inputs, sec_id).value = value
    for obj in bpy.data.objects:
        if any(md in users for md in obj.modifiers):
            obj.update_tag()

    print("Node group '%s' rebuilt: %d nodes" % (name, len(ng.nodes)))
    return ng


def _layout(ng):
    """Раскладка узлов по колонкам (глубина от входа), чтобы дерево читалось."""
    depth = {n: 0 for n in ng.nodes}
    for _ in range(len(ng.nodes)):
        changed = False
        for l in ng.links:
            d = depth[l.from_node] + 1
            if d > depth[l.to_node]:
                depth[l.to_node] = d
                changed = True
        if not changed:
            break
    cols = {}
    for n in ng.nodes:
        cols.setdefault(depth[n], []).append(n)
    for d, ns in cols.items():
        y = 0.0
        for n in ns:
            n.location = (d * 190.0, y)
            sockets = len([s for s in n.inputs if s.enabled]) + len([s for s in n.outputs if s.enabled])
            y -= 46.0 if n.hide else 60.0 + 22.0 * sockets


def publish():
    """Собрать группу в открытом MyAssets.blend, пометить ассетом в каталоге MyAsset и сохранить файл."""
    assert os.path.basename(bpy.data.filepath) == ASSET_FILE, "open %s first" % ASSET_FILE
    ng = build_group()
    ng.use_fake_user = True
    ng.asset_mark()
    ng.asset_data.catalog_id = CATALOG_ID
    ng.asset_data.description = ASSET_DESCRIPTION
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
