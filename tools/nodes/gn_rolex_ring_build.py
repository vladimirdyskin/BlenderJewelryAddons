"""
My_Rolex_Ring — мужское кольцо «Rolex»: сужающаяся шинка, шатон-пирамида, выборка внутри,
звенья браслета на плечах (белые стержни + центральная полоса другого металла).

Ось кольца по Y, центр в origin, шатон сверху (+Z). Угол theta отсчитывается от +Z
(0 — шатон, ±pi — низ шинки), t = |theta| / pi.

Все тела строятся из кривых радиуса 1 в плоскости XY (окружность, дуги), вершины кладутся формулой.
theta = atan2(y, x) исходной точки — одно поле на все тела, поэтому Float Curve профиля один.

Шинка — труба Curve to Mesh (путь — окружность, профиль — квадрат ±0.5):
    Ri = Inner Diameter / 2
    T(t)  = Bottom Thickness + (Top Thickness - Bottom Thickness) * F(t),  F — Float Curve
            «Thickness Profile» (1 сверху, 0 снизу), форму можно править мышью
    сверху площадка: T = min(T, (Ri + Top Flat) / cos(theta) - Ri) — наружная поверхность не выше
            z = Ri + Top Flat (под пирамиду шатона)
    внутренняя вершина на Ri, наружная на Ri + T
    половина ширины H(z) = min(Width Top, Width Bottom + 2 (z + Ri + Bottom Thickness) tan(Taper)) / 2
            — боковины плоские: ширина линейна по высоте z, низ шинки = Width Bottom
Выборка — канал на внутренней стороне шинки, дуга |theta| <= Cavity Angle:
    глубина от пальца min(Cavity Depth, T - Cavity Wall), бортики Side Wall: половина ширины H(z) - Side Wall;
    под гнездом шатона металла не меньше Seat Floor (верх выборки не выше дна гнезда - Seat Floor).
Шатон — усечённая пирамида: основание = площадка (Bounding Box вершин шинки на z = Ri + Top Flat),
    верх — квадрат Head Top на высоте Head Height над площадкой; Convex Hull. Сверху гнездо
    Pocket Size × Pocket Depth под пластину с камнем, насквозь до выборки — окно Window.
Звенья — стержни радиуса Rod Radius поперёк кольца (ось Y) на обоих плечах:
    центры на кривой r = Ri + T - Rod Radius + Proud, шаг Link Pitch по этой кривой от угла Link Start.
    Полоса (Center): Link Count + 1 стержней длиной Center Width, первый на Link Start, выступ
    Center Proud — полоса закрывает белые стержни с обоих концов.
    Белые: Link Count стержней через полшага после полосовых, выступ Rod Proud, торцы — точно
    в плоскостях боковин (y = ±H(z) по каждой вершине торца), середина уходит под полосу.
Белые стержни и шатон объединяются с шинкой (Mesh Boolean Union, Manifold, каждый стержень —
отдельный операнд через Split to Instances), потом вычитаются выборка, гнездо и окно.
Полоса — отдельный материал (Center Material): свой Union и та же выборка вычитается; из белого
металла полоса вычитается, чтобы два металла не занимали один объём. Паз ступенькой: полоса
лежит на полке глубиной Groove Depth (ширина Center Width), сквозь до выборки — язык уже на
Ledge Width с каждой стороны; стержни полосы обрезаны по полке (оболочка = выше полки + язык).
Металл над выборкой не тоньше max(Cavity Wall, Groove Depth + Ledge Floor) — полка не тоньше Ledge Floor. Низ стержней не опускается ниже Ri + 0.1 (не торчит в палец).
Боковины: шинка шире на SIDE_OVER, белые стержни длиннее на ROD_OVER, а плоскости y = ±H(z) задают
катеры-бруски за боковинами — иначе торцы стержней совпадают с боковинами и Boolean оставляет обрывки.

Скрипт идемпотентен: группа пересобирается на месте, сокеты только добавляются.
"""

import math
import bpy

GROUP_NAME = "My_Rolex_Ring"
RES = 360          # сегментов шинки по окружности
SIDE_OVER = 0.05   # шинка шире боковин на столько — боковины срезает катер (без совпадающих граней)
ROD_OVER = 0.3     # белые стержни длиннее боковин на столько — торцы срезает тот же катер
ROD_VERTS = 32     # вершин по окружности стержня

# панель -> [(имя, тип, default, min, max, subtype)]
SOCKETS = [
    ("Shank", [
        ("Inner Diameter", "NodeSocketFloat", 18.14, 1.0, 100.0, "DISTANCE"),
        ("Bottom Thickness", "NodeSocketFloat", 0.94, 0.1, 20.0, "DISTANCE"),
        ("Top Thickness", "NodeSocketFloat", 4.1, 0.1, 30.0, "DISTANCE"),
        ("Top Flat", "NodeSocketFloat", 1.8, 0.05, 20.0, "DISTANCE"),
        ("Width Bottom", "NodeSocketFloat", 5.68, 0.1, 50.0, "DISTANCE"),
        ("Width Top", "NodeSocketFloat", 12.76, 0.1, 50.0, "DISTANCE"),
        ("Taper", "NodeSocketFloat", math.radians(9.5), 0.0, math.radians(80), "ANGLE"),
    ]),
    ("Cavity", [
        ("Cavity", "NodeSocketBool", True, None, None, None),
        ("Side Wall", "NodeSocketFloat", 1.1, 0.05, 20.0, "DISTANCE"),
        ("Cavity Depth", "NodeSocketFloat", 1.8, 0.0, 20.0, "DISTANCE"),
        ("Cavity Wall", "NodeSocketFloat", 0.6, 0.0, 20.0, "DISTANCE"),
        ("Cavity Angle", "NodeSocketFloat", math.radians(115), 0.0, math.radians(179), "ANGLE"),
    ]),
    ("Head", [
        ("Head Height", "NodeSocketFloat", 1.5, 0.0, 20.0, "DISTANCE"),
        ("Head Top", "NodeSocketFloat", 8.88, 0.1, 50.0, "DISTANCE"),
        ("Pocket Size", "NodeSocketFloat", 8.14, 0.0, 50.0, "DISTANCE"),
        ("Pocket Depth", "NodeSocketFloat", 1.65, 0.0, 20.0, "DISTANCE"),
        ("Seat Floor", "NodeSocketFloat", 0.8, 0.0, 20.0, "DISTANCE"),
        ("Window", "NodeSocketFloat", 5.52, 0.0, 50.0, "DISTANCE"),
    ]),
    ("Links", [
        ("Links", "NodeSocketBool", True, None, None, None),
        ("Link Start", "NodeSocketFloat", math.radians(38.5), 0.0, math.radians(170), "ANGLE"),
        ("Link Count", "NodeSocketInt", 7, 0, 100, None),
        ("Link Pitch", "NodeSocketFloat", 1.76, 0.1, 20.0, "DISTANCE"),
        ("Rod Radius", "NodeSocketFloat", 1.0, 0.05, 10.0, "DISTANCE"),
        ("Rod Proud", "NodeSocketFloat", 0.45, -5.0, 10.0, "DISTANCE"),
        ("Center Width", "NodeSocketFloat", 4.4, 0.0, 50.0, "DISTANCE"),
        ("Center Proud", "NodeSocketFloat", 0.85, -5.0, 10.0, "DISTANCE"),
        ("Groove Depth", "NodeSocketFloat", 0.3, 0.0, 10.0, "DISTANCE"),
        ("Ledge Width", "NodeSocketFloat", 0.4, 0.0, 10.0, "DISTANCE"),
        ("Ledge Floor", "NodeSocketFloat", 0.5, 0.0, 10.0, "DISTANCE"),
        ("Groove Wall Angle", "NodeSocketFloat", 0.0, math.radians(-60), math.radians(60), "ANGLE"),
        ("Tongue", "NodeSocketBool", False, None, None, None),
    ]),
    ("Materials", [
        ("Material", "NodeSocketMaterial", None, None, None, None),
        ("Center Material", "NodeSocketMaterial", None, None, None, None),
    ]),
]

# Профиль толщины F(t), снят с исходной модели (RingBase, 2026-12-20)
THICKNESS_PROFILE = [(0.0, 1.0), (0.11, 1.0), (0.167, 0.87), (0.222, 0.70), (0.278, 0.50),
                     (0.333, 0.38), (0.389, 0.27), (0.444, 0.17), (0.5, 0.11), (0.611, 0.06),
                     (0.778, 0.025), (1.0, 0.0)]

DEFAULT_MATERIALS = {"Material": "iJ Metal Whitegold Polished",
                     "Center Material": "iJ Metal Yellowgold Polished"}


def ensure_interface(ng):
    """Сокеты по именам: недостающие добавить (в свою панель), существующие не трогать."""
    items = list(ng.interface.items_tree)
    names = {(it.name, it.in_out) for it in items if it.item_type == "SOCKET"}
    panels = {it.name: it for it in items if it.item_type == "PANEL"}
    if ("Geometry", "OUTPUT") not in names:
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    added = []
    for pname, socks in SOCKETS:
        panel = panels.get(pname)
        for name, kind, default, mn, mx, sub in socks:
            if (name, "INPUT") in names:
                continue
            if panel is None:
                panel = ng.interface.new_panel(pname)
                panels[pname] = panel
            s = ng.interface.new_socket(name, in_out="INPUT", socket_type=kind, parent=panel)
            if sub:
                s.subtype = sub
            if default is not None:
                s.default_value = default
            if mn is not None:
                s.min_value = mn
                s.max_value = mx
            if default is not None:
                added.append((s.identifier, default))
    for obj in bpy.data.objects:
        for md in obj.modifiers:
            if md.type == "NODES" and md.node_group == ng:
                for ident, default in added:
                    getattr(md.properties.inputs, ident).value = default


def build_group(name=GROUP_NAME):
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.nodes.clear()
    ensure_interface(ng)
    ng.is_modifier = True

    def node(kind, x, y, **props):
        nd = ng.nodes.new(kind)
        nd.location = (x, y)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def put(sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            ng.links.new(v, sock)
        else:
            sock.default_value = v

    def m(op, a, b=None, x=0, y=0):
        nd = node("ShaderNodeMath", x, y, operation=op)
        put(nd.inputs[0], a)
        if b is not None:
            put(nd.inputs[1], b)
        return nd.outputs[0]

    def xyz(a, b, c, x, y):
        nd = node("ShaderNodeCombineXYZ", x, y)
        for i, v in enumerate((a, b, c)):
            put(nd.inputs[i], v)
        return nd.outputs[0]

    def sep(vec, x, y):
        nd = node("ShaderNodeSeparateXYZ", x, y)
        put(nd.inputs[0], vec)
        return nd.outputs

    def set_pos(geo, pos, x, y):
        sp = node("GeometryNodeSetPosition", x, y)
        put(sp.inputs["Geometry"], geo)
        put(sp.inputs["Position"], pos)
        return sp.outputs[0]

    def gate(geo, cond, x, y):
        sw = node("GeometryNodeSwitch", x, y, input_type="GEOMETRY")
        put(sw.inputs["Switch"], cond)
        put(sw.inputs["True"], geo)
        return sw.outputs[0]

    gi = node("NodeGroupInput", -3000, 0)
    go = node("NodeGroupOutput", 4200, 0)
    I = lambda n: gi.outputs[n]

    ri = m("MULTIPLY", I("Inner Diameter"), 0.5, -2800, 600)
    tan_t = m("TANGENT", I("Taper"), None, -2800, 500)
    tan_g = m("TANGENT", I("Groove Wall Angle"), None, -2800, 400)

    # --- общие поля: исходная точка (кривая радиуса 1 в XY) -> theta, r, сторона профиля, T
    px, py, pz = sep(node("GeometryNodeInputPosition", -2800, 1200).outputs[0], -2650, 1200)
    theta = m("ARCTAN2", py, px, -2450, 1300)
    r1 = m("SQRT", m("ADD", m("MULTIPLY", px, px, -2450, 1150), m("MULTIPLY", py, py, -2450, 1050), -2300, 1150), None, -2150, 1150)
    outer = m("GREATER_THAN", r1, 1.0, -2000, 1150)          # наружная сторона профиля
    side = m("SIGN", pz, None, -2000, 1000)                   # сторона по ширине

    t = m("DIVIDE", m("ABSOLUTE", theta, None, -2300, 1500), math.pi, -2150, 1500)
    fc = node("ShaderNodeFloatCurve", -2000, 1600)
    fc.label = "Thickness Profile"
    cm = fc.mapping
    pts = cm.curves[0].points
    while len(pts) > 2:
        pts.remove(pts[-1])
    pts[0].location = THICKNESS_PROFILE[0]
    pts[1].location = THICKNESS_PROFILE[-1]
    for loc in THICKNESS_PROFILE[1:-1]:
        pts.new(*loc)
    for p in pts:
        p.handle_type = "AUTO"
    cm.use_clip = False
    cm.update()
    put(fc.inputs["Value"], t)
    dt = m("SUBTRACT", I("Top Thickness"), I("Bottom Thickness"), -1800, 1400)
    th = m("ADD", m("MULTIPLY", fc.outputs[0], dt, -1650, 1500), I("Bottom Thickness"), -1500, 1500)
    cos_t = m("MAXIMUM", m("COSINE", theta, None, -1650, 1300), 0.001, -1500, 1300)
    zf = m("ADD", ri, I("Top Flat"), -1650, 1150)
    th = m("MINIMUM", th, m("SUBTRACT", m("DIVIDE", zf, cos_t, -1350, 1250), ri, -1200, 1250), -1050, 1500)
    sin_t = m("SINE", theta, None, -1650, 1700)
    cos_raw = m("COSINE", theta, None, -1650, 1800)

    def half_width(z, x, y):
        """H(z): плоские боковины, ширина линейна по z, сверху ограничена Width Top."""
        z0 = m("ADD", z, m("ADD", ri, I("Bottom Thickness"), x, y - 150), x + 150, y)
        w = m("ADD", I("Width Bottom"), m("MULTIPLY", m("MULTIPLY", z0, 2.0, x + 300, y), tan_t, x + 450, y), x + 600, y)
        w = m("MINIMUM", w, I("Width Top"), x + 750, y)
        return m("MULTIPLY", w, 0.5, x + 900, y)

    def on_ring(geo, rad, hw, x, y):
        """Точку с углом theta положить на радиус rad в плоскость XZ, y = side * hw."""
        nx = m("MULTIPLY", rad, sin_t, x, y + 100)
        nz = m("MULTIPLY", rad, cos_raw, x, y)
        if hw is None:
            ny = 0.0
        else:
            ny = m("MULTIPLY", side, hw(nz), x + 150, y - 100)
        return set_pos(geo, xyz(nx, ny, nz, x + 300, y), x + 450, y)

    prof = node("GeometryNodeCurvePrimitiveQuadrilateral", -2400, -300)
    # профиль маленький (0.02): у ломаной дуги касательная на конце = хорда, и смещение профиля
    # уходит вбок — при профиле 1×1 торцы лент косые (~0.7°); при 0.02 торцы радиальные
    put(prof.inputs["Width"], 0.02)
    put(prof.inputs["Height"], 0.02)

    # --- шинка
    circ = node("GeometryNodeCurvePrimitiveCircle", -2400, 0)
    put(circ.inputs["Resolution"], RES)
    put(circ.inputs["Radius"], 1.0)
    c2m = node("GeometryNodeCurveToMesh", -2200, 0)
    put(c2m.inputs["Curve"], circ.outputs[0])
    put(c2m.inputs["Profile Curve"], prof.outputs[0])
    shank = on_ring(c2m.outputs[0], m("ADD", ri, m("MULTIPLY", outer, th, -2000, -100), -1850, -100),
                    lambda z: m("ADD", half_width(z, -1700, -400), SIDE_OVER, -750, -400), -1500, 0)

    # --- выборка
    arc = node("GeometryNodeCurveArc", -2400, -1500, mode="RADIUS")
    sweep = m("MULTIPLY", I("Cavity Angle"), 2.0, -2700, -1600)
    f2i = node("FunctionNodeFloatToInt", -2550, -1500)
    put(f2i.inputs[0], m("MULTIPLY", sweep, RES / (2 * math.pi), -2700, -1450))
    put(arc.inputs["Resolution"], f2i.outputs[0])
    put(arc.inputs["Radius"], 1.0)
    put(arc.inputs["Start Angle"], m("MULTIPLY", I("Cavity Angle"), -1.0, -2700, -1700))
    put(arc.inputs["Sweep Angle"], sweep)
    c2m2 = node("GeometryNodeCurveToMesh", -2200, -1500)
    put(c2m2.inputs["Curve"], arc.outputs["Curve"])
    put(c2m2.inputs["Profile Curve"], prof.outputs[0])
    put(c2m2.inputs["Fill Caps"], True)
    # металл над выборкой: не меньше Cavity Wall и не меньше полки паза (Groove Depth + Ledge Floor)
    wall = m("MAXIMUM", I("Cavity Wall"), m("ADD", I("Groove Depth"), I("Ledge Floor"), -2300, -1400), -2150, -1400)
    depth = m("MINIMUM", I("Cavity Depth"), m("SUBTRACT", th, wall, -2000, -1300), -1850, -1300)
    # под гнездом шатона металла не меньше Seat Floor: верх выборки не выше z = дно гнезда - Seat Floor
    z_floor = m("SUBTRACT", m("ADD", zf, m("SUBTRACT", I("Head Height"), I("Pocket Depth"), -2300, -1100), -2150, -1100),
                I("Seat Floor"), -2000, -1100)
    depth = m("MINIMUM", depth, m("SUBTRACT", m("DIVIDE", z_floor, cos_t, -1850, -1100), ri, -1700, -1100), -1550, -1200)
    # внутренняя грань катера — на 0.3 мм внутри пальца, чтобы срез был чистым
    cav_r = m("ADD", ri, m("SUBTRACT", m("MULTIPLY", outer, m("ADD", depth, 0.3, -1700, -1300), -1550, -1300), 0.3, -1400, -1300), -1250, -1300)
    cav = on_ring(c2m2.outputs[0], cav_r,
                  lambda z: m("SUBTRACT", half_width(z, -1700, -1900), I("Side Wall"), -750, -1900), -1100, -1500)

    # --- шатон: усечённая пирамида на площадке (Convex Hull трёх прямоугольников)
    flat_sel = node("GeometryNodeSeparateGeometry", -1100, 700, domain="POINT")
    put(flat_sel.inputs["Geometry"], shank)
    qz = sep(node("GeometryNodeInputPosition", -1400, 600).outputs[0], -1250, 600)[2]
    put(flat_sel.inputs["Selection"], m("GREATER_THAN", qz, m("SUBTRACT", zf, 0.001, -1250, 750), -1100, 600))
    bb = node("GeometryNodeBoundBox", -900, 700)
    put(bb.inputs["Geometry"], flat_sel.outputs[0])
    vsub = node("ShaderNodeVectorMath", -700, 750, operation="SUBTRACT")
    put(vsub.inputs[0], bb.outputs["Max"])
    put(vsub.inputs[1], bb.outputs["Min"])
    vmid = node("ShaderNodeVectorMath", -700, 600, operation="MULTIPLY_ADD")
    put(vmid.inputs[0], vsub.outputs[0])
    put(vmid.inputs[1], (0.5, 0.5, 0.5))
    put(vmid.inputs[2], bb.outputs["Min"])
    fx, fy, _ = sep(vsub.outputs[0], -500, 750)
    cx, cy, _ = sep(vmid.outputs[0], -500, 600)

    def box(sx, sy, z0, z1, x, y):
        """Cube sx × sy × (z1 - z0) над центром площадки; z0 == z1 — плоский прямоугольник."""
        c = node("GeometryNodeMeshCube", x, y)
        put(c.inputs["Size"], xyz(sx, sy, m("SUBTRACT", z1, z0, x - 300, y - 100), x - 150, y))
        tr = node("GeometryNodeTransform", x + 150, y)
        put(tr.inputs["Geometry"], c.outputs[0])
        put(tr.inputs["Translation"], xyz(cx, cy, m("MULTIPLY", m("ADD", z0, z1, x - 300, y - 250), 0.5, x - 150, y - 250), x, y - 150))
        return tr.outputs[0]

    ztop = m("ADD", zf, I("Head Height"), -300, 900)
    zlow = m("SUBTRACT", zf, 0.3, -300, 450)
    top = box(I("Head Top"), I("Head Top"), ztop, ztop, 0, 1100)
    base = box(fx, fy, zf, zf, 0, 800)
    # нижний прямоугольник чуть уже и ниже площадки — перекрытие с шинкой для Boolean
    low = box(m("SUBTRACT", fx, 0.2, -300, 550), m("SUBTRACT", fy, 0.2, -300, 500), zlow, zlow, 0, 500)
    jn = node("GeometryNodeJoinGeometry", 300, 900)
    for g in (low, base, top):
        put(jn.inputs[0], g)
    hull = node("GeometryNodeConvexHull", 450, 900)
    put(hull.inputs[0], jn.outputs[0])

    # --- звенья
    def link_path(proud, x, y):
        """Кривая центров стержней: дуга от Link Start вниз до низа, r = Ri + T - R + proud."""
        a = node("GeometryNodeCurveArc", x, y, mode="RADIUS")
        put(a.inputs["Resolution"], 256)
        put(a.inputs["Radius"], 1.0)
        put(a.inputs["Start Angle"], I("Link Start"))
        put(a.inputs["Sweep Angle"], m("SUBTRACT", math.pi, I("Link Start"), x - 150, y - 100))
        rad = m("ADD", m("ADD", ri, th, x, y - 250), m("SUBTRACT", proud, I("Rod Radius"), x, y - 350), x + 150, y - 250)
        return on_ring(a.outputs["Curve"], rad, None, x + 300, y)

    def rods(path, offset, depth_, extra, x, y):
        """Link Count + extra точек на path с шагом Link Pitch (+ offset), зеркально по X; стержни вдоль Y."""
        pts_ = node("GeometryNodePoints", x, y)
        put(pts_.inputs["Count"], node("FunctionNodeIntegerMath", x - 150, y + 100, operation="ADD").outputs[0])
        cnt = pts_.inputs["Count"].links[0].from_node
        put(cnt.inputs[0], I("Link Count"))
        put(cnt.inputs[1], extra)
        sc = node("GeometryNodeSampleCurve", x, y - 250, mode="LENGTH", data_type="FLOAT")
        put(sc.inputs["Curves"], path)
        idx = node("GeometryNodeInputIndex", x - 300, y - 300).outputs[0]
        put(sc.inputs["Length"], m("ADD", m("MULTIPLY", idx, I("Link Pitch"), x - 150, y - 300), offset, x - 150, y - 400))
        p = set_pos(pts_.outputs[0], sc.outputs["Position"], x + 200, y)
        mir = node("GeometryNodeTransform", x + 350, y - 150)
        put(mir.inputs["Geometry"], p)
        put(mir.inputs["Scale"], (-1.0, 1.0, 1.0))
        both = node("GeometryNodeJoinGeometry", x + 500, y)
        put(both.inputs[0], mir.outputs[0])
        put(both.inputs[0], p)
        cyl = node("GeometryNodeMeshCylinder", x + 350, y - 400)
        put(cyl.inputs["Vertices"], ROD_VERTS)
        put(cyl.inputs["Radius"], I("Rod Radius"))
        put(cyl.inputs["Depth"], depth_)
        rot = node("GeometryNodeTransform", x + 500, y - 400)
        put(rot.inputs["Geometry"], cyl.outputs["Mesh"])
        put(rot.inputs["Rotation"], (math.pi / 2, 0.0, 0.0))
        iop = node("GeometryNodeInstanceOnPoints", x + 700, y)
        put(iop.inputs["Points"], both.outputs[0])
        put(iop.inputs["Instance"], rot.outputs[0])
        # номер стержня — чтобы после Realize снова разложить их по отдельным операндам
        st = node("GeometryNodeStoreNamedAttribute", x + 850, y, data_type="INT", domain="INSTANCE")
        st.inputs["Name"].default_value = "_rr_rod"
        put(st.inputs["Geometry"], iop.outputs[0])
        put(st.inputs["Value"], node("GeometryNodeInputIndex", x + 700, y - 200).outputs[0])
        rz = node("GeometryNodeRealizeInstances", x + 1000, y)
        put(rz.inputs["Geometry"], st.outputs[0])
        # низ стержня не глубже пальца: вершины ближе Ri + 0.1 к оси — на этот радиус
        qx, qy, qz = sep(node("GeometryNodeInputPosition", x + 1000, y - 300).outputs[0], x + 1150, y - 300)
        qr = m("SQRT", m("ADD", m("MULTIPLY", qx, qx, x + 1300, y - 250), m("MULTIPLY", qz, qz, x + 1300, y - 350), x + 1450, y - 300), None, x + 1600, y - 300)
        k = m("DIVIDE", m("MAXIMUM", qr, m("ADD", ri, 0.1, x + 1600, y - 450), x + 1750, y - 300),
              m("MAXIMUM", qr, 1e-6, x + 1750, y - 450), x + 1900, y - 300)
        clamped = set_pos(rz.outputs[0], xyz(m("MULTIPLY", qx, k, x + 2050, y - 250), qy, m("MULTIPLY", qz, k, x + 2050, y - 350), x + 2200, y - 300), x + 2350, y)
        return clamped, p

    def split(geo, x, y):
        na = node("GeometryNodeInputNamedAttribute", x, y - 200, data_type="INT")
        na.inputs["Name"].default_value = "_rr_rod"
        s = node("GeometryNodeSplitToInstances", x + 150, y, domain="FACE")
        put(s.inputs["Geometry"], geo)
        put(s.inputs["Group ID"], na.outputs[0])
        return s.outputs[0]

    half_pitch = m("MULTIPLY", I("Link Pitch"), 0.5, 200, -2600)
    white, _ = rods(link_path(I("Rod Proud"), 0, -2400), half_pitch, 2.0, 0, 600, -2400)
    # торцы белых стержней — в плоскости боковин: y = sign(y) * H(z)
    wx, wy, wz = sep(node("GeometryNodeInputPosition", 1600, -2700).outputs[0], 1750, -2700)
    white = set_pos(white, xyz(wx, m("MULTIPLY", m("SIGN", wy, None, 1900, -2800), m("ADD", half_width(wz, 1600, -3000), ROD_OVER, 2500, -3000), 2600, -2800), wz, 2750, -2700), 2900, -2400)
    center, cpts = rods(link_path(I("Center Proud"), 0, -3600), 0.0, I("Center Width"), 1, 600, -3600)

    # паз под полосу: лента шириной Center Width от Groove Depth под поверхностью шинки наружу,
    # от Link Start до последнего стержня полосы; полоса = стержни + лента, белый металл — минус полоса
    gx, _, gz = sep(node("GeometryNodeInputPosition", 600, -4300).outputs[0], 750, -4300)
    ast = node("GeometryNodeAttributeStatistic", 1000, -4200, domain="POINT")
    put(ast.inputs["Geometry"], cpts)
    put(ast.inputs[2], m("ARCTAN2", gx, gz, 900, -4300))
    a_end = ast.outputs["Max"]
    def band_mesh(start, sweep, rad, x, y, width=None, tilt=False):
        """Лента шириной width (по умолчанию Center Width) на обоих плечах: дуга [start, start + sweep]
        и зеркальная. tilt: стенки наклонены на Groove Wall Angle, width — ширина на поверхности шинки
        (+ угол — паз шире кверху, − — «ласточкин хвост», шире на дне)."""
        width = I("Center Width") if width is None else width
        if tilt:
            hw_t = m("MAXIMUM", m("ADD", m("MULTIPLY", width, 0.5, x + 300, y - 650),
                                  m("MULTIPLY", m("SUBTRACT", rad, m("ADD", ri, th, x + 150, y - 750), x + 300, y - 750),
                                    tan_g, x + 450, y - 750), x + 600, y - 650), 0.02, x + 750, y - 650)
            width = m("MULTIPLY", hw_t, 2.0, x + 900, y - 650)
        both = node("GeometryNodeJoinGeometry", x + 250, y)
        neg = m("MULTIPLY", m("ADD", start, sweep, x - 150, y - 500), -1.0, x, y - 500)
        for i, st_ in enumerate((start, neg)):
            arc_ = node("GeometryNodeCurveArc", x + 100, y - 250 * i, mode="RADIUS")
            put(arc_.inputs["Resolution"], 64)
            put(arc_.inputs["Radius"], 1.0)
            put(arc_.inputs["Start Angle"], st_)
            put(arc_.inputs["Sweep Angle"], sweep)
            put(both.inputs[0], arc_.outputs["Curve"])
        cm_ = node("GeometryNodeCurveToMesh", x + 400, y)
        put(cm_.inputs["Curve"], both.outputs[0])
        put(cm_.inputs["Profile Curve"], prof.outputs[0])
        put(cm_.inputs["Fill Caps"], True)
        return on_ring(cm_.outputs[0], rad, lambda z: m("MULTIPLY", width, 0.5, x + 550, y - 300), x + 600, y)

    def radial(r_in, r_out, x, y):
        """Радиус вершины ленты: внутренняя сторона профиля — r_in, наружная — r_out (от Ri)."""
        return m("ADD", ri, m("ADD", m("MULTIPLY", outer, m("SUBTRACT", r_out, r_in, x, y), x + 150, y), r_in, x + 300, y), x + 450, y)

    # нижний конец полосы: лента и язык доходят до края последнего стержня — торец = дуга стержня +
    # радиальный срез. Угол = Rod Radius / радиус центра последнего стержня (самый близкий к оси, Min)
    ars = node("GeometryNodeAttributeStatistic", 1000, -4700, domain="POINT")
    put(ars.inputs["Geometry"], cpts)
    put(ars.inputs[2], m("SQRT", m("ADD", m("MULTIPLY", gx, gx, 700, -4700), m("MULTIPLY", gz, gz, 700, -4800), 850, -4750), None, 900, -4750))
    ext_e = m("DIVIDE", I("Rod Radius"), m("MAXIMUM", ars.outputs["Min"], 1.0, 1100, -4750), 1200, -4750)
    span = m("MAXIMUM", m("SUBTRACT", a_end, I("Link Start"), 1100, -4400), 0.001, 1250, -4400)
    # паз ступенькой: полоса лежит на полке на глубине Groove Depth под поверхностью шинки (ширина
    # Center Width), сквозь до выборки идёт только язык уже на Ledge Width с каждой стороны
    # торцы стержней полосы лежат на y = ±Center Width/2: лента уже на 0.02, оболочка шире на 0.1,
    # чтобы их боковые грани не совпадали (совпадение даёт обрывки нулевого объёма); низ ленты на 0.1
    # глубже полки — полку задаёт только оболочка
    # Groove Wall Angle: стенки паза от полки до поверхности наклонены, Center Width — ширина на
    # поверхности (видимая полоса не меняется); над поверхностью всё вертикально. Поэтому лента,
    # оболочка и щель — по две части: наклонная (полка → поверхность + 0.02) и вертикальная (выше)
    seat_r = m("SUBTRACT", th, I("Groove Depth"), 1700, -4800)
    w_band = m("SUBTRACT", I("Center Width"), 0.02, 1300, -4300)
    # две части ленты — отдельными операндами (перекрытия внутри одного операнда Manifold не склеивает)
    band = []
    # у шатона ниже поверхности полоса начинается от центра первого стержня (оболочку режет там же,
    # лента заходит на 0.03 мм дальше — торцы не совпадают): скрытого выступа под стержнем нет
    bd = m("DIVIDE", 0.03, m("ADD", ri, 1.0, 950, -4350), 1100, -4350)
    band.append(band_mesh(m("SUBTRACT", I("Link Start"), bd, 1250, -4400), m("ADD", m("ADD", span, ext_e, 1150, -4450), bd, 1300, -4500),
                                  radial(m("SUBTRACT", seat_r, 0.1, 1850, -4750), m("ADD", th, 0.02, 1900, -4700), 2000, -4700),
                                  1500, -4200, width=w_band, tilt=True))
    # верхняя часть ленты (заполняет низины между стержнями) — между центрами крайних стержней
    b_in = m("DIVIDE", 0.03, m("ADD", ri, 1.0, 950, -4900), 1100, -4900)
    band.append(band_mesh(m("ADD", I("Link Start"), b_in, 1250, -4850),
                                  m("MAXIMUM", m("SUBTRACT", span, m("MULTIPLY", b_in, 2.0, 1250, -5000), 1400, -4950), 0.001, 1450, -4950),
                                  radial(m("SUBTRACT", th, 0.1, 1850, -5050), m("ADD", th, 0.3, 1900, -5050), 2000, -5050),
                                  1500, -4900, width=w_band))
    # ширина полки (на глубине Groove Depth) с учётом наклона — от неё считается язык
    seat_w = m("SUBTRACT", I("Center Width"), m("MULTIPLY", m("MULTIPLY", I("Groove Depth"), tan_g, 1150, -6200), 2.0, 1300, -6200), 1450, -6200)
    tongue_w = m("SUBTRACT", seat_w, m("MULTIPLY", I("Ledge Width"), 2.0, 1300, -6100), 1450, -6100)
    # язык короче нижней ленты на 0.03 мм с обоих концов: торцы не совпадают с торцом ленты
    t_d = m("DIVIDE", 0.03, m("ADD", ri, 1.0, 950, -6000), 1100, -6000)
    tongue = band_mesh(m("ADD", I("Link Start"), t_d, 1250, -5950),
                       m("MAXIMUM", m("SUBTRACT", m("ADD", span, ext_e, 1150, -6050), m("MULTIPLY", t_d, 2.0, 1150, -6100), 1250, -6050), 0.001, 1350, -6050), radial(m("SUBTRACT", depth, 0.2, 1700, -6200), m("ADD", seat_r, 0.05, 1700, -6300), 2000, -6200),
                       1500, -6000, width=tongue_w)
    # Tongue выкл. (по умолчанию) — простой прямоугольный паз глубиной Groove Depth, без языка
    tongue = gate(tongue, m("MULTIPLY", m("GREATER_THAN", tongue_w, 0.05, 1600, -6400), I("Tongue"), 1750, -6400), 2400, -6000)
    # оболочка полосы: всё, что выше полки — стержни полосы не уходят ниже полки; язык добавляется
    # ПОСЛЕ пересечения (если язык и в оболочке, и в полосе, его стенки совпадают → обрывки)
    env_ext = m("DIVIDE", m("ADD", I("Rod Radius"), 0.3, 950, -6700), m("ADD", ri, 1.0, 950, -6800), 1100, -6750)
    w_env = m("ADD", I("Center Width"), 0.1, 1300, -7000)
    env_top = node("GeometryNodeMeshBoolean", 2700, -6800, operation="UNION", solver="MANIFOLD")
    # у шатона полоса срезана радиальной плоскостью через центр первого стержня (Link Start): над
    # поверхностью — ровно по Link Start, ниже — на 0.06 мм дальше (торцы частей не совпадают)
    bd2 = m("MULTIPLY", bd, 2.0, 1100, -6650)
    put(env_top.inputs["Mesh 2"], band_mesh(m("ADD", I("Link Start"), bd2, 1200, -6650), m("SUBTRACT", m("ADD", span, env_ext, 1300, -6800), bd2, 1400, -6800),
                                            radial(seat_r, m("ADD", th, 0.02, 1900, -6900), 2000, -6900), 1500, -6700,
                                            width=w_env, tilt=True))
    # вертикальная часть оболочки длиннее наклонной: торцы не совпадают
    env_ext2 = m("ADD", env_ext, m("DIVIDE", 0.05, m("ADD", ri, 1.0, 950, -7200), 1100, -7200), 1250, -7200)
    put(env_top.inputs["Mesh 2"], band_mesh(I("Link Start"), m("ADD", span, env_ext2, 1300, -7350),
                                            radial(th, m("ADD", th, 3.0, 1900, -7400), 2000, -7400), 1500, -7300,
                                            width=w_env))
    env_top = env_top.outputs[0]
    # щель в белых стержнях над шинкой по ширине полосы (между центрами крайних стержней полосы):
    # белый стержень не выглядывает между стержнями полосы
    # ниже поверхности щель наклонная (как стенка паза), выше — вертикальная шириной Center Width
    # щель уже полосы на 0.06: её стенки не совпадают с торцами стержней полосы (их вычитает gold_cut)
    w_slot = m("SUBTRACT", I("Center Width"), 0.06, 1300, -5450)
    slot = []
    slot.append(band_mesh(I("Link Start"), span, radial(m("SUBTRACT", th, 0.1, 1900, -5300), m("ADD", th, 0.02, 1900, -5400), 2000, -5300),
                                  1500, -5200, width=w_slot, tilt=True))
    s_in = m("DIVIDE", 0.03, m("ADD", ri, 1.0, 950, -5600), 1100, -5600)
    slot.append(band_mesh(m("ADD", I("Link Start"), s_in, 1250, -5550),
                                  m("SUBTRACT", span, m("MULTIPLY", s_in, 2.0, 1250, -5650), 1400, -5600),
                                  radial(th, m("ADD", th, 3.0, 1900, -5700), 2000, -5700), 1500, -5600, width=w_slot))

    links_on = I("Links")
    uni = node("GeometryNodeMeshBoolean", 3100, 300, operation="UNION", solver="MANIFOLD")
    put(uni.inputs["Mesh 2"], gate(split(white, 3000, -2400), links_on, 3100, -2400))
    put(uni.inputs["Mesh 2"], hull.outputs[0])
    put(uni.inputs["Mesh 2"], shank)

    # --- катеры: выборка, гнездо площадки, окно под камень
    pocket = box(I("Pocket Size"), I("Pocket Size"), m("SUBTRACT", ztop, I("Pocket Depth"), 1000, -200),
                 m("ADD", ztop, 1.0, 1000, -250), 1300, -200)
    window = box(I("Window"), I("Window"), m("SUBTRACT", ri, 0.5, 1000, -500),
                 m("ADD", ztop, 1.0, 1000, -550), 1300, -500)
    cav_g = gate(cav, I("Cavity"), 2600, -1500)

    # полоса: стержни склеить между собой, вычесть выборку
    cu0 = node("GeometryNodeMeshBoolean", 3000, -3600, operation="UNION", solver="MANIFOLD")
    for b_ in band:
        put(cu0.inputs["Mesh 2"], b_)
    put(cu0.inputs["Mesh 2"], split(center, 2900, -3600))
    cu_i = node("GeometryNodeMeshBoolean", 3100, -3700, operation="INTERSECT", solver="MANIFOLD")
    put(cu_i.inputs["Mesh 2"], env_top)
    put(cu_i.inputs["Mesh 2"], cu0.outputs[0])
    cu = node("GeometryNodeMeshBoolean", 3150, -3600, operation="UNION", solver="MANIFOLD")
    put(cu.inputs["Mesh 2"], cu_i.outputs[0])
    put(cu.inputs["Mesh 2"], tongue)
    cd = node("GeometryNodeMeshBoolean", 3300, -3600, operation="DIFFERENCE", solver="MANIFOLD")
    put(cd.inputs["Mesh 1"], cu.outputs[0])
    put(cd.inputs["Mesh 2"], cav_g)
    gold = gate(cd.outputs[0], links_on, 3450, -3400)
    # из белого вычитается полоса ДО выборки (она уходит на 0.2 мм ниже потолка выборки): иначе низ
    # полосы и потолок выборки совпадают и в белом остаются обрывки-плёнки на потолке
    gold_cut = gate(cu.outputs[0], links_on, 3450, -3300)
    cmat = node("GeometryNodeSetMaterial", 3600, -3600)
    put(cmat.inputs["Geometry"], gold)
    put(cmat.inputs["Material"], I("Center Material"))

    # боковины: плоскость y = ±H(z) (с изломом на высоте, где ширина доходит до Width Top) —
    # катер-брусок за плоскостью срезает и шинку, и торцы стержней, и низ пирамиды
    z_k = m("SUBTRACT", m("DIVIDE", m("SUBTRACT", I("Width Top"), I("Width Bottom"), 1700, 1700),
                          m("MAXIMUM", m("MULTIPLY", tan_t, 2.0, 1700, 1600), 1e-6, 1850, 1600), 2000, 1700),
            m("ADD", ri, I("Bottom Thickness"), 2000, 1600), 2150, 1700)
    z_k = m("MINIMUM", m("MAXIMUM", z_k, -49.0, 2300, 1700), 49.0, 2450, 1700)

    def side_cutter(sign, x, y):
        c = node("GeometryNodeMeshCube", x, y)
        put(c.inputs["Size"], (100.0, 2.0, 100.0))
        put(c.inputs["Vertices Z"], 3)
        cx_, cy_, cz_ = sep(node("GeometryNodeInputPosition", x, y - 200).outputs[0], x + 150, y - 200)
        # средний слой — на высоту излома
        nz = m("ADD", m("MULTIPLY", m("COMPARE", cz_, 0.0, x + 300, y - 300), m("SUBTRACT", z_k, cz_, x + 300, y - 400), x + 450, y - 300), cz_, x + 600, y - 300)
        hw = half_width(nz, x + 300, y - 600)
        # грань со стороны кольца (y = -1 у правого) -> sign * H(z); дальняя — sign * 30
        near = m("LESS_THAN", m("MULTIPLY", cy_, sign, x + 300, y - 800), 0.0, x + 450, y - 800)
        ny = m("MULTIPLY", m("ADD", m("MULTIPLY", near, m("SUBTRACT", hw, 30.0, x + 600, y - 700), x + 750, y - 750), 30.0, x + 900, y - 750), sign, x + 1050, y - 750)
        return set_pos(c.outputs["Mesh"], xyz(cx_, ny, nz, x + 1200, y - 300), x + 1350, y)

    pocket = box(I("Pocket Size"), I("Pocket Size"), m("SUBTRACT", ztop, I("Pocket Depth"), 1000, -200),
                 m("ADD", ztop, 1.0, 1000, -250), 1300, -200)
    window = box(I("Window"), I("Window"), m("SUBTRACT", ri, 0.5, 1000, -500),
                 m("ADD", ztop, 1.0, 1000, -550), 1300, -500)
    cutters = [cav_g,
               gate(pocket, m("GREATER_THAN", m("MINIMUM", I("Pocket Size"), I("Pocket Depth"), 1450, -300), 0.0, 1550, -300), 1600, -200),
               gate(window, m("GREATER_THAN", I("Window"), 0.0, 1550, -600), 1600, -500),
               side_cutter(1.0, 1700, 2600), side_cutter(-1.0, 1700, 3600),
               gate(slot[0], links_on, 3000, -5200), gate(slot[1], links_on, 3000, -5350),
               gold_cut]   # паз под полосу: полоса и белый металл не занимают один объём
    boo = node("GeometryNodeMeshBoolean", 3300, 0, operation="DIFFERENCE", solver="MANIFOLD")
    put(boo.inputs["Mesh 1"], uni.outputs[0])
    for c in reversed(cutters):
        put(boo.inputs["Mesh 2"], c)
    body = node("GeometryNodeSetMaterial", 3500, 0)
    put(body.inputs["Geometry"], boo.outputs[0])
    put(body.inputs["Material"], I("Material"))

    out = node("GeometryNodeJoinGeometry", 3800, 0)
    put(out.inputs[0], cmat.outputs[0])
    put(out.inputs[0], body.outputs[0])
    clean = node("GeometryNodeRemoveAttribute", 3950, 0)
    put(clean.inputs["Geometry"], out.outputs[0])
    clean.inputs["Name"].default_value = "_rr_rod"
    put(go.inputs[0], clean.outputs[0])
    return ng


def setup(name="RolexGN", collection="RolexGN", location=(30, 0, 0)):
    """Объект с модификатором группы (и Smooth by Angle, если есть в файле)."""
    ng = build_group()
    coll = bpy.data.collections.get(collection)
    if coll is None:
        coll = bpy.data.collections.new(collection)
        bpy.context.scene.collection.children.link(coll)
    obj = bpy.data.objects.get(name)
    if obj is None:
        obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        coll.objects.link(obj)
        obj.location = location
    md = next((m for m in obj.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        md = obj.modifiers.new(GROUP_NAME, "NODES")
        md.node_group = ng
        ids = {it.name: it.identifier for it in ng.interface.items_tree if it.item_type == "SOCKET"}
        for sock, mat in DEFAULT_MATERIALS.items():
            if mat in bpy.data.materials:
                getattr(md.properties.inputs, ids[sock]).value = bpy.data.materials[mat]
        sba = bpy.data.node_groups.get("Smooth by Angle")
        if sba:
            s = obj.modifiers.new("Smooth by Angle", "NODES")
            s.node_group = sba
    obj.update_tag()
    print("My_Rolex_Ring ready on", obj.name)
    return obj


def main():
    return setup()


if __name__ == "__main__":
    main()
