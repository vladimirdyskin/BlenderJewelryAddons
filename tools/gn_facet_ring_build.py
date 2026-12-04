"""
My_Facet_Ring — гранёное обручальное кольцо: снаружи плоские ромбы и треугольники, внутри цилиндр.

Ось кольца по Y, центр в origin, первый ромб сверху (+Z). Один замкнутый меш без Boolean.

Интерфейс:
    Inner Diameter — внутренний диаметр
    Thickness      — толщина: от внутренней поверхности до центра ромба (и до вершин на краях)
    Width          — ширина кольца по Y
    Segment Size   — длина ромба по окружности; число сегментов подбирается под неё (целое),
                     поэтому реальная длина чуть отличается

Геометрия (Ri — внутренний радиус, Rf = Ri + Thickness, N — число сегментов, a = pi / N,
шаг 2a, H = Width / 2):
    F_i, B_i — вершины на краях (y = +H / -H), угол i * 2a, радиус Rf
    M_i      — вершины гребня посередине (y = 0), угол (i + 1/2) * 2a, радиус Rm = Rf / cos a
    ромб        M_(i-1), B_i, M_i, F_i — плоский, касается цилиндра Rf в своём центре
    треугольник F_i, F_(i+1), M_i (и такой же с B) — наклонён от гребня к краю
    край — N-угольник с вершинами F, середина его стороны на радиусе Rf cos a (самое тонкое место)
    N = round(pi / atan(Segment Size / 2 Rf)): тогда длина ромба M_(i-1) M_i = 2 Rf tan a = Segment Size.
    N не меньше, чем нужно, чтобы на краю осталось RIM_MIN * Thickness металла.
Сетка:
    Grid (N * STEPS + 1) x 4 — боковины и внутренний цилиндр: строки край / внутр. / внутр. / край,
        столбцы по кругу, STEPS на сегмент; точки края лежат на стороне N-угольника.
    Ромбы — N четырёхугольников, треугольники — 2N многоугольников (вершина M и STEPS + 1 точек
        стороны, чтобы совпасть с боковиной без T-стыков). Вершины ставятся формулой по индексу,
        совпавшие сливает Merge by Distance. Все грани плоские.
Точки края и боковин считаются одной и той же цепочкой узлов (rim), углы — от номера сегмента
по модулю N: совпадающие вершины получаются бит в бит, шов не расходится на больших диаметрах.
Внутренние грани гладкие, остальные острые.

Скрипт идемпотентен: группа пересобирается на месте, сокеты только добавляются.
"""

import math
import bpy

GROUP_NAME = "My_Facet_Ring"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset
STEPS = 12           # столбцов на сегмент (гладкость внутреннего цилиндра)
MERGE_DIST = 1e-5
RIM_MIN = 0.15       # минимум металла на краю (середина стороны), доля от Thickness

# (имя, тип, default, min, max)
SOCKETS = [
    ("Inner Diameter", "NodeSocketFloat", 17.0, 1.0, 200.0),
    ("Thickness", "NodeSocketFloat", 1.2, 0.05, 50.0),
    ("Width", "NodeSocketFloat", 5.0, 0.05, 50.0),
    ("Segment Size", "NodeSocketFloat", 7.0, 0.5, 200.0),
]

SECTIONS = ["Sizes", "Sides + inner", "Rhombi", "Triangles", "Join"]
DX, DY, GAP = 200.0, 200.0, 150.0


def ensure_interface(ng):
    """Сокеты по именам: недостающие добавить, существующие не трогать.
    Новый сокет на уже существующем модификаторе в 5.2 получает 0, а не default — проставляем."""
    names = {(it.name, it.in_out) for it in ng.interface.items_tree if it.item_type == "SOCKET"}
    added = []
    for name, kind, default, mn, mx in SOCKETS:
        if (name, "INPUT") in names:
            continue
        s = ng.interface.new_socket(name, in_out="INPUT", socket_type=kind)
        s.default_value = default
        s.min_value = mn
        s.max_value = mx
        added.append((s.identifier, default))
    if ("Geometry", "OUTPUT") not in names:
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for obj in bpy.data.objects:
        for md in obj.modifiers:
            if md.type == "NODES" and md.node_group == ng:
                for ident, default in added:
                    getattr(md.properties.inputs, ident).value = default


def layout(ng, owner):
    """Раскладка: столбец — глубина узла в графе, полоса — раздел; раздел обведён фреймом."""
    depth = {}

    def d(nd):
        if nd.name not in depth:
            depth[nd.name] = 0
            depth[nd.name] = max([d(l.from_node) + 1 for s in nd.inputs for l in s.links], default=0)
        return depth[nd.name]

    for nd in ng.nodes:
        d(nd)
    # источники без входов (Index, Position, примитивы) — вплотную к первому потребителю
    for nd in ng.nodes:
        if depth[nd.name] == 0 and nd.bl_idname != "NodeGroupInput":
            users = [depth[l.to_node.name] for s in nd.outputs for l in s.links]
            if users:
                depth[nd.name] = min(users) - 1
    y0 = 0.0
    for name in SECTIONS:
        cols = {}
        for nd in ng.nodes:
            if owner.get(nd.name) == name:
                cols.setdefault(depth[nd.name], []).append(nd)
        if not cols:
            continue
        frame = ng.nodes.new("NodeFrame")
        frame.label = name
        for dx, col in cols.items():
            for i, nd in enumerate(col):
                nd.parent = frame
                nd.location_absolute = (dx * DX, y0 - i * DY)
        y0 -= max(len(col) for col in cols.values()) * DY + GAP


def build_group(name=GROUP_NAME):
    """Собрать (или пересобрать) node group. Возвращает готовую группу."""
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.nodes.clear()
    ensure_interface(ng)
    ng.is_modifier = True

    owner = {}
    current = [SECTIONS[0]]

    def node(kind, **props):
        nd = ng.nodes.new(kind)
        owner[nd.name] = current[0]
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def put(sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            ng.links.new(v, sock)
        else:
            sock.default_value = v

    def fmath(op, a, b=None):
        nd = node("ShaderNodeMath", operation=op)
        put(nd.inputs[0], a)
        if b is not None:
            put(nd.inputs[1], b)
        return nd.outputs[0]

    def imath(op, a, b):
        nd = node("FunctionNodeIntegerMath", operation=op)
        put(nd.inputs[0], a)
        put(nd.inputs[1], b)
        return nd.outputs[0]

    def switch(cond, no, yes):
        nd = node("GeometryNodeSwitch", input_type="FLOAT")
        put(nd.inputs["Switch"], cond)
        put(nd.inputs["False"], no)
        put(nd.inputs["True"], yes)
        return nd.outputs[0]

    def pick(index, values, kind="FLOAT"):
        """Index Switch по номеру вершины."""
        nd = node("GeometryNodeIndexSwitch", data_type=kind)
        while len(nd.index_switch_items) < len(values):
            nd.index_switch_items.new()
        put(nd.inputs["Index"], index)
        for i, v in enumerate(values):
            put(nd.inputs[i + 1], v)
        return nd.outputs[0]

    def chain(geo, kind, sock="Geometry", **props):
        """Узел с одним геометрическим входом, возвращает сам узел."""
        nd = node(kind, **props)
        ng.links.new(geo, nd.inputs[sock])
        return nd

    def join(*geos):
        nd = node("GeometryNodeJoinGeometry")
        for geo in geos:
            ng.links.new(geo, nd.inputs[0])
        return nd.outputs[0]

    def polar(theta, rho, y):
        """Точка кольца: угол от +Z к +X вокруг оси Y, радиус, координата по оси."""
        nd = node("ShaderNodeCombineXYZ")
        put(nd.inputs[0], fmath("MULTIPLY", rho, fmath("SINE", theta)))
        put(nd.inputs[1], y)
        put(nd.inputs[2], fmath("MULTIPLY", rho, fmath("COSINE", theta)))
        return nd.outputs[0]

    def set_position(geo, pos):
        nd = chain(geo, "GeometryNodeSetPosition")
        ng.links.new(pos, nd.inputs["Position"])
        return nd.outputs[0]

    # --- размеры ---
    g = node("NodeGroupInput").outputs
    ri = fmath("MULTIPLY", g["Inner Diameter"], 0.5)
    rf = fmath("ADD", ri, g["Thickness"])
    wh = fmath("MULTIPLY", g["Width"], 0.5)
    wh_neg = fmath("MULTIPLY", wh, -1.0)
    # длина ромба 2 Rf tan(pi / N) = Segment Size
    n_auto = fmath("ROUND", fmath("DIVIDE", math.pi,
                                  fmath("ARCTANGENT", fmath("DIVIDE", fmath("MULTIPLY", g["Segment Size"], 0.5), rf))))
    # на краю (середина стороны, радиус Rf cos a) остаётся не меньше RIM_MIN * Thickness
    n_min = fmath("CEIL", fmath("DIVIDE", math.pi, fmath("ARCCOSINE", fmath(
        "DIVIDE", fmath("ADD", ri, fmath("MULTIPLY", g["Thickness"], RIM_MIN)), rf))))
    n = fmath("MAXIMUM", fmath("MAXIMUM", n_auto, n_min), 3.0)
    half = fmath("DIVIDE", math.pi, n)                                  # a — половина угла сегмента
    step = fmath("MULTIPLY", half, 2.0)
    cos_h = fmath("COSINE", half)
    rm = fmath("DIVIDE", rf, cos_h)                                     # радиус вершин гребня M
    ra = fmath("MULTIPLY", rf, cos_h)                                   # радиус середины стороны края

    def rim(gc):
        """Точка края по сквозному номеру столбца (STEPS на сегмент): угол и радиус на стороне F_i F_(i+1)."""
        i = imath("MODULO", imath("DIVIDE_FLOOR", gc, STEPS), n)
        frac = fmath("DIVIDE", imath("MODULO", gc, STEPS), float(STEPS))
        theta = fmath("MULTIPLY", fmath("ADD", i, frac), step)
        rho = fmath("DIVIDE", ra, fmath("COSINE", fmath("MULTIPLY", fmath("SUBTRACT", frac, 0.5), step)))
        return theta, rho

    def mid_theta(seg):
        return fmath("MULTIPLY", fmath("ADD", seg, 0.5), step)

    # --- боковины и внутренний цилиндр: сетка столбцы × 4 строки ---
    current[0] = "Sides + inner"
    cols = imath("MULTIPLY", n, STEPS)
    grid = node("GeometryNodeMeshGrid")
    put(grid.inputs["Size X"], cols)                    # шаг сетки 1: x — номер столбца, y — номер строки
    grid.inputs["Size Y"].default_value = 3.0
    put(grid.inputs["Vertices X"], imath("ADD", cols, 1))
    grid.inputs["Vertices Y"].default_value = 4
    sep = node("ShaderNodeSeparateXYZ")
    ng.links.new(node("GeometryNodeInputPosition").outputs[0], sep.inputs[0])
    gy_abs = fmath("ABSOLUTE", sep.outputs["Y"])        # 1.5 — строки края, 0.5 — внутренние
    th_t, rho_rim = rim(fmath("ROUND", fmath("ADD", sep.outputs["X"], fmath("MULTIPLY", cols, 0.5))))
    # гладкий только внутренний цилиндр (центр грани средней полосы — y = 0)
    smooth = chain(grid.outputs["Mesh"], "GeometryNodeSetShadeSmooth", "Mesh", domain="FACE")
    put(smooth.inputs["Shade Smooth"], fmath("LESS_THAN", gy_abs, 0.5))
    # строки идут от +H к -H: так нормали наружу
    tube = set_position(smooth.outputs["Mesh"], polar(
        th_t, switch(fmath("GREATER_THAN", gy_abs, 1.0), ri, rho_rim),
        fmath("MULTIPLY", fmath("SIGN", sep.outputs["Y"]), wh_neg)))

    def ngons(verts):
        """N многоугольников по verts вершин: геометрия, номер сегмента, номер вершины в обходе."""
        circ = node("GeometryNodeMeshCircle", fill_type="NGON")
        circ.inputs["Vertices"].default_value = verts
        pts = node("GeometryNodePoints")
        put(pts.inputs["Count"], n)
        inst = chain(pts.outputs[0], "GeometryNodeInstanceOnPoints", "Points")
        ng.links.new(circ.outputs["Mesh"], inst.inputs["Instance"])
        real = chain(inst.outputs[0], "GeometryNodeRealizeInstances")
        idx = node("GeometryNodeInputIndex").outputs[0]
        return real.outputs[0], imath("DIVIDE_FLOOR", idx, verts), imath("MODULO", idx, verts)

    # --- ромбы: M_(i-1), B_i, M_i, F_i ---
    current[0] = "Rhombi"
    geo, seg, c = ngons(4)
    prev = imath("MODULO", imath("ADD", imath("SUBTRACT", seg, 1), n), n)
    th_m = mid_theta(pick(c, [prev, seg, seg, seg], "INT"))
    th_f, rho_f = rim(imath("MULTIPLY", seg, STEPS))
    rhombi = set_position(geo, polar(pick(c, [th_m, th_f, th_m, th_f]), pick(c, [rm, rho_f, rm, rho_f]),
                                     pick(c, [0.0, wh_neg, 0.0, wh])))

    # --- треугольники: M_i и сторона края от F_(i+1) к F_i; задняя сторона — зеркало ---
    current[0] = "Triangles"
    geo, seg, c = ngons(STEPS + 2)
    th_r, rho_r = rim(imath("SUBTRACT", imath("ADD", imath("MULTIPLY", seg, STEPS), STEPS + 1), c))
    apex = node("FunctionNodeCompare", data_type="INT", operation="EQUAL")
    put([s for s in apex.inputs if s.enabled][0], c)    # одноимённые A/B под разные типы — активные
    apex = apex.outputs[0]
    front = set_position(geo, polar(switch(apex, th_r, mid_theta(seg)), switch(apex, rho_r, rm),
                                    switch(apex, wh, 0.0)))
    mirror = chain(front, "GeometryNodeTransform")
    mirror.inputs["Scale"].default_value = (1.0, -1.0, 1.0)
    back = chain(mirror.outputs[0], "GeometryNodeFlipFaces", "Mesh").outputs[0]

    # --- сборка ---
    current[0] = "Join"
    flat = chain(join(rhombi, front, back), "GeometryNodeSetShadeSmooth", "Mesh", domain="FACE")
    flat.inputs["Shade Smooth"].default_value = False
    merge = chain(join(tube, flat.outputs["Mesh"]), "GeometryNodeMergeByDistance")
    merge.inputs["Distance"].default_value = MERGE_DIST
    ng.links.new(merge.outputs["Geometry"], node("NodeGroupOutput").inputs["Geometry"])

    layout(ng, owner)
    print("Node group '%s' rebuilt: %d nodes" % (name, len(ng.nodes)))
    return ng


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
