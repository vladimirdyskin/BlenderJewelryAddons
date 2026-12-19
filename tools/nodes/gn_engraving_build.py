"""
My_Engraving — гравировка линиями: V-канавки по кривым на поверхности объекта.

Модификатор на самой поверхности, ПЕРЕД Boolean с посадками камней: канавка, зашедшая под камень,
срезается посадкой. Отдельный объект-резак, читающий поверхность, дал бы цикл зависимостей
(поверхность -> Boolean -> резак -> поверхность), поэтому вырез делает сама группа.

Схема:
    Curves — объект с кривыми (Bezier), высота рисования не важна. Точки проецируются на поверхность:
    Project Down — лучом вниз по Z объекта (рисовать в виде сверху), выкл. — в ближайшую точку.
    Auto — стебли от камней коллекции Stones к объекту Center: от ближней к центру вершины камня
    вдоль его длинной оси к овалу Center; Gap — отступ от габаритов камня и Center. Center из Stones исключается.
    Канавка: треугольник Width x Depth, верх сечения по сглаженной нормали поверхности,
    сходит на нет на Taper Start / Taper End (мм от концов). Radius точки кривой (Alt+S) — множитель
    ширины и глубины. Каждая линия — отдельный операнд Manifold: пересекаться линиям можно.
    Поверхность должна быть замкнутой (Solidify); на незамкнутой Manifold даёт пустоту — тогда Exact.
    Рельеф My_Relief_Texture под канавками не мешает: точка и нормаль берутся с гладкой поверхности
    (атрибуты relief_off, relief_n), резак выше на высоту рельефа.
    Auto Smooth — вся поверхность гладкая, рёбра круче Smooth Angle острые (рельеф остаётся гладким).
    На посадки от Boolean ниже по стеку не действует: там нужен свой Smooth by Angle.
    Грани канавок — атрибут "engraved" (FACE, bool): маска для материала и текстур.

Помощники сборки и интерфейса — gn_stone_setting_build.py (сокеты только добавляются, узлы пересобираются).
Запуск: exec(open(путь).read(), ns); ns["main"]().
    setup(ob, curves=None, before=None) — модификатор на объект, before — имя модификатора, перед которым встать.
    publish() — ассет в каталог MyAsset (на MyAssets.blend, файл сохраняет вызывающий).
"""

import importlib.util
import os

import bpy

REPO = os.path.expanduser("~/GitHub/BlenderJewelryAddons")
STONE_PATH = os.path.join(REPO, "tools", "nodes", "gn_stone_setting_build.py")

GROUP_NAME = "My_Engraving"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset
ATTR = "engraved"
RELIEF_OFF, RELIEF_N = "relief_off", "relief_n"         # пишет My_Relief_Texture
STEP = 0.08         # шаг точек вдоль линии, мм
CLEAR = 0.15        # насколько резак выступает над поверхностью, мм
MIN_SCALE = 0.03    # масштаб сечения на острие (0 дал бы вырожденные грани)
AUTO_POINTS = 48    # точек на автоматический стебель

# (имя, тип, default, min, max, панель, subtype)
SOCKETS = [
    ("Curves", "NodeSocketObject", None, None, None, None, None),
    ("Width", "NodeSocketFloat", 0.4, 0.01, None, None, None),
    ("Depth", "NodeSocketFloat", 0.2, 0.01, None, None, None),
    ("Taper Start", "NodeSocketFloat", 1.0, 0.0, None, None, None),
    ("Taper End", "NodeSocketFloat", 1.5, 0.0, None, None, None),
    ("Project Down", "NodeSocketBool", True, None, None, None, None),
    ("Auto Smooth", "NodeSocketBool", True, None, None, None, None),
    ("Smooth Angle", "NodeSocketFloat", 0.3491, 0.0, 3.1416, None, "ANGLE"),
    ("Stones", "NodeSocketCollection", None, None, None, "Auto", None),
    ("Center", "NodeSocketObject", None, None, None, "Auto", None),
    ("Gap", "NodeSocketFloat", 0.4, None, None, "Auto", None),
    ("Bend", "NodeSocketFloat", 0.4, 0.0, 1.5, "Auto", None),
    ("Swirl", "NodeSocketFloat", 0.6, None, None, "Auto", "ANGLE"),
]

_SS = []


def stone_builder():
    """Модуль gn_stone_setting_build.py: begin, join, boolean, object_info, has_instances, finish."""
    if not _SS:
        spec = importlib.util.spec_from_file_location("gn_stone_setting_ref", STONE_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _SS.append(mod)
    return _SS[0]


def transform(b, vec, matrix, kind, x, y):
    """kind: Point / Direction — вектор через матрицу."""
    n = b.node("FunctionNodeTransformPoint" if kind == "Point" else "FunctionNodeTransformDirection", x, y)
    b.link(vec, n.inputs[0])
    b.link(matrix, n.inputs["Transform"])
    return n.outputs[0]


def combine(b, x_, y_, z_, x, y):
    n = b.node("ShaderNodeCombineXYZ", x, y)
    for s, v in zip(n.inputs, (x_, y_, z_)):
        b._set(s, v)
    return n.outputs[0]


def separate(b, v, x, y):
    n = b.node("ShaderNodeSeparateXYZ", x, y)
    b.link(v, n.inputs[0])
    return n.outputs


def build_auto(b, ss, gi, x, y):
    """Кривые-стебли от камней к центру, в координатах объекта."""
    b.section("Auto stems")
    coll = b.node("GeometryNodeCollectionInfo", x, y, transform_space="RELATIVE")
    b.link(gi("Auto", "Stones"), coll.inputs["Collection"])
    coll.inputs["Separate Children"].default_value = True
    coll.inputs["Reset Children"].default_value = False
    cen = ss.object_info(b, gi("Auto", "Center"), "RELATIVE", x, y - 300, instance=False)
    c_mat, c_pos = cen.outputs["Transform"], cen.outputs["Location"]
    # габариты Center в его собственных координатах
    orig = ss.object_info(b, gi("Auto", "Center"), "ORIGINAL", x, y - 600, instance=False)
    real = b.node("GeometryNodeRealizeInstances", x + 200, y - 600)
    b.link(orig.outputs["Geometry"], real.inputs["Geometry"])
    box = b.node("GeometryNodeBoundBox", x + 400, y - 600)
    b.link(real.outputs[0], box.inputs["Geometry"])
    c_half = b.vmath("SCALE", b.vmath("SUBTRACT", box.outputs["Max"], box.outputs["Min"], x + 600, y - 600),
                     0.5, x + 800, y - 600)

    # камень: матрица, длинная ось, вершина ближе к центру
    mat = b.node("GeometryNodeInstanceTransform", x, y - 900).outputs["Transform"]
    bnd = b.node("GeometryNodeInputInstanceBounds", x, y - 1050)
    hi = separate(b, bnd.outputs["Max"], x + 200, y - 1050)
    along_y = b.cmp("GREATER_EQUAL", hi[1], hi[0], x + 400, y - 1050)
    tip = b.switch("VECTOR", along_y, combine(b, hi[0], 0.0, 0.0, x + 400, y - 1200),
                   combine(b, 0.0, hi[1], 0.0, x + 400, y - 1350), x + 600, y - 1050)
    axis = transform(b, tip, mat, "Direction", x + 800, y - 1050)
    pos = b.node("GeometryNodeInputPosition", x, y - 1500).outputs[0]
    to_c = b.vmath("SUBTRACT", c_pos, pos, x + 800, y - 1300)
    near = b.math("SIGN", b.math("ADD", b.vmath("DOT_PRODUCT", axis, to_c, x + 1000, y - 1300), 1e-5,
                                 x + 1200, y - 1300), None, x + 1400, y - 1300)
    axis = b.vmath("SCALE", axis, near, x + 1600, y - 1050)
    reach = b.math("ADD", b.vmath("LENGTH", axis, None, x + 1600, y - 1200), gi("Auto", "Gap"), x + 1800, y - 1200)
    axis = b.vmath("NORMALIZE", axis, None, x + 1800, y - 1050)
    p0 = b.vmath("ADD", pos, b.vmath("SCALE", axis, reach, x + 2000, y - 1050), x + 2200, y - 1050)
    is_center = b.cmp("LESS_THAN", b.vmath("LENGTH", to_c, None, x + 1000, y - 1500), 1e-3, x + 1200, y - 1500)

    # точка на овале Center + Gap, в его плоскости XY; у края — касательная, повёрнутая на Swirl
    inv = b.node("FunctionNodeInvertMatrix", x + 1000, y - 300)
    b.link(c_mat, inv.inputs[0])
    loc = separate(b, transform(b, p0, inv.outputs[0], "Point", x + 2000, y - 300), x + 2200, y - 300)
    d = b.vmath("NORMALIZE", combine(b, loc[0], loc[1], 0.0, x + 2400, y - 300), None, x + 2600, y - 300)
    rho = b.math("DIVIDE", 1.0, b.vmath("LENGTH", b.vmath("DIVIDE", d, c_half, x + 2800, y - 450), None,
                                        x + 3000, y - 450), x + 3200, y - 450)
    edge = b.vmath("SCALE", d, b.math("ADD", rho, gi("Auto", "Gap"), x + 3400, y - 450), x + 3600, y - 300)
    rot = b.node("ShaderNodeVectorRotate", x + 2800, y - 650, rotation_type="Z_AXIS")
    b.link(d, rot.inputs["Vector"])
    b.link(gi("Auto", "Swirl"), rot.inputs["Angle"])
    p3 = transform(b, edge, c_mat, "Point", x + 3800, y - 300)
    out_dir = transform(b, rot.outputs[0], c_mat, "Direction", x + 3000, y - 650)
    arm = b.math("MULTIPLY", b.vmath("DISTANCE", p0, p3, x + 4000, y - 450), gi("Auto", "Bend"), x + 4200, y - 450)
    p1 = b.vmath("ADD", p0, b.vmath("SCALE", axis, arm,
                                    x + 4400, y - 650), x + 4600, y - 650)
    p2 = b.vmath("ADD", p3, b.vmath("SCALE", out_dir, arm, x + 4400, y - 800), x + 4600, y - 800)

    # по линии на камень, точки — по формуле кубической Безье
    i2p = b.node("GeometryNodeInstancesToPoints", x + 4800, y)
    cap = b.node("GeometryNodeCaptureAttribute", x + 4600, y, domain="INSTANCE")
    for name in ("P0", "P1", "P2", "P3"):
        cap.capture_items.new("VECTOR", name)
    cap.capture_items.new("BOOLEAN", "Skip")
    b.link(coll.outputs["Instances"], cap.inputs["Geometry"])
    for name, v in (("P0", p0), ("P1", p1), ("P2", p2), ("P3", p3), ("Skip", is_center)):
        b.link(v, cap.inputs[name])
    b.link(cap.outputs["Geometry"], i2p.inputs["Instances"])
    b.link(b.boolean("NOT", cap.outputs["Skip"], None, x + 4800, y - 200), i2p.inputs["Selection"])
    line = b.node("GeometryNodeCurvePrimitiveLine", x + 4800, y + 250)
    rs = b.node("GeometryNodeResampleCurve", x + 5000, y + 250)
    b.link(line.outputs[0], rs.inputs["Curve"])
    rs.inputs["Count"].default_value = AUTO_POINTS
    inst = b.node("GeometryNodeInstanceOnPoints", x + 5200, y)
    b.link(i2p.outputs["Points"], inst.inputs["Points"])
    b.link(rs.outputs["Curve"], inst.inputs["Instance"])
    rl = b.node("GeometryNodeRealizeInstances", x + 5400, y)
    b.link(inst.outputs["Instances"], rl.inputs["Geometry"])
    t = b.node("GeometryNodeSplineParameter", x + 5000, y - 300).outputs["Factor"]
    lerp = lambda a, c, yy, xx: _mix(b, t, a, c, xx, yy)
    q0 = lerp(cap.outputs["P0"], cap.outputs["P1"], y - 300, x + 5200)
    q1 = lerp(cap.outputs["P1"], cap.outputs["P2"], y - 500, x + 5200)
    q2 = lerp(cap.outputs["P2"], cap.outputs["P3"], y - 700, x + 5200)
    bez = lerp(lerp(q0, q1, y - 300, x + 5400), lerp(q1, q2, y - 500, x + 5400), y - 300, x + 5600)
    sp = b.node("GeometryNodeSetPosition", x + 5800, y)
    b.link(rl.outputs[0], sp.inputs["Geometry"])
    b.link(bez, sp.inputs["Position"])
    # без атрибута radius узел Radius на кривых отдаёт не 1
    rad = b.node("GeometryNodeSetCurveRadius", x + 6000, y)
    b.link(sp.outputs["Geometry"], rad.inputs["Curve"])
    rad.inputs["Radius"].default_value = 1.0
    return rad.outputs["Curve"]


def _mix(b, t, a, c, x, y):
    n = b.node("ShaderNodeMix", x, y, data_type="VECTOR")
    b.link(t, b.enabled(n, "Factor"))
    b.link(a, b.enabled(n, "A"))
    b.link(c, b.enabled(n, "B"))
    return b.enabled_out(n, "Result")


def build_group():
    ss = stone_builder()
    ss.SOCKETS[GROUP_NAME] = SOCKETS
    ng, b, gi = ss.begin(GROUP_NAME)
    surf = b.g("Geometry")

    auto = build_auto(b, ss, gi, 0, -1200)

    # --- линии: нарисованные + автоматические, ровный шаг ---
    b.section("Lines")
    x = 6200
    drawn = ss.object_info(b, gi(None, "Curves"), "RELATIVE", x, 200, instance=False)
    res = b.node("GeometryNodeSetSplineResolution", x + 200, 200)
    b.link(drawn.outputs["Geometry"], res.inputs["Curve"])
    res.inputs["Resolution"].default_value = 32
    lines = ss.join(b, [res.outputs["Curve"], auto], x + 400, 0)
    rs = b.node("GeometryNodeResampleCurve", x + 600, 0)
    b.link(lines, rs.inputs["Curve"])
    rs.inputs["Mode"].default_value = "Length"
    rs.inputs["Length"].default_value = STEP

    # --- проекция на поверхность ---
    b.section("Project")
    x = 7200
    pos = b.node("GeometryNodeInputPosition", x, -200).outputs[0]
    nrm = b.node("GeometryNodeInputNormal", x, -700).outputs[0]
    box = b.node("GeometryNodeBoundBox", x, -400)
    b.link(surf, box.inputs["Geometry"])
    top = b.math("ADD", separate(b, box.outputs["Max"], x + 200, -400)[2], 1.0, x + 400, -400)
    p = separate(b, pos, x + 200, -200)
    ray = b.node("GeometryNodeRaycast", x + 800, -200, data_type="FLOAT_VECTOR")
    b.link(surf, ray.inputs["Target Geometry"])
    b.link(nrm, b.enabled(ray, "Attribute"))
    b.link(combine(b, p[0], p[1], top, x + 600, -200), ray.inputs["Source Position"])
    ray.inputs["Ray Direction"].default_value = (0, 0, -1)
    ray.inputs["Ray Length"].default_value = 1000.0
    prox = b.node("GeometryNodeProximity", x + 800, -600, target_element="FACES")
    b.link(surf, prox.inputs[0])
    near = b.node("GeometryNodeSampleNearestSurface", x + 800, -850, data_type="FLOAT_VECTOR")
    b.link(surf, near.inputs["Mesh"])
    b.link(nrm, b.enabled(near, "Value"))
    down = gi(None, "Project Down")
    hit = b.switch("BOOLEAN", down, True, ray.outputs["Is Hit"], x + 1100, 0)
    h_pos = b.switch("VECTOR", down, prox.outputs["Position"], ray.outputs["Hit Position"], x + 1100, -200)
    h_nrm = b.switch("VECTOR", down, b.enabled_out(near, "Value"), b.enabled_out(ray, "Attribute"), x + 1100, -400)

    def sample(name, y):
        """Атрибут поверхности в точке попадания; нет атрибута — 0."""
        v = b.named(name, "FLOAT_VECTOR", x + 600, y).outputs["Attribute"]
        r = b.node("GeometryNodeRaycast", x + 800, y, data_type="FLOAT_VECTOR")
        b.link(surf, r.inputs["Target Geometry"])
        b.link(v, b.enabled(r, "Attribute"))
        b.link(ray.inputs["Source Position"].links[0].from_socket, r.inputs["Source Position"])
        r.inputs["Ray Direction"].default_value = (0, 0, -1)
        r.inputs["Ray Length"].default_value = 1000.0
        n = b.node("GeometryNodeSampleNearestSurface", x + 800, y - 300, data_type="FLOAT_VECTOR")
        b.link(surf, n.inputs["Mesh"])
        b.link(v, b.enabled(n, "Value"))
        return b.switch("VECTOR", down, b.enabled_out(n, "Value"), b.enabled_out(r, "Attribute"), x + 1100, y)

    h_pos = b.vmath("ADD", h_pos, sample(RELIEF_OFF, -1200), x + 1300, -1200)
    r_n = sample(RELIEF_N, -1800)
    h_nrm = b.switch("VECTOR", b.cmp("GREATER_THAN", b.vmath("LENGTH", r_n, None, x + 1300, -1800), 0.25,
                                     x + 1300, -1950), h_nrm, r_n, x + 1300, -1600)
    cap = b.capture(rs.outputs["Curve"], {"Hit": ("BOOLEAN", hit), "P": ("VECTOR", h_pos), "N": ("VECTOR", h_nrm)},
                    x + 1300, 0)
    miss = b.node("GeometryNodeDeleteGeometry", x + 1500, 0, domain="POINT")
    b.link(cap.outputs["Geometry"], miss.inputs["Geometry"])
    b.link(b.boolean("NOT", cap.outputs["Hit"], None, x + 1300, -300), miss.inputs["Selection"])
    sp = b.node("GeometryNodeSetPosition", x + 1700, 0)
    b.link(miss.outputs["Geometry"], sp.inputs["Geometry"])
    b.link(cap.outputs["P"], sp.inputs["Position"])
    cn = b.node("GeometryNodeSetCurveNormal", x + 1900, 0)
    b.link(sp.outputs["Geometry"], cn.inputs["Curve"])
    cn.inputs["Mode"].default_value = "Free"
    b.link(cap.outputs["N"], cn.inputs["Normal"])

    # --- V-резак ---
    b.section("V cutter")
    x = 9400
    par = b.node("GeometryNodeSplineParameter", x, -300).outputs["Length"]
    total = b.node("GeometryNodeSplineLength", x, -450).outputs["Length"]

    def ramp(dist, taper, y):
        # 0 на острие -> 1 на длине taper, выпукло (корень): острие полнее прямого клина
        k = b.math("DIVIDE", dist, b.math("MAXIMUM", taper, 1e-4, x + 200, y), x + 400, y)
        return b.math("SQRT", b.math("MINIMUM", b.math("MAXIMUM", k, 0.0, x + 600, y), 1.0, x + 800, y), None,
                      x + 1000, y)

    k = b.math("MULTIPLY", ramp(par, gi(None, "Taper Start"), -300),
               ramp(b.math("SUBTRACT", total, par, x + 200, -600), gi(None, "Taper End"), -480), x + 1200, -300)
    k = b.math("MULTIPLY", k, b.node("GeometryNodeInputRadius", x + 1200, -500).outputs[0], x + 1400, -300)
    k = b.math("MAXIMUM", k, MIN_SCALE, x + 1600, -300)
    # сечение: X профиля — по нормали поверхности
    width, depth = gi(None, "Width"), gi(None, "Depth")
    rise = b.node("GeometryNodeAttributeStatistic", x - 200, -1200, data_type="FLOAT", domain="POINT")
    b.link(surf, rise.inputs["Geometry"])
    b.link(b.vmath("LENGTH", b.named(RELIEF_OFF, "FLOAT_VECTOR", x - 600, -1200).outputs["Attribute"], None,
                   x - 400, -1200), b.enabled(rise, "Attribute"))
    clear = b.math("ADD", CLEAR, b.enabled_out(rise, "Max"), x, -1100)
    half = b.math("MULTIPLY", b.math("MULTIPLY", width, 0.5, x, -800),
                  b.math("ADD", 1.0, b.math("DIVIDE", clear, depth, x, -950), x + 200, -950), x + 400, -800)
    tri = b.node("GeometryNodeCurvePrimitiveCircle", x + 600, -700)
    tri.inputs["Resolution"].default_value = 3
    sw = b.node("GeometryNodeIndexSwitch", x + 800, -850, data_type="VECTOR")
    sw.index_switch_items.new()
    b.link(b.node("GeometryNodeInputIndex", x + 600, -850).outputs[0], sw.inputs["Index"])
    b.link(combine(b, b.math("MULTIPLY", depth, -1.0, x + 400, -1000), 0.0, 0.0, x + 600, -1000), sw.inputs["0"])
    b.link(combine(b, clear, half, 0.0, x + 600, -1150), sw.inputs["2"])
    b.link(combine(b, clear, b.math("MULTIPLY", half, -1.0, x + 400, -1300), 0.0, x + 600, -1300), sw.inputs["1"])
    prof = b.node("GeometryNodeSetPosition", x + 1000, -700)
    b.link(tri.outputs[0], prof.inputs["Geometry"])
    b.link(sw.outputs[0], prof.inputs["Position"])
    c2m = b.node("GeometryNodeCurveToMesh", x + 1800, 0)
    b.link(cn.outputs["Curve"], c2m.inputs["Curve"])
    b.link(prof.outputs["Geometry"], c2m.inputs["Profile Curve"])
    b.link(k, c2m.inputs["Scale"])
    c2m.inputs["Fill Caps"].default_value = True
    mark = b.node("GeometryNodeStoreNamedAttribute", x + 2000, 0, data_type="BOOLEAN", domain="FACE")
    b.link(c2m.outputs["Mesh"], mark.inputs["Geometry"])
    mark.inputs["Name"].default_value = ATTR
    b.enabled(mark, "Value").default_value = True
    split = b.node("GeometryNodeSplitToInstances", x + 2200, 0, domain="FACE")
    b.link(mark.outputs["Geometry"], split.inputs["Geometry"])
    b.link(b.node("GeometryNodeInputMeshIsland", x + 2000, -200).outputs["Island Index"], split.inputs["Group ID"])
    cutters = split.outputs["Instances"]

    # --- вырез ---
    b.section("Cut")
    x = 12000
    fast = ss.boolean(b, "DIFFERENCE", surf, [cutters], x, 0)
    exact = b.node("GeometryNodeMeshBoolean", x, -300, operation="DIFFERENCE", solver="EXACT")
    b.link(surf, exact.inputs["Mesh 1"])
    b.link(cutters, exact.inputs["Mesh 2"])
    exact.inputs["Self Intersection"].default_value = True
    size = b.node("GeometryNodeAttributeDomainSize", x + 200, -150, component="MESH")
    b.link(fast, size.inputs["Geometry"])
    cut = b.switch("GEOMETRY", b.cmp("GREATER_THAN", size.outputs["Face Count"], 0.5, x + 400, -150),
                   exact.outputs["Mesh"], fast, x + 600, 0)
    # грани гладкие (Auto Smooth выкл. — только стенки канавок), рёбра круче Smooth Angle острые
    smf = b.node("GeometryNodeSetShadeSmooth", x + 800, 0, domain="FACE")
    b.link(cut, smf.inputs["Mesh"])
    b.link(b.boolean("OR", b.named(ATTR, "BOOLEAN", x + 400, -300).outputs["Attribute"], gi(None, "Auto Smooth"),
                     x + 600, -300), smf.inputs["Selection"])
    sme = b.node("GeometryNodeSetShadeSmooth", x + 1400, 0, domain="EDGE")
    b.link(smf.outputs["Mesh"], sme.inputs["Mesh"])
    # на рельефе острые только рёбра канавки: крутые места самого рельефа остаются гладкими
    steep = b.cmp("GREATER_THAN", b.node("GeometryNodeInputMeshEdgeAngle", x + 600, -450).outputs["Unsigned Angle"],
                  gi(None, "Smooth Angle"), x + 800, -450)
    plain = b.cmp("LESS_THAN", b.vmath("LENGTH", b.named(RELIEF_OFF, "FLOAT_VECTOR", x + 200, -1000).outputs["Attribute"],
                                       None, x + 400, -1000), 1e-6, x + 600, -1000)
    # доля граней канавки у ребра: 1 — внутри канавки, между 0 и 1 — её край. Край острый при любом угле:
    # одно гладкое ребро у крутого места рельефа даёт клин тени через всю стенку
    # (число — на домене FACE: сам bool переходит на рёбра как «хоть одна грань»)
    on_face = b.node("GeometryNodeFieldOnDomain", x + 400, -800, data_type="FLOAT", domain="FACE")
    b.link(b.named(ATTR, "FLOAT", x + 200, -800).outputs["Attribute"], on_face.inputs[0])
    share = on_face.outputs[0]
    inner = b.cmp("GREATER_THAN", share, 0.99, x + 600, -700)
    rim = b.boolean("AND", b.cmp("GREATER_THAN", share, 0.01, x + 600, -850),
                    b.boolean("NOT", inner, None, x + 800, -850), x + 1000, -850)
    by_angle = b.boolean("AND", steep, b.boolean("OR", inner, plain, x + 800, -700), x + 1000, -450)
    b.link(b.boolean("OR", by_angle, rim, x + 1200, -450), sme.inputs["Selection"])
    sme.inputs["Shade Smooth"].default_value = False
    out = b.switch("GEOMETRY", ss.has_instances(b, cutters, x + 800, -600), surf, sme.outputs["Mesh"], x + 1600, 0)
    return ss.finish(b, ng, out, x + 1800)


def setup(ob, curves=None, before=None):
    """Модификатор My_Engraving на объект (уже есть — тот же)."""
    ng = bpy.data.node_groups.get(GROUP_NAME) or build_group()
    ob = bpy.data.objects[ob] if isinstance(ob, str) else ob
    md = next((m for m in ob.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        ob.modifiers.new(GROUP_NAME, "NODES").node_group = ng
        if before:
            ob.modifiers.move(len(ob.modifiers) - 1, ob.modifiers.find(before))
        md = ob.modifiers[GROUP_NAME]
    if curves is not None:
        keys = stone_builder().mods()[1].socket_keys(ng)
        curves = bpy.data.objects[curves] if isinstance(curves, str) else curves
        getattr(md.properties.inputs, keys[(None, "Curves")]).value = curves
    ob.update_tag()
    print("Engraving set up on '%s'" % ob.name)
    return md


def publish():
    """Группа — ассетом в каталог MyAsset (запуск на MyAssets.blend; файл сохраняет вызывающий)."""
    ng = build_group()
    ng.use_fake_user = True
    ng.asset_mark()
    ng.asset_data.catalog_id = CATALOG_ID
    return ng


def main():
    build_group()


if __name__ == "__main__":
    main()
