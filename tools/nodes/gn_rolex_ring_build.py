"""
My_Rolex_Ring — мужское кольцо «Rolex»: сужающаяся шинка, шатон, выборка внутри, звенья браслета.

Ось кольца по Y, центр в origin, шатон сверху (+Z). Угол theta отсчитывается от +Z
(0 — шатон, ±pi — низ шинки), t = |theta| / pi.

Этап 1 — шинка и выборка (без Boolean у шинки, выборка вычитается Mesh Boolean Manifold).

Шинка — труба Curve to Mesh (путь — окружность, профиль — квадрат), вершины положены формулой:
    Ri = Inner Diameter / 2
    T(t)  = Bottom Thickness + (Top Thickness - Bottom Thickness) * F(t),  F — Float Curve
            «Thickness Profile» (1 сверху, 0 снизу), форму можно править мышью
    внутренняя вершина на Ri, наружная на Ri + T
    половина ширины H(z) = min(Width Top, Width Bottom + 2 (z + Ri + Bottom Thickness) tan(Taper)) / 2
            — боковины плоские: ширина линейна по высоте z, низ шинки = Width Bottom
    сверху площадка: наружная поверхность обрезана плоскостью z = Ri + Top Flat (под пирамиду шатона),
    толщина T дальше везде = min(T, (Ri + Top Flat) / cos(theta) - Ri)
Выборка — канал на внутренней стороне шинки, дуга |theta| <= Cavity Angle:
    глубина от пальца min(Cavity Depth, T - Cavity Wall), бортики Side Wall: половина ширины H(z) - Side Wall.

Шатон — усечённая пирамида: основание = площадка (Bounding Box вершин шинки на z = Ri + Top Flat),
верх — квадрат Head Top на высоте Head Height над площадкой; Convex Hull, объединяется с шинкой
Mesh Boolean Union (Manifold). Сверху гнездо Pocket Size × Pocket Depth под пластину с камнем,
насквозь до выборки — окно Window. Выборка, гнездо и окно вычитаются одним Mesh Boolean.

Скрипт идемпотентен: группа пересобирается на месте, сокеты только добавляются.
"""

import math
import bpy

GROUP_NAME = "My_Rolex_Ring"
RES = 360          # сегментов шинки по окружности

# (имя, тип, default, min, max, subtype)
SOCKETS = [
    ("Inner Diameter", "NodeSocketFloat", 18.14, 1.0, 100.0, "DISTANCE"),
    ("Bottom Thickness", "NodeSocketFloat", 0.94, 0.1, 20.0, "DISTANCE"),
    ("Top Thickness", "NodeSocketFloat", 4.1, 0.1, 30.0, "DISTANCE"),
    ("Top Flat", "NodeSocketFloat", 1.8, 0.05, 20.0, "DISTANCE"),
    ("Head Height", "NodeSocketFloat", 1.5, 0.0, 20.0, "DISTANCE"),
    ("Head Top", "NodeSocketFloat", 8.88, 0.1, 50.0, "DISTANCE"),
    ("Pocket Size", "NodeSocketFloat", 8.14, 0.0, 50.0, "DISTANCE"),
    ("Pocket Depth", "NodeSocketFloat", 1.65, 0.0, 20.0, "DISTANCE"),
    ("Window", "NodeSocketFloat", 5.52, 0.0, 50.0, "DISTANCE"),
    ("Width Bottom", "NodeSocketFloat", 5.68, 0.1, 50.0, "DISTANCE"),
    ("Width Top", "NodeSocketFloat", 12.76, 0.1, 50.0, "DISTANCE"),
    ("Taper", "NodeSocketFloat", math.radians(9.5), 0.0, math.radians(80), "ANGLE"),
    ("Cavity", "NodeSocketBool", True, None, None, None),
    ("Side Wall", "NodeSocketFloat", 1.1, 0.05, 20.0, "DISTANCE"),
    ("Cavity Depth", "NodeSocketFloat", 1.8, 0.0, 20.0, "DISTANCE"),
    ("Cavity Wall", "NodeSocketFloat", 0.3, 0.0, 20.0, "DISTANCE"),
    ("Cavity Angle", "NodeSocketFloat", math.radians(115), 0.0, math.radians(179), "ANGLE"),
]

# Профиль толщины F(t), снят с исходной модели (RingBase, 2026-12-20)
THICKNESS_PROFILE = [(0.0, 1.0), (0.11, 1.0), (0.167, 0.87), (0.222, 0.70), (0.278, 0.50),
                     (0.333, 0.38), (0.389, 0.27), (0.444, 0.17), (0.5, 0.11), (0.611, 0.06),
                     (0.778, 0.025), (1.0, 0.0)]


def ensure_interface(ng):
    """Сокеты по именам: недостающие добавить, существующие не трогать."""
    names = {(it.name, it.in_out) for it in ng.interface.items_tree if it.item_type == "SOCKET"}
    if ("Geometry", "OUTPUT") not in names:
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    added = []
    for name, kind, default, mn, mx, sub in SOCKETS:
        if (name, "INPUT") in names:
            continue
        s = ng.interface.new_socket(name, in_out="INPUT", socket_type=kind)
        if sub:
            s.subtype = sub
        s.default_value = default
        if mn is not None:
            s.min_value = mn
            s.max_value = mx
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

    gi = node("NodeGroupInput", -2400, 0)
    go = node("NodeGroupOutput", 2600, 0)
    I = lambda n: gi.outputs[n]

    ri = m("MULTIPLY", I("Inner Diameter"), 0.5, -2200, 400)
    tan_t = m("TANGENT", I("Taper"), None, -2200, 300)

    def thickness(theta, x, y):
        """T(theta) по Float Curve."""
        t = m("DIVIDE", m("ABSOLUTE", theta, None, x, y), math.pi, x + 150, y)
        fc = node("ShaderNodeFloatCurve", x + 300, y)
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
        cm.clip_min_y = -1.0
        cm.use_clip = False
        cm.update()
        put(fc.inputs["Value"], t)
        fc.label = "Thickness Profile"
        dt = m("SUBTRACT", I("Top Thickness"), I("Bottom Thickness"), x + 600, y - 150)
        th = m("ADD", m("MULTIPLY", fc.outputs[0], dt, x + 800, y), I("Bottom Thickness"), x + 950, y)
        # плоская площадка сверху: наружная поверхность не выше z = Ri + Top Flat
        cos = m("MAXIMUM", m("COSINE", theta, None, x + 800, y - 300), 0.001, x + 950, y - 300)
        lim = m("SUBTRACT", m("DIVIDE", m("ADD", ri, I("Top Flat"), x + 950, y - 450), cos, x + 1100, y - 300), ri, x + 1250, y - 300)
        return m("MINIMUM", th, lim, x + 1400, y)

    def half_width(z, x, y):
        """H(z): плоские боковины, ширина линейна по z, сверху ограничена Width Top."""
        z0 = m("ADD", z, m("ADD", ri, I("Bottom Thickness"), x, y - 150), x + 150, y)
        w = m("ADD", I("Width Bottom"), m("MULTIPLY", m("MULTIPLY", z0, 2.0, x + 300, y), tan_t, x + 450, y), x + 600, y)
        w = m("MINIMUM", w, I("Width Top"), x + 750, y)
        return m("MULTIPLY", w, 0.5, x + 900, y)

    def ring_positions(geo, x, y, cavity):
        """Положить вершины трубы (путь радиуса 1 в XY, профиль ±0.5) на кольцо."""
        pos = node("GeometryNodeInputPosition", x, y)
        sep = node("ShaderNodeSeparateXYZ", x + 150, y)
        put(sep.inputs[0], pos.outputs[0])
        px, py, pz = sep.outputs
        theta = m("ARCTAN2", py, px, x + 300, y + 200)
        r = m("SQRT", m("ADD", m("MULTIPLY", px, px, x + 300, y), m("MULTIPLY", py, py, x + 300, y - 100), x + 450, y), None, x + 600, y)
        outer = m("GREATER_THAN", r, 1.0, x + 750, y)
        side = m("SIGN", pz, None, x + 750, y - 200)
        th = thickness(theta, x + 300, y + 500)
        if cavity:
            depth = m("MINIMUM", I("Cavity Depth"), m("SUBTRACT", th, I("Cavity Wall"), x + 1300, y + 400), x + 1450, y + 400)
            # внутренняя грань катера — на 0.3 мм внутри пальца, чтобы срез был чистым
            rad = m("ADD", ri, m("SUBTRACT", m("MULTIPLY", outer, m("ADD", depth, 0.3, x + 1600, y + 300), x + 1750, y + 300), 0.3, x + 1900, y + 300), x + 2050, y + 300)
        else:
            rad = m("ADD", ri, m("MULTIPLY", outer, th, x + 1600, y + 300), x + 1750, y + 300)
        nx = m("MULTIPLY", rad, m("SINE", theta, None, x + 1900, y + 100), x + 2200, y + 100)
        nz = m("MULTIPLY", rad, m("COSINE", theta, None, x + 1900, y), x + 2200, y)
        hw = half_width(nz, x + 1300, y - 400)
        if cavity:
            hw = m("SUBTRACT", hw, I("Side Wall"), x + 2250, y - 400)
        ny = m("MULTIPLY", side, hw, x + 2400, y - 300)
        comb = node("ShaderNodeCombineXYZ", x + 2550, y)
        put(comb.inputs[0], nx)
        put(comb.inputs[1], ny)
        put(comb.inputs[2], nz)
        sp = node("GeometryNodeSetPosition", x + 2700, y + 300)
        put(sp.inputs["Geometry"], geo)
        put(sp.inputs["Position"], comb.outputs[0])
        return sp.outputs[0]

    prof = node("GeometryNodeCurvePrimitiveQuadrilateral", -1800, -300)
    put(prof.inputs["Width"], 1.0)
    put(prof.inputs["Height"], 1.0)

    # --- шинка
    circ = node("GeometryNodeCurvePrimitiveCircle", -1800, 0)
    put(circ.inputs["Resolution"], RES)
    put(circ.inputs["Radius"], 1.0)
    c2m = node("GeometryNodeCurveToMesh", -1600, 0)
    put(c2m.inputs["Curve"], circ.outputs[0])
    put(c2m.inputs["Profile Curve"], prof.outputs[0])
    shank = ring_positions(c2m.outputs[0], -1400, 0, cavity=False)

    # --- выборка
    arc = node("GeometryNodeCurveArc", -1800, -1500, mode="RADIUS")
    sweep = m("MULTIPLY", I("Cavity Angle"), 2.0, -2100, -1600)
    f2i = node("FunctionNodeFloatToInt", -1950, -1500)
    put(f2i.inputs[0], m("MULTIPLY", sweep, RES / (2 * math.pi), -2100, -1450))
    put(arc.inputs["Resolution"], f2i.outputs[0])
    put(arc.inputs["Radius"], 1.0)
    put(arc.inputs["Start Angle"], m("MULTIPLY", I("Cavity Angle"), -1.0, -2100, -1700))
    put(arc.inputs["Sweep Angle"], sweep)
    c2m2 = node("GeometryNodeCurveToMesh", -1600, -1500)
    put(c2m2.inputs["Curve"], arc.outputs["Curve"])
    put(c2m2.inputs["Profile Curve"], prof.outputs[0])
    put(c2m2.inputs["Fill Caps"], True)
    cav = ring_positions(c2m2.outputs[0], -1400, -1500, cavity=True)

    # --- шатон: усечённая пирамида на площадке (Convex Hull трёх прямоугольников)
    zf = m("ADD", ri, I("Top Flat"), 200, 900)
    flat_sel = node("GeometryNodeSeparateGeometry", 200, 700, domain="POINT")
    put(flat_sel.inputs["Geometry"], shank)
    pz = node("ShaderNodeSeparateXYZ", 0, 600)
    put(pz.inputs[0], node("GeometryNodeInputPosition", -150, 600).outputs[0])
    put(flat_sel.inputs["Selection"], m("GREATER_THAN", pz.outputs[2], m("SUBTRACT", zf, 0.001, 0, 750), 100, 600))
    bb = node("GeometryNodeBoundBox", 400, 700)
    put(bb.inputs["Geometry"], flat_sel.outputs[0])
    vsub = node("ShaderNodeVectorMath", 600, 750, operation="SUBTRACT")
    put(vsub.inputs[0], bb.outputs["Max"])
    put(vsub.inputs[1], bb.outputs["Min"])
    vmid = node("ShaderNodeVectorMath", 600, 600, operation="MULTIPLY_ADD")
    put(vmid.inputs[0], vsub.outputs[0])
    put(vmid.inputs[1], (0.5, 0.5, 0.5))
    put(vmid.inputs[2], bb.outputs["Min"])
    fsize = node("ShaderNodeSeparateXYZ", 800, 750)
    put(fsize.inputs[0], vsub.outputs[0])
    fmid = node("ShaderNodeSeparateXYZ", 800, 600)
    put(fmid.inputs[0], vmid.outputs[0])

    def rect(sx, sy, cx, cy, cz, x, y):
        """Плоский прямоугольник (Cube высотой 0) — только вершины для Convex Hull."""
        cube = node("GeometryNodeMeshCube", x, y)
        sz = node("ShaderNodeCombineXYZ", x - 150, y)
        put(sz.inputs[0], sx)
        put(sz.inputs[1], sy)
        put(sz.inputs[2], 0.0)
        put(cube.inputs["Size"], sz.outputs[0])
        put(cube.inputs["Vertices X"], 2)
        put(cube.inputs["Vertices Y"], 2)
        put(cube.inputs["Vertices Z"], 2)
        tr = node("GeometryNodeTransform", x + 150, y)
        c = node("ShaderNodeCombineXYZ", x, y - 150)
        put(c.inputs[0], cx)
        put(c.inputs[1], cy)
        put(c.inputs[2], cz)
        put(tr.inputs["Geometry"], cube.outputs[0])
        put(tr.inputs["Translation"], c.outputs[0])
        return tr.outputs[0]

    fx, fy = fsize.outputs[0], fsize.outputs[1]
    cx, cy = fmid.outputs[0], fmid.outputs[1]
    ztop = m("ADD", zf, I("Head Height"), 1000, 900)
    top = rect(I("Head Top"), I("Head Top"), cx, cy, ztop, 1200, 1100)
    base = rect(fx, fy, cx, cy, zf, 1200, 800)
    # нижний прямоугольник чуть уже и ниже площадки — перекрытие с шинкой для Boolean
    low = rect(m("SUBTRACT", fx, 0.2, 1000, 500), m("SUBTRACT", fy, 0.2, 1000, 450), cx, cy,
               m("SUBTRACT", zf, 0.3, 1000, 400), 1200, 500)
    jn = node("GeometryNodeJoinGeometry", 1500, 900)
    for g in (low, base, top):
        put(jn.inputs[0], g)
    hull = node("GeometryNodeConvexHull", 1650, 900)
    put(hull.inputs[0], jn.outputs[0])
    uni = node("GeometryNodeMeshBoolean", 1850, 300, operation="UNION", solver="MANIFOLD")
    put(uni.inputs["Mesh 2"], hull.outputs[0])
    put(uni.inputs["Mesh 2"], shank)

    # --- катеры: выборка, гнездо площадки, окно под камень
    def box(sx, sy, z0, z1, x, y):
        c = node("GeometryNodeMeshCube", x, y)
        sz = node("ShaderNodeCombineXYZ", x - 150, y)
        put(sz.inputs[0], sx)
        put(sz.inputs[1], sy)
        put(sz.inputs[2], m("SUBTRACT", z1, z0, x - 300, y - 100))
        put(c.inputs["Size"], sz.outputs[0])
        tr = node("GeometryNodeTransform", x + 150, y)
        cc = node("ShaderNodeCombineXYZ", x, y - 150)
        put(cc.inputs[0], cx)
        put(cc.inputs[1], cy)
        put(cc.inputs[2], m("MULTIPLY", m("ADD", z0, z1, x - 300, y - 250), 0.5, x - 150, y - 250))
        put(tr.inputs["Geometry"], c.outputs[0])
        put(tr.inputs["Translation"], cc.outputs[0])
        return tr.outputs[0]

    def gate(geo, cond, x, y):
        sw = node("GeometryNodeSwitch", x, y, input_type="GEOMETRY")
        put(sw.inputs["Switch"], cond)
        put(sw.inputs["True"], geo)
        return sw.outputs[0]

    pocket = box(I("Pocket Size"), I("Pocket Size"), m("SUBTRACT", ztop, I("Pocket Depth"), 1000, -200),
                 m("ADD", ztop, 1.0, 1000, -250), 1300, -200)
    window = box(I("Window"), I("Window"), m("SUBTRACT", ri, 0.5, 1000, -500),
                 m("ADD", ztop, 1.0, 1000, -550), 1300, -500)
    cutters = [gate(cav, I("Cavity"), 1600, -900),
               gate(pocket, m("GREATER_THAN", m("MINIMUM", I("Pocket Size"), I("Pocket Depth"), 1450, -300), 0.0, 1550, -300), 1600, -200),
               gate(window, m("GREATER_THAN", I("Window"), 0.0, 1550, -600), 1600, -500)]
    boo = node("GeometryNodeMeshBoolean", 2100, 0, operation="DIFFERENCE", solver="MANIFOLD")
    put(boo.inputs["Mesh 1"], uni.outputs[0])
    for c in reversed(cutters):
        put(boo.inputs["Mesh 2"], c)
    put(go.inputs[0], boo.outputs[0])
    return ng


def setup(name="RolexGN", collection="RolexGN", location=(0, 0, 0)):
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
