"""
My_Gem_Cutters — катеры для камней. Модификатор на отдельном объекте без меша.
Два катера: Gap Cutter — между камнями, Stone Cutter — в центре каждого камня.

Камни берутся с объекта Stones (кривая с My_Gems_Curve) через Object Info: инстансы
с атрибутами gem_order, gem_up, gem_along, gem_r (см. tools/nodes/gn_gems_curve_build.py).
Нет gem_order — камнем считается любой инстанс объекта Stones (вложенные разворачиваются на один
уровень): порядок — по номеру, оси Z и X — из матрицы инстанса, половина длины — по его габаритам.
Stones Collection — камни из коллекции (каждый объект коллекции — камень или, как Diams, объект
с камнями-инстансами); если в коллекции есть объекты, вход Stones не используется.

Схема:
    Object Info (Original) -> Capture Instance Transform -> Instances to Points
    -> Sort Elements по gem_order. Соседи — следующий и предыдущий по кругу (Evaluate at Index).
    Пара соединена, если зазор не больше Max Gap: у открытого ряда пара «последний -> первый»
    отпадает по зазору.

    Between: каждый камень даёт две заготовки, вперёд и назад (Duplicate Elements):
        вперёд — зазор со следующим, либо конец ряда при Cutters at Ends;
        назад  — только начало ряда при Cutters at Ends (остальные зазоры посчитал сосед).
        В зазоре: P + dir * (r + gap / 2), Z — среднее gem_up двух камней, X — к соседу.
        На конце — отражение катера с другой стороны этого камня через его плоскость поперёк ряда
        (нормаль — ось X камня, gem_along), как концевые крапана My_Prongs: на изгибе катер
        стоит на той же высоте и с тем же наклоном. Соседа нет — по оси X камня.
        Плюс Gap Z Offset по Z катера.
    On Stones: катер с матрицей камня (положение, поворот, размер, у отражённых копий —
        отражение), умноженной на Stone Scale XY/Z; Stone Z Offset — по gem_up в координатах
        Stones, не зависит от размера камня.

    Всё считается в координатах объекта Stones: gem_up и gem_along — вектора в его
    пространстве, Object Info (Relative) атрибуты не поворачивает. В конце Transform Geometry
    матрицей Stones относительно объекта катеров (выход Transform у Object Info Relative).
    Коллекция: Collection Info (Relative, Separate Children) — объекты коллекции сразу в координатах
    объекта катеров, Transform в конце не нужен. Порядок соседей — порядок объектов в Collection Info.

Realize: катеры становятся мешем, отражённым переворачиваются грани.

Помощники сборки (B, ensure_interface) — из tools/nodes/gn_prongs_build.py.
Интерфейс: сокеты только добавляются, повторный запуск не сбрасывает значения
на модификаторах. Узлы пересобираются целиком.
"""

import bpy
import importlib.util
import os

GROUP_NAME = "My_Gem_Cutters"
PRONGS_PATH = os.path.expanduser("~/GitHub/BlenderJewelryAddons/tools/nodes/gn_prongs_build.py")

# (имя, тип, default, min, max, панель, subtype)
SOCKETS = [
    ("Stones", "NodeSocketObject", None, None, None, None, None),
    ("Stones Collection", "NodeSocketCollection", None, None, None, None, None),
    ("Realize", "NodeSocketBool", False, None, None, None, None),
    ("Between", "NodeSocketBool", True, None, None, "Gap Cutters", None),
    ("Gap Cutter", "NodeSocketObject", None, None, None, "Gap Cutters", None),
    ("Gap Scale XY", "NodeSocketFloat", 1.0, 0.0, None, "Gap Cutters", None),
    ("Gap Scale Z", "NodeSocketFloat", 1.0, 0.0, None, "Gap Cutters", None),
    ("Gap Z Offset", "NodeSocketFloat", 0.0, None, None, "Gap Cutters", None),
    ("Cutters at Ends", "NodeSocketBool", False, None, None, "Gap Cutters", None),
    ("Max Gap", "NodeSocketFloat", 1.0, 0.0, None, "Gap Cutters", None),
    ("On Stones", "NodeSocketBool", True, None, None, "Stone Cutters", None),
    ("Stone Cutter", "NodeSocketObject", None, None, None, "Stone Cutters", None),
    ("Stone Scale XY", "NodeSocketFloat", 1.0, 0.0, None, "Stone Cutters", None),
    ("Stone Scale Z", "NodeSocketFloat", 1.0, 0.0, None, "Stone Cutters", None),
    ("Stone Z Offset", "NodeSocketFloat", 0.0, None, None, "Stone Cutters", None),
]


def load_prongs():
    # свой экземпляр модуля: подмена SOCKETS не задевает My_Prongs
    spec = importlib.util.spec_from_file_location("gn_prongs_ref", PRONGS_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.SOCKETS = SOCKETS
    return mod


def stone_rows(b, pr, coll=False):
    """Камни с объекта Stones по порядку вдоль ряда (в его координатах) и соседи по кругу.
    coll — есть вход Stones Collection: непустая коллекция заменяет объект Stones.
    Общая часть My_Gem_Cutters и My_Gem_Channel."""
    # --- камни по порядку вдоль ряда, в координатах объекта Stones ---
    b.section("Stones in Order")
    obj = b.node("GeometryNodeObjectInfo", -400, 200, transform_space="ORIGINAL")
    b.link(b.g("Stones"), obj.inputs["Object"])
    src_geo, use_coll = obj.outputs["Geometry"], None
    if coll:
        # каждый объект коллекции — инстанс со своей матрицей, в координатах объекта катеров
        ci = b.node("GeometryNodeCollectionInfo", -400, 600, transform_space="RELATIVE")
        b.link(b.g("Stones Collection"), ci.inputs["Collection"])
        ci.inputs["Separate Children"].default_value = True
        ci.inputs["Reset Children"].default_value = False
        ci_n = b.node("GeometryNodeAttributeDomainSize", -200, 600, component="INSTANCES")
        b.link(ci.outputs["Instances"], ci_n.inputs["Geometry"])
        use_coll = b.cmp("GREATER_THAN", ci_n.outputs["Instance Count"], 0.0, -200, 400)
        src_geo = b.switch("GEOMETRY", use_coll, src_geo, ci.outputs["Instances"], -200, 200)
    order = b.named(pr.ATTR_ORDER, "FLOAT", 200, -120)
    # ряд My_Gems_Curve (есть gem_order) или любые другие инстансы
    own_n = b.node("GeometryNodeSampleIndex", 200, 520, data_type="BOOLEAN", domain="INSTANCE")
    b.link(src_geo, own_n.inputs["Geometry"])
    b.link(order.outputs["Exists"], b.enabled(own_n, "Value"))
    own = b.enabled_out(own_n, "Value")
    # чужие инстансы внутри инстанса-контейнера: развернуть на один уровень
    flat = b.node("GeometryNodeRealizeInstances", 200, 900)
    b.link(src_geo, flat.inputs["Geometry"])
    flat.inputs["Realize All"].default_value = False
    flat.inputs["Depth"].default_value = 1
    flat_n = b.node("GeometryNodeAttributeDomainSize", 400, 900, component="INSTANCES")
    b.link(flat.outputs["Geometry"], flat_n.inputs["Geometry"])
    nested = b.cmp("GREATER_THAN", flat_n.outputs["Instance Count"], 0.0, 600, 900)
    foreign = b.switch("GEOMETRY", nested, src_geo, flat.outputs["Geometry"], 800, 700)
    source = b.switch("GEOMETRY", own, foreign, src_geo, 1000, 500)

    # чужой инстанс: оси из его матрицы, половина длины — по габаритам вдоль X
    inst_xf = b.node("GeometryNodeInstanceTransform", 0, -60).outputs["Transform"]

    def axis(v, y):
        n = b.node("FunctionNodeTransformDirection", 200, y)
        n.inputs["Direction"].default_value = v
        b.link(inst_xf, n.inputs["Transform"])
        return n.outputs["Direction"]

    inst_x, inst_z = axis((1.0, 0.0, 0.0), -1500), axis((0.0, 0.0, 1.0), -1700)
    bounds = b.node("GeometryNodeInputInstanceBounds", 200, -1900)
    dims = b.node("ShaderNodeSeparateXYZ", 600, -1900)
    b.link(b.vmath("SUBTRACT", bounds.outputs["Max"], bounds.outputs["Min"], 400, -1900), dims.inputs[0])
    inst_r = b.math("MULTIPLY", b.math("MULTIPLY", dims.outputs["X"], 0.5, 800, -1900),
                    b.vmath("LENGTH", inst_x, None, 600, -1500), 1000, -1900)

    # только камни: у крапанов на том же объекте (My_Prongs в стеке) gem_* после Join = 0
    gem_r = b.named(pr.ATTR_R, "FLOAT", 200, -280).outputs["Attribute"]
    is_stone = b.boolean("AND", order.outputs["Exists"], b.cmp("GREATER_THAN", gem_r, 0.0, 400, -280), 600, -120)
    sel = b.switch("BOOLEAN", own, True, is_stone, 800, -120)

    xf = b.node("GeometryNodeCaptureAttribute", 1200, 200, domain="INSTANCE")
    for stype, name in (("MATRIX", "Transform"), ("FLOAT", "Order"), ("VECTOR", "Up"), ("VECTOR", "Along"), ("FLOAT", "R")):
        xf.capture_items.new(stype, name)
    b.link(source, xf.inputs["Geometry"])
    b.link(inst_xf, xf.inputs["Transform"])
    b.link(b.switch("FLOAT", own, b.node("GeometryNodeInputIndex", 600, -440).outputs[0], order.outputs["Attribute"],
                    800, -440), xf.inputs["Order"])
    b.link(b.switch("VECTOR", own, b.vmath("NORMALIZE", inst_z, None, 600, -1700),
                    b.named(pr.ATTR_UP, "FLOAT_VECTOR", 600, -700).outputs["Attribute"], 800, -700), xf.inputs["Up"])
    b.link(b.switch("VECTOR", own, b.vmath("NORMALIZE", inst_x, None, 800, -1500),
                    b.named(pr.ATTR_ALONG, "FLOAT_VECTOR", 600, -960).outputs["Attribute"], 1000, -960), xf.inputs["Along"])
    b.link(b.switch("FLOAT", own, inst_r, gem_r, 1000, -1220), xf.inputs["R"])

    to_pts = b.node("GeometryNodeInstancesToPoints", 1400, 200)
    b.link(xf.outputs["Geometry"], to_pts.inputs["Instances"])
    b.link(sel, to_pts.inputs["Selection"])
    sort = b.node("GeometryNodeSortElements", 1600, 200, domain="POINT")
    b.link(to_pts.outputs["Points"], sort.inputs["Geometry"])
    b.link(xf.outputs["Order"], sort.inputs["Sort Weight"])
    stones = sort.outputs["Geometry"]
    stone_xf = xf.outputs["Transform"]

    pos = b.node("GeometryNodeInputPosition", 1020, -160).outputs[0]
    up, along, rad = xf.outputs["Up"], xf.outputs["Along"], xf.outputs["R"]

    # --- соседи: следующий и предыдущий по кругу ---
    b.section("Neighbours")
    size = b.node("GeometryNodeAttributeDomainSize", 840, 200, component="POINTCLOUD")
    b.link(stones, size.inputs["Geometry"])
    count = size.outputs["Point Count"]
    idx = b.node("GeometryNodeInputIndex", 840, -60).outputs[0]
    next_i = b.math("FLOORED_MODULO", b.math("ADD", idx, 1.0, 1020, 200), count, 1200, 200)
    prev_i = b.math("FLOORED_MODULO", b.math("SUBTRACT", idx, 1.0, 1020, 20), count, 1200, 20)

    next_p = b.at_index(pos, next_i, "FLOAT_VECTOR", 1400, 200)
    next_u = b.at_index(up, next_i, "FLOAT_VECTOR", 1400, 40)
    next_r = b.at_index(rad, next_i, "FLOAT", 1400, -120)
    prev_p = b.at_index(pos, prev_i, "FLOAT_VECTOR", 1400, -280)
    prev_u = b.at_index(up, prev_i, "FLOAT_VECTOR", 1400, -440)
    prev_r = b.at_index(rad, prev_i, "FLOAT", 1400, -600)

    # два камня: пара через конец ряда — это тот же зазор, его не считать второй раз
    many = b.cmp("GREATER_THAN", count, 2.0, 1400, -780)
    not_last = b.cmp("LESS_THAN", idx, b.math("SUBTRACT", count, 1.0, 1220, -920), 1400, -920)
    not_first = b.cmp("GREATER_THAN", idx, 0.0, 1400, -1060)

    def linked(other_p, other_r, inner_ok, y):
        gap = b.math("SUBTRACT", b.vmath("DISTANCE", pos, other_p, 1620, y), rad, 1800, y)
        gap = b.math("SUBTRACT", gap, other_r, 1980, y)
        close = b.cmp("LESS_EQUAL", gap, b.g("Max Gap"), 2160, y)
        return b.boolean("AND", close, b.boolean("OR", inner_ok, many, 2160, y - 180), 2340, y)

    next_ok = linked(next_p, next_r, not_last, 200)
    prev_ok = linked(prev_p, prev_r, not_first, -240)

    # Evaluate at Index считается по индексам — зафиксировать до Duplicate
    cap = b.capture(stones, {
        "Next P": ("VECTOR", next_p), "Next Up": ("VECTOR", next_u), "Next R": ("FLOAT", next_r),
        "Next OK": ("BOOLEAN", next_ok),
        "Prev P": ("VECTOR", prev_p), "Prev Up": ("VECTOR", prev_u), "Prev R": ("FLOAT", prev_r),
        "Prev OK": ("BOOLEAN", prev_ok),
    }, 2580, 200)

    return {"stones": stones, "stone_xf": stone_xf, "cap": cap,
            "pos": pos, "up": up, "along": along, "rad": rad, "use_coll": use_coll}


def to_self_space(b, geo, x, y, use_coll=None):
    """Убрать gem_* (иначе катеры примут за камни) и перенести из координат Stones
    в координаты своего объекта (Transform у Object Info Relative).
    use_coll — камни из коллекции, уже в своих координатах: без переноса."""
    rm = b.node("GeometryNodeRemoveAttribute", x, y)
    rm.inputs["Pattern Mode"].default_value = "Wildcard"
    rm.inputs["Name"].default_value = "gem_*"
    b.link(geo, rm.inputs["Geometry"])
    rel = b.node("GeometryNodeObjectInfo", x, y - 400, transform_space="RELATIVE")
    b.link(b.g("Stones"), rel.inputs["Object"])
    tf = b.node("GeometryNodeTransform", x + 220, y)
    tf.inputs["Mode"].default_value = "Matrix"
    b.link(rm.outputs["Geometry"], tf.inputs["Geometry"])
    b.link(rel.outputs["Transform"], tf.inputs["Transform"])
    if use_coll is not None:
        return b.switch("GEOMETRY", use_coll, tf.outputs["Geometry"], rm.outputs["Geometry"], x + 440, y)
    return tf.outputs["Geometry"]


def move_after(ng, name, after):
    """Вход name — сразу после входа after (оба на верхнем уровне)."""
    items = list(ng.interface.items_tree)
    pos = next(i for i, it in enumerate(items)
               if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == after)
    item = next(it for it in items if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == name)
    if items.index(item) != pos + 1:
        ng.interface.move(item, pos + 1 if items.index(item) > pos else pos)


def build_group():
    pr = load_prongs()
    ng = bpy.data.node_groups.get(GROUP_NAME)
    if ng is None:
        ng = bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    pr.ensure_interface(ng)
    move_after(ng, "Stones Collection", "Stones")
    ng.nodes.clear()

    b = pr.B(ng, -300)

    def shape(sock_name, x, y):
        info = b.node("GeometryNodeObjectInfo", x, y, transform_space="ORIGINAL")
        info.inputs["As Instance"].default_value = False
        b.link(b.g(sock_name), info.inputs["Object"])
        return info.outputs["Geometry"]

    def gate(sock_name, geo, x, y):
        # выключено — пустая геометрия
        n = b.node("GeometryNodeSwitch", x, y, input_type="GEOMETRY")
        b.link(b.g(sock_name), n.inputs["Switch"])
        b.link(geo, n.inputs["True"])
        return n.outputs["Output"]

    r = stone_rows(b, pr, coll=True)
    stones, stone_xf, cap = r["stones"], r["stone_xf"], r["cap"]
    pos, up, along, rad = r["pos"], r["up"], r["along"], r["rad"]

    # --- между камнями: заготовки вперёд и назад ---
    b.section("Gap Sites")
    dup = b.node("GeometryNodeDuplicateElements", 2860, 200, domain="POINT")
    b.link(cap.outputs["Geometry"], dup.inputs["Geometry"])
    dup.inputs["Amount"].default_value = 2
    back = b.cmp("GREATER_THAN", dup.outputs["Duplicate Index"], 0.5, 2860, -60)

    nb_p = b.switch("VECTOR", back, cap.outputs["Next P"], cap.outputs["Prev P"], 3080, 200)
    ot_p = b.switch("VECTOR", back, cap.outputs["Prev P"], cap.outputs["Next P"], 3080, 20)
    nb_u = b.switch("VECTOR", back, cap.outputs["Next Up"], cap.outputs["Prev Up"], 3080, -160)
    nb_r = b.switch("FLOAT", back, cap.outputs["Next R"], cap.outputs["Prev R"], 3080, -340)
    ot_r = b.switch("FLOAT", back, cap.outputs["Prev R"], cap.outputs["Next R"], 3080, -520)
    ok = b.switch("BOOLEAN", back, cap.outputs["Next OK"], cap.outputs["Prev OK"], 3080, -700)
    ot_u = b.switch("VECTOR", back, cap.outputs["Prev Up"], cap.outputs["Next Up"], 3080, 580)
    ot_ok = b.switch("BOOLEAN", back, cap.outputs["Prev OK"], cap.outputs["Next OK"], 3080, 760)

    ends = b.g("Cutters at Ends")
    keep = b.switch("BOOLEAN", back,
                    b.boolean("OR", ok, ends, 3300, -700),
                    b.boolean("AND", b.boolean("NOT", ok, None, 3300, -880), ends, 3480, -880),
                    3660, -700)

    # направление: к соседу или, на конце ряда, отражение направления на соседа сзади
    to_nb = b.vmath("NORMALIZE", b.vmath("SUBTRACT", nb_p, pos, 3300, 200), None, 3480, 200)
    outside = b.vmath("DOT_PRODUCT", along, b.vmath("SUBTRACT", pos, ot_p, 3300, 20), 3480, 20)
    away = b.vmath("SCALE", along, b.math("SIGN", outside, None, 3660, 20), 3840, 20)
    to_ot = b.vmath("NORMALIZE", b.vmath("SUBTRACT", ot_p, pos, 3300, 400), None, 3480, 400)
    end_dir = b.switch("VECTOR", ot_ok, away, b.reflect(to_ot, along, 3660, 400), 4020, 400)
    dirv = b.switch("VECTOR", ok, end_dir, to_nb, 3660, 200)

    # зазор: к соседу или, на конце, тот же, что с единственным соседом
    gap_nb = b.math("SUBTRACT", b.math("SUBTRACT", b.vmath("DISTANCE", nb_p, pos, 3300, -160), rad, 3480, -160),
                    nb_r, 3660, -160)
    gap_ot = b.math("SUBTRACT", b.math("SUBTRACT", b.vmath("DISTANCE", ot_p, pos, 3300, -340), rad, 3480, -340),
                    ot_r, 3660, -340)
    gap_ot = b.math("MAXIMUM", gap_ot, 0.0, 3840, -340)  # один камень в ряду
    half = b.math("MULTIPLY", b.switch("FLOAT", ok, gap_ot, gap_nb, 4020, -160), 0.5, 4200, -160)
    site = b.vmath("ADD", pos, b.vmath("SCALE", dirv, b.math("ADD", rad, half, 4380, -160), 4560, -160), 4740, -160)

    both = b.vmath("NORMALIZE", b.vmath("ADD", up, nb_u, 4020, -520), None, 4200, -520)
    back_up = b.vmath("NORMALIZE", b.vmath("ADD", up, ot_u, 3300, 580), None, 3480, 580)
    end_up = b.switch("VECTOR", ot_ok, up, b.reflect(back_up, along, 3660, 580), 4020, 580)
    site_up = b.switch("VECTOR", ok, end_up, both, 4380, -520)
    site = b.vmath("ADD", site, b.vmath("SCALE", site_up, b.g("Gap Z Offset"), 4560, -520), 4920, -160)
    travel = b.switch("VECTOR", back, dirv, b.vmath("SCALE", dirv, -1.0, 4380, -700), 4560, -700)

    # позиция меняется ниже — зафиксировать до Set Position
    sites = b.capture(dup.outputs["Geometry"], {
        "Site": ("VECTOR", site), "Up": ("VECTOR", site_up), "T": ("VECTOR", travel), "Keep": ("BOOLEAN", keep),
    }, 5120, 200)

    # --- катеры между камнями ---
    b.section("Gap Cutters")
    cut = b.node("GeometryNodeDeleteGeometry", 5380, 200, domain="POINT")
    b.link(sites.outputs["Geometry"], cut.inputs["Geometry"])
    b.link(b.boolean("NOT", sites.outputs["Keep"], None, 5380, -60), cut.inputs["Selection"])
    place = b.node("GeometryNodeSetPosition", 5600, 200)
    b.link(cut.outputs["Geometry"], place.inputs["Geometry"])
    b.link(sites.outputs["Site"], place.inputs["Position"])

    rot = b.node("FunctionNodeAxesToRotation", 5600, -200, primary_axis="Z", secondary_axis="X")
    b.link(sites.outputs["Up"], rot.inputs["Primary Axis"])
    b.link(sites.outputs["T"], rot.inputs["Secondary Axis"])
    scale = b.node("ShaderNodeCombineXYZ", 5600, -400)
    b.link(b.g("Gap Scale XY"), scale.inputs["X"])
    b.link(b.g("Gap Scale XY"), scale.inputs["Y"])
    b.link(b.g("Gap Scale Z"), scale.inputs["Z"])

    iop = b.node("GeometryNodeInstanceOnPoints", 5840, 200)
    b.link(place.outputs["Geometry"], iop.inputs["Points"])
    b.link(shape("Gap Cutter", 5600, -600), iop.inputs["Instance"])
    b.link(rot.outputs["Rotation"], iop.inputs["Rotation"])
    b.link(scale.outputs["Vector"], iop.inputs["Scale"])
    gap_out = gate("Between", iop.outputs["Instances"], 6060, 200)

    # --- катеры в центре камня: матрица камня ---
    b.section("Stone Cutters")
    lift = b.node("FunctionNodeCombineTransform", 2860, -1400)
    b.link(b.vmath("SCALE", up, b.g("Stone Z Offset"), 2660, -1400), lift.inputs["Translation"])
    shrink = b.node("FunctionNodeCombineTransform", 2860, -1640)
    s_scale = b.node("ShaderNodeCombineXYZ", 2660, -1640)
    b.link(b.g("Stone Scale XY"), s_scale.inputs["X"])
    b.link(b.g("Stone Scale XY"), s_scale.inputs["Y"])
    b.link(b.g("Stone Scale Z"), s_scale.inputs["Z"])
    b.link(s_scale.outputs["Vector"], shrink.inputs["Scale"])
    m1 = b.node("FunctionNodeMatrixMultiply", 3080, -1400)
    b.link(lift.outputs["Transform"], m1.inputs[0])
    b.link(stone_xf, m1.inputs[1])
    m2 = b.node("FunctionNodeMatrixMultiply", 3300, -1400)
    b.link(m1.outputs[0], m2.inputs[0])
    b.link(shrink.outputs["Transform"], m2.inputs[1])

    iop2 = b.node("GeometryNodeInstanceOnPoints", 3080, -1100)
    b.link(stones, iop2.inputs["Points"])
    b.link(shape("Stone Cutter", 2860, -1100), iop2.inputs["Instance"])
    set_xf = b.node("GeometryNodeSetInstanceTransform", 3520, -1100)
    b.link(iop2.outputs["Instances"], set_xf.inputs["Instances"])
    b.link(m2.outputs[0], set_xf.inputs["Transform"])
    stone_out = gate("On Stones", set_xf.outputs["Instances"], 6060, -1100)

    # --- выход: в координаты объекта катеров ---
    b.section("To Self Space")
    join = b.node("GeometryNodeJoinGeometry", 6300, 200)
    b.link(gap_out, join.inputs["Geometry"])
    b.link(stone_out, join.inputs["Geometry"])

    b.frame = None
    done = b.realize(to_self_space(b, join.outputs["Geometry"], 6500, 200, r["use_coll"]), 6940, 200)
    gout = b.node("NodeGroupOutput", 8140, 200)
    b.link(done, gout.inputs["Geometry"])

    print("Node group '%s' rebuilt: %d nodes" % (GROUP_NAME, len(ng.nodes)))
    return ng


def setup(stones=None, gap_cutter=None, stone_cutter=None, name=None, collection=None):
    """Объект без меша с модификатором, в коллекции объекта Stones (или рядом с коллекцией камней:
    в её родителе — иначе катеры сами попадут в коллекцию камней). Значения входов не сбрасывает."""
    ng = build_group()
    src = bpy.data.objects[stones] if stones else None
    coll = bpy.data.collections[collection] if collection else None
    name = name or "%s Cutters" % (stones or collection)
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        if src:
            home = src.users_collection[0]
        else:
            home = next((c for c in bpy.data.collections if coll.name in c.children), bpy.context.scene.collection)
        home.objects.link(ob)
    md = ob.modifiers.get(GROUP_NAME) or ob.modifiers.new(GROUP_NAME, "NODES")
    md.node_group = ng
    ids = {it.name: it.identifier for it in ng.interface.items_tree
           if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    if src:
        getattr(md.properties.inputs, ids["Stones"]).value = src
    if coll:
        getattr(md.properties.inputs, ids["Stones Collection"]).value = coll
    for sock, obj in (("Gap Cutter", gap_cutter), ("Stone Cutter", stone_cutter)):
        if obj:
            getattr(md.properties.inputs, ids[sock]).value = bpy.data.objects[obj]
    ob.update_tag()
    print("Cutters object '%s' set up on '%s'" % (ob.name, stones or collection))
    return ob


def main():
    build_group()


if __name__ == "__main__":
    main()
