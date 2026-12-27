"""
My_Checker_Ring — кольцо с камнями по всему кругу: центральный ряд и два боковых в шахматном порядке.

Ось кольца по Y, центр в origin. Модификатор на объекте без меша, всё строится из параметров.
Count — одно число на все три ряда: центральный камень i стоит на угле i * 360 / Count, боковые —
на полшага дальше. Поэтому шахматный порядок точен по всему кругу при любом размере и количестве.

Сечение (y — ширина, r — радиус), Ri = Inner Diameter / 2, Ro = Ri + Thickness:
    борт высотой Edge Height, скос до площадки Top Width, внутри выборка (трапеция).
    Боковые камни лежат на скосе, наклон берётся из сечения.
Ячейки (катеры): центральная — шестиугольник остриями вбок, боковая — «домик» остриём к центру, соты.
    Полуширина ячейки в каждой вершине = r * tan(180 / Count) - Wall / 2, поэтому стенка между
    соседями равна Wall при любом Count и диаметре; между рядами — тоже Wall: крыша «домика»
    идёт по радиусу, параллельно стенке центральной ячейки.
Посадка (Seats): конус по павильону камня (PAVILION от диаметра) + отверстие Hole до выборки (0 — без него).
Крапана: 4 на камень, заходят на камень на Prong Overlap.
Порядок: шинка - (ячейки, посадки) + крапана, решатель Manifold, каждый катер — отдельный операнд.
Камни — инстансы Stone Object (диаметр 1, ось Z вверх), размер в мм; атрибут gem_r.

Помощник B — из gn_prongs_build.py. Сокеты только добавляются, узлы пересобираются целиком.
Запуск: exec(open(путь).read(), ns); ns["setup"](stone="Round", material="...").
"""

import importlib.util
import math
import os

import bpy

REPO = os.path.expanduser("~/GitHub/BlenderJewelryAddons")
PRONGS_PATH = os.path.join(REPO, "tools", "nodes", "gn_prongs_build.py")

GROUP_NAME = "My_Checker_Ring"
RES = 360            # сегментов шинки по окружности
PAVILION = 0.514     # глубина калетты от диаметра (замер камня Round)
GIRDLE = 0.084       # низ рундиста от диаметра (там же)
CLEAR = 0.03         # зазор посадки вокруг камня, мм
SMOOTH_ANGLE = math.radians(30)

F, D, A = "NodeSocketFloat", "DISTANCE", "ANGLE"
BOOL = "NodeSocketBool"
# (имя, тип, default, min, max, панель, subtype)
SOCKETS = [
    ("Inner Diameter", F, 17.5, 5.0, 60.0, "Ring", D),
    ("Thickness", F, 2.18, 0.3, 10.0, "Ring", D),
    ("Width", F, 4.28, 0.5, 30.0, "Ring", D),
    ("Top Width", F, 2.3, 0.1, 30.0, "Ring", D),
    ("Edge Height", F, 0.47, 0.05, 10.0, "Ring", D),
    ("Rounding", F, 0.2, 0.0, 5.0, "Ring", D),
    ("Cavity", BOOL, True, None, None, "Cavity", None),
    ("Cavity Depth", F, 1.16, 0.0, 10.0, "Cavity", D),
    ("Cavity Min Wall", F, 0.6, 0.0, 10.0, "Cavity", D),
    ("Side Wall", F, 0.87, 0.1, 10.0, "Cavity", D),
    ("Cavity Top Width", F, 1.6, 0.05, 30.0, "Cavity", D),
    ("Count", "NodeSocketInt", 24, 6, 200, "Stones", None),
    ("Center Size", F, 2.0, 0.3, 20.0, "Stones", D),
    ("Side Size", F, 1.6, 0.3, 20.0, "Stones", D),
    ("Center Height", F, -0.05, -5.0, 5.0, "Stones", D),
    ("Side Height", F, -0.05, -5.0, 5.0, "Stones", D),
    ("Side Shift", F, 0.0, -5.0, 5.0, "Stones", D),
    ("Stone Object", "NodeSocketObject", None, None, None, "Stones", None),
    ("Show Stones", BOOL, True, None, None, "Stones", None),
    ("Cutters", BOOL, True, None, None, "Cutters", None),
    ("Wall", F, 0.25, 0.02, 5.0, "Cutters", D),
    ("Pocket Depth", F, 0.25, 0.0, 5.0, "Cutters", D),
    ("Center Cell Width", F, 2.2, 0.2, 30.0, "Cutters", D),
    ("Cell Point", F, 0.5, 0.0, 5.0, "Cutters", D),
    ("Rim", F, 0.12, 0.0, 5.0, "Cutters", D),
    ("Seats", BOOL, True, None, None, "Cutters", None),
    ("Center Hole", F, 0.9, 0.0, 10.0, "Cutters", D),
    ("Side Hole", F, 0.7, 0.0, 10.0, "Cutters", D),
    ("Prongs", BOOL, True, None, None, "Prongs", None),
    ("Prong Diameter", F, 0.48, 0.05, 5.0, "Prongs", D),
    ("Prong Overlap", F, 0.07, -1.0, 2.0, "Prongs", D),
    ("Center Prong Height", F, 0.37, 0.0, 5.0, "Prongs", D),
    ("Side Prong Height", F, 0.29, 0.0, 5.0, "Prongs", D),
    ("Center Prong Angle", F, math.radians(28), 0.0, math.radians(90), "Prongs", A),
    ("Side Prong Angle", F, math.radians(34), 0.0, math.radians(90), "Prongs", A),
    ("Material", "NodeSocketMaterial", None, None, None, None, None),
]


def load_prongs():
    spec = importlib.util.spec_from_file_location("gn_prongs_ref", PRONGS_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.SOCKETS = SOCKETS
    return mod


class E:
    """Число-сокет с обычной арифметикой: каждая операция — узел Math."""
    b = None

    def __init__(self, s):
        self.s = s.s if isinstance(s, E) else s

    @classmethod
    def op(cls, name, *args):
        n = cls.b.node("ShaderNodeMath", 0, 0, operation=name)
        for i, a in enumerate(args):
            cls.b._set(n.inputs[i], raw(a))
        return E(n.outputs[0])

    def __add__(self, o): return E.op("ADD", self, o)
    def __radd__(self, o): return E.op("ADD", o, self)
    def __sub__(self, o): return E.op("SUBTRACT", self, o)
    def __rsub__(self, o): return E.op("SUBTRACT", o, self)
    def __mul__(self, o): return E.op("MULTIPLY", self, o)
    def __rmul__(self, o): return E.op("MULTIPLY", o, self)
    def __truediv__(self, o): return E.op("DIVIDE", self, o)
    def __rtruediv__(self, o): return E.op("DIVIDE", o, self)
    def __neg__(self): return E.op("MULTIPLY", self, -1.0)
    def __lt__(self, o): return E.op("LESS_THAN", self, o)
    def __gt__(self, o): return E.op("GREATER_THAN", self, o)


def raw(a):
    return a.s if isinstance(a, E) else a


def layout(ng):
    """Раскладка: столбец — глубина по связям внутри рамки, рамки — друг под другом."""
    preds = {}
    for l in ng.links:
        preds.setdefault(l.to_node.name, set()).add(l.from_node.name)
    frame_of = {n.name: n.parent.name if n.parent else None for n in ng.nodes}
    depth = {}

    def d(name):
        if name not in depth:
            depth[name] = 1 + max((d(p) for p in preds.get(name, ()) if frame_of[p] == frame_of[name]), default=-1)
        return depth[name]

    y0 = 0
    for fr in [n for n in ng.nodes if n.type == "FRAME"]:
        rows = {}
        for n in ng.nodes:
            if n.parent == fr:
                c = d(n.name)
                n.location = (c * 200, y0 - rows.get(c, 0))
                tall = n.type in {"INDEX_SWITCH", "GROUP_INPUT"} or "Cylinder" in n.bl_idname
                rows[c] = rows.get(c, 0) + (340 if tall else 190)
        y0 -= max(rows.values(), default=0) + 150


def build_group():
    pr = load_prongs()
    ng = bpy.data.node_groups.get(GROUP_NAME) or bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    ng.nodes.clear()
    pr.ensure_interface(ng)
    ng.is_modifier = True
    b = pr.B(ng, -400)
    E.b = b
    I = lambda name: E(b.g(name))
    MIN = lambda p, q: E.op("MINIMUM", p, q)
    MAX = lambda p, q: E.op("MAXIMUM", p, q)

    # --- короткие помощники узлов ---
    def out(idname, inputs=(), index=0, **props):
        n = b.node(idname, 0, 0, **props)
        for key, v in dict(inputs).items():
            b._set(n.inputs[key], raw(v))
        return n.outputs[index]

    def xyz(x, y, z):
        return out("ShaderNodeCombineXYZ", {0: x, 1: y, 2: z})

    def pick(index, values):
        n = b.node("GeometryNodeIndexSwitch", 0, 0, data_type="FLOAT")
        while len(n.index_switch_items) < len(values):
            n.index_switch_items.new()
        b.link(raw(index), n.inputs["Index"])
        for i, v in enumerate(values):
            b._set(n.inputs[i + 1], raw(v))
        return E(n.outputs[0])

    def to_int(v):
        return out("FunctionNodeFloatToInt", {0: v}, rounding_mode="ROUND")

    def position():
        s = b.node("ShaderNodeSeparateXYZ", 0, 0)
        b.link(b.node("GeometryNodeInputPosition", 0, 0).outputs[0], s.inputs[0])
        return [E(o) for o in s.outputs]

    def set_pos(geo, pos):
        return out("GeometryNodeSetPosition", {"Geometry": geo, "Position": pos})

    def join(geos):
        n = b.node("GeometryNodeJoinGeometry", 0, 0)
        for g in reversed(geos):
            b.link(g, n.inputs[0])
        return n.outputs[0]

    def gate(cond, geo):
        n = b.node("GeometryNodeSwitch", 0, 0, input_type="GEOMETRY")
        b.link(raw(cond), n.inputs["Switch"])
        b.link(geo, n.inputs["True"])
        return n.outputs[0]

    def tube(verts, levels):
        """Замкнутая трубка в verts углов и levels колец. -> геометрия, угол (0..verts-1), кольцо снизу вверх."""
        n = b.node("GeometryNodeMeshCylinder", 0, 0, fill_type="NGON")
        n.inputs["Vertices"].default_value = verts
        n.inputs["Side Segments"].default_value = levels - 1
        n.inputs["Radius"].default_value = 1.0
        n.inputs["Depth"].default_value = levels - 1
        x, y, z = position()
        corner = to_int(E.op("FLOORED_MODULO", E.op("ARCTAN2", y, x) * (verts / math.tau) + 0.01, float(verts)) - 0.01)
        return n.outputs["Mesh"], corner, to_int(z + (levels - 1) / 2), x, y

    def mesh_bool(op, base, operands):
        n = b.node("GeometryNodeMeshBoolean", 0, 0, operation=op, solver="MANIFOLD")
        b.link(base, n.inputs["Mesh 1" if op == "DIFFERENCE" else "Mesh 2"])
        for g in operands:
            b.link(g, n.inputs["Mesh 2"])
        return n.outputs["Mesh"]

    # --- размеры сечения и шаг ---
    b.section("Dimensions")
    ri, th, w = I("Inner Diameter") * 0.5, I("Thickness"), I("Width")
    ro = ri + th
    top = MIN(I("Top Width"), w - 0.02) * 0.5                # полуширина площадки
    edge = MIN(I("Edge Height"), th - 0.02)
    dy, dr = w * 0.5 - top, th - edge
    slant = E.op("SQRT", dy * dy + dr * dr)
    sy, sr = dy / slant, dr / slant                          # вдоль скоса: (sy, -sr), нормаль: (sr, sy)
    tilt = E.op("ARCTAN2", dr, dy)                           # наклон нормали скоса от радиуса
    cav = MAX(MIN(I("Cavity Depth"), th - I("Cavity Min Wall")), 0.0) * I("Cavity")
    cav_w = MAX(w * 0.5 - I("Side Wall"), 0.02)
    cav_t = MIN(I("Cavity Top Width") * 0.5, cav_w - 0.01)
    half = math.pi / I("Count")
    tan_h = E.op("TANGENT", half)
    wall_x = I("Wall") * 0.5 / E.op("COSINE", half)
    # соты: острие центральной ячейки, её угол и отступ боковой на толщину стенки
    tip = I("Center Cell Width") * 0.5
    point = MIN(I("Cell Point"), tip - 0.02)
    slope = point / (ro * tan_h - wall_x)
    step = I("Wall") * E.op("SQRT", slope * slope + 1.0)
    s_apex = tip - point + step - top
    s_corner = tip + step - top
    s_low = slant - I("Rim")
    s_stone = ((s_apex + s_corner) * 0.5 + s_low) * 0.5 + I("Side Shift")
    # посадочные точки: плоскость рундиста
    rc = ro + I("Center Height")
    ys = top + s_stone * sy + I("Side Height") * sr
    rs = ro - s_stone * sr + I("Side Height") * sy

    # --- шинка: замкнутое сечение по окружности ---
    b.section("Shank")
    prof = out("GeometryNodeCurvePrimitiveCircle", {"Resolution": 10})
    idx = b.node("GeometryNodeInputIndex", 0, 0).outputs[0]
    half_w = w * 0.5
    py = pick(idx, [half_w, half_w, top, -top, -half_w, -half_w, -cav_w, -cav_t, cav_t, cav_w])
    pr_ = pick(idx, [0.0, edge, th, th, edge, 0.0, 0.0, cav, cav, 0.0])
    prof = set_pos(prof, xyz(py, pr_, 0.0))
    rnd = I("Rounding")
    small = MIN(rnd * 0.4, 0.15)
    cav_rnd = MIN(rnd, cav * 0.4)
    fil = b.node("GeometryNodeFilletCurve", 0, 0)
    b.link(prof, fil.inputs["Curve"])
    b.link(raw(pick(idx, [small, small, rnd, rnd, small, small, small, cav_rnd, cav_rnd, small])), fil.inputs["Radius"])
    fil.inputs["Limit Radius"].default_value = True
    fil.inputs["Mode"].default_value = "Poly"
    fil.inputs["Count"].default_value = 6
    # сетка: столбец — точка окружности, положение точно по формуле (без сдвига профиля у Curve to Mesh)
    px, pyy, _ = position()
    cap = b.node("GeometryNodeCaptureAttribute", 0, 0, domain="POINT")
    cap.capture_items.new("VECTOR", "Section")
    b.link(fil.outputs[0], cap.inputs["Geometry"])
    b.link(xyz(px, pyy, 0.0), cap.inputs["Section"])
    circ = out("GeometryNodeCurvePrimitiveCircle", {"Resolution": RES})
    cap2 = b.node("GeometryNodeCaptureAttribute", 0, 0, domain="POINT")
    cap2.capture_items.new("FLOAT", "Angle")
    b.link(circ, cap2.inputs["Geometry"])
    b.link(raw(E(b.node("GeometryNodeInputIndex", 0, 0).outputs[0]) * (math.tau / RES)), cap2.inputs["Angle"])
    small_prof = out("GeometryNodeTransform", {"Geometry": cap.outputs["Geometry"], "Scale": (0.01, 0.01, 0.01)})
    c2m = out("GeometryNodeCurveToMesh", {"Curve": cap2.outputs["Geometry"], "Profile Curve": small_prof})
    sec = b.node("ShaderNodeSeparateXYZ", 0, 0)
    b.link(cap.outputs["Section"], sec.inputs[0])
    rad = ri + E(sec.outputs[1])
    ang = E(cap2.outputs["Angle"])
    shank = set_pos(c2m, xyz(rad * E.op("SINE", ang), sec.outputs[0], rad * E.op("COSINE", ang)))
    # формула разворачивает оси — грани наружу
    shank = out("GeometryNodeFlipFaces", {"Mesh": shank}) if FLIP["shank"] else shank

    # --- ряды: точки в центре с поворотом вокруг оси кольца ---
    def ring_rotation(shift):
        i = E(b.node("GeometryNodeInputIndex", 0, 0).outputs[0])
        return xyz(0.0, (i + shift) * 2.0 * half, 0.0)

    def around(geo, shift):
        pts = out("GeometryNodePoints", {"Count": I("Count")})
        rot = out("FunctionNodeEulerToRotation", {0: ring_rotation(shift)})
        return out("GeometryNodeInstanceOnPoints", {"Points": pts, "Instance": geo, "Rotation": rot})

    def mirror(geo):
        return out("GeometryNodeFlipFaces", {
            "Mesh": out("GeometryNodeTransform", {"Geometry": geo, "Scale": (1.0, -1.0, 1.0)})})

    def on_side(geo):
        """Деталь из осей камня (Z вверх) — на скос со стороны +Y."""
        return out("GeometryNodeTransform", {"Geometry": geo, "Translation": xyz(0.0, ys, rs),
                                             "Rotation": out("FunctionNodeEulerToRotation", {0: xyz(-tilt, 0.0, 0.0)})})

    def on_center(geo):
        return out("GeometryNodeTransform", {"Geometry": geo, "Translation": xyz(0.0, 0.0, rc)})

    def flip(geo, key):
        return out("GeometryNodeFlipFaces", {"Mesh": geo}) if FLIP[key] else geo

    def three_rows(center, side):
        return [around(center, 0.0), around(side, 0.5), around(mirror(side), 0.5)]

    # --- ячейки ---
    b.section("Cells")
    pocket = I("Pocket Depth")
    geo, corner, level, _, _ = tube(6, 2)
    r = ro + pick(level, [-pocket, 1.0])
    cx = pick(corner, [1.0, 1.0, 0.0, -1.0, -1.0, 0.0]) * (r * tan_h - wall_x)
    cy = pick(corner, [-(tip - point), tip - point, tip, tip - point, -(tip - point), -tip])
    cell_c = flip(set_pos(geo, xyz(cx, cy, r)), "center")
    geo, corner, level, _, _ = tube(5, 2)
    n = pick(level, [-pocket, 1.0])
    # крыша «домика» идёт по радиусу, параллельно стенке центральной ячейки — иначе подрезает её снизу
    lean = n * MIN(sr / sy, 3.0)
    s = pick(corner, [s_low, s_corner - lean, s_apex - lean, s_corner - lean, s_low])
    r = ro - s * sr + n * sy
    cx = pick(corner, [1.0, 1.0, 0.0, -1.0, -1.0]) * (r * tan_h - wall_x)
    cell_s = flip(set_pos(geo, xyz(cx, top + s * sy + n * sr, r)), "side")
    cells = three_rows(cell_c, cell_s)

    # --- посадки: воротник, конус по павильону, отверстие ---
    b.section("Seats")

    def seat(size, hole, reach):
        geo, _, level, x, y = tube(48, 4)
        on = hole > 0.01
        hr = MAX(hole * 0.5, 0.02)
        cone_z = -(size * (PAVILION - GIRDLE)) * (1.0 - hr / (size * 0.5 + CLEAR)) - size * GIRDLE
        low = cone_z - 0.01 - MAX(reach + cone_z, 0.0) * on
        body = size * 0.5 + CLEAR
        rr = pick(level, [hr, hr, body, body])
        return set_pos(geo, xyz(x * rr, y * rr, pick(level, [low, cone_z, -(size * GIRDLE), size * 0.5])))

    seat_c = on_center(seat(I("Center Size"), I("Center Hole"), rc - ri - cav + 0.3))
    seat_s = on_side(seat(I("Side Size"), I("Side Hole"), MAX(ys - 0.2, 0.0) / sr))
    seats = gate(I("Seats"), join(three_rows(seat_c, seat_s)))

    # --- крапана ---
    b.section("Prongs")
    pd = I("Prong Diameter")

    def prongs(size, angle, height):
        geo, _, level, x, y = tube(20, 6)
        dome = MIN(pd * 0.35, height + 0.1)
        rr = pd * 0.5 * pick(level, [1.0, 1.0, 0.92, 0.74, 0.46, 0.15])
        zz = pick(level, [-(pocket + 0.25), height - dome, height - dome * 0.61, height - dome * 0.33,
                          height - dome * 0.11, height])
        one = set_pos(geo, xyz(x * rr, y * rr, zz))
        dist = (size + pd) * 0.5 - I("Prong Overlap")
        px_, py_ = dist * E.op("COSINE", angle), dist * E.op("SINE", angle)
        i = b.node("GeometryNodeInputIndex", 0, 0).outputs[0]
        pts = out("GeometryNodePoints", {"Count": 4, "Position": xyz(
            px_ * pick(i, [1.0, -1.0, -1.0, 1.0]), py_ * pick(i, [1.0, 1.0, -1.0, -1.0]), 0.0)})
        return pts, one

    def prong_row(parts, place, shift, mirrored=False):
        """Отдельный инстанс на каждый крапан: положение в мешe, поворот — вокруг оси кольца."""
        pts, one = parts
        four = place(out("GeometryNodeRealizeInstances", {"Geometry": out(
            "GeometryNodeInstanceOnPoints", {"Points": pts, "Instance": one})}))
        if mirrored:
            four = mirror(four)
        return around(four, shift)

    pc = prongs(I("Center Size"), I("Center Prong Angle"), I("Center Prong Height"))
    ps = prongs(I("Side Size"), I("Side Prong Angle"), I("Side Prong Height"))
    prong_geo = gate(I("Prongs"), join([prong_row(pc, on_center, 0.0), prong_row(ps, on_side, 0.5),
                                        prong_row(ps, on_side, 0.5, True)]))

    # --- металл ---
    b.section("Metal")
    cutters = gate(I("Cutters"), join(cells + [seats]))
    metal = mesh_bool("DIFFERENCE", shank, [cutters])
    real = out("GeometryNodeRealizeInstances", {"Geometry": prong_geo})
    split = b.node("GeometryNodeSplitToInstances", 0, 0, domain="FACE")
    b.link(real, split.inputs[0])
    b.link(b.node("GeometryNodeInputMeshIsland", 0, 0).outputs["Island Index"], split.inputs["Group ID"])
    metal = mesh_bool("UNION", metal, [split.outputs["Instances"]])
    mat = out("GeometryNodeSetMaterial", {"Geometry": metal, "Material": I("Material")})
    face = out("GeometryNodeSetShadeSmooth", {0: mat}, domain="FACE")
    sm = b.node("GeometryNodeSetShadeSmooth", 0, 0, domain="EDGE")
    b.link(face, sm.inputs[0])
    b.link(b.cmp("LESS_EQUAL", b.node("GeometryNodeInputMeshEdgeAngle", 0, 0).outputs["Unsigned Angle"],
                 SMOOTH_ANGLE, 0, 0), sm.inputs["Shade Smooth"])

    # --- камни: один уровень инстансов, исходник — объект (JewelCraft видит) ---
    b.section("Stones")
    gem = b.node("GeometryNodeObjectInfo", 0, 0, transform_space="ORIGINAL")
    gem.inputs["As Instance"].default_value = True
    b.link(b.g("Stone Object"), gem.inputs["Object"])

    def stones(size, y, rad_, tilt_x, shift):
        a = (E(b.node("GeometryNodeInputIndex", 0, 0).outputs[0]) + shift) * 2.0 * half
        pts = out("GeometryNodePoints", {"Count": I("Count"), "Position": xyz(
            rad_ * E.op("SINE", a), y, rad_ * E.op("COSINE", a))})
        st = b.node("GeometryNodeStoreNamedAttribute", 0, 0, data_type="FLOAT", domain="POINT")
        b.link(pts, st.inputs["Geometry"])
        st.inputs["Name"].default_value = "gem_r"
        b.link(raw(size * 0.5), b.enabled(st, "Value"))
        # Euler XYZ: сначала наклон ряда вокруг X, потом поворот вокруг оси кольца Y
        rot = out("FunctionNodeEulerToRotation", {0: xyz(tilt_x, a, 0.0)})
        return out("GeometryNodeInstanceOnPoints", {"Points": st.outputs[0], "Instance": gem.outputs["Geometry"],
                                                    "Rotation": rot, "Scale": xyz(size, size, size)})

    gems = gate(I("Show Stones"), join([
        stones(I("Center Size"), 0.0, rc, 0.0, 0.0),
        stones(I("Side Size"), ys, rs, -tilt, 0.5),
        stones(I("Side Size"), -ys, rs, tilt, 0.5)]))

    # --- выход и предупреждения: камень шире ячейки ---
    b.section("Output")
    result = join([sm.outputs[0], gems])
    for text, size, rad_ in (("Center stones do not fit: lower Count or Center Size", I("Center Size"), rc),
                             ("Side stones do not fit: lower Count or Side Size", I("Side Size"), rs)):
        warn = b.node("GeometryNodeWarning", 0, 0, warning_type="WARNING")
        b.link(raw(size > (rad_ * tan_h - wall_x) * 2.0), warn.inputs["Show"])
        warn.inputs["Message"].default_value = text
    gout = b.node("NodeGroupOutput", 0, 0)
    b.link(result, gout.inputs["Geometry"])
    b.gin.parent = None
    layout(ng)
    b.gin.location = (-500, 0)
    print("Node group '%s' rebuilt: %d nodes" % (ng.name, len(ng.nodes)))
    return ng


# какие тела формула выворачивает (проверено знаком объёма в test_checker_ring / замером)
FLIP = {"shank": False, "center": False, "side": True}


def setup(name="Checker_Ring", stone=None, material=None, location=(0.0, 0.0, 0.0), collection=None, values=None):
    """Новый объект с модификатором (уже есть — тот же объект)."""
    ng = build_group()
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        (collection or bpy.context.scene.collection).objects.link(ob)
        ob.location = location
    md = next((m for m in ob.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        md = ob.modifiers.new(GROUP_NAME, "NODES")
        md.node_group = ng
    keys = {it.name: it.identifier for it in ng.interface.items_tree
            if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    vals = dict(values or {})
    if stone is not None:
        vals["Stone Object"] = bpy.data.objects[stone]
    if material is not None:
        vals["Material"] = bpy.data.materials[material]
    for k, v in vals.items():
        getattr(md.properties.inputs, keys[k]).value = v
    ob.update_tag()
    return ob


if __name__ == "__main__":
    build_group()
