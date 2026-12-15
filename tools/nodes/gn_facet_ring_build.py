"""
My_Facet_Ring — гранёное обручальное кольцо: снаружи плоские ромбы и треугольники, внутри цилиндр.
My_Facet_Faces — на отдельном объекте: грани-носители в центрах фасет кольца (под My Instance Face).

Ось кольца по Y, центр в origin, первый ромб сверху (+Z). Один замкнутый меш без Boolean.

Интерфейс My_Facet_Ring:
    Inner Diameter — внутренний диаметр
    Thickness      — толщина: от внутренней поверхности до центра ромба (и до вершин на краях)
    Width          — ширина кольца по Y
    Segment Size   — длина ромба по окружности; число сегментов подбирается под неё (целое),
                     поэтому реальная длина чуть отличается
    Count          — число сегментов; 0 — подобрать по Segment Size, больше 0 — Segment Size не учитывается

Геометрия (Ri — внутренний радиус, Rf = Ri + Thickness, N — число сегментов, a = pi / N,
шаг 2a, H = Width / 2):
    F_i, B_i — вершины на краях (y = +H / -H), угол i * 2a, радиус Rf
    M_i      — вершины гребня посередине (y = 0), угол (i + 1/2) * 2a, радиус Rm = Rf / cos a
    ромб        M_(i-1), B_i, M_i, F_i — плоский, касается цилиндра Rf в своём центре
    треугольник F_i, F_(i+1), M_i (и такой же с B) — наклонён от гребня к краю
    край — N-угольник с вершинами F, середина его стороны на радиусе Ra = Rf cos a (самое тонкое место)
    N = round(pi / atan(Segment Size / 2 Rf)): тогда длина ромба M_(i-1) M_i = 2 Rf tan a = Segment Size.
    N (и заданный Count) не меньше, чем нужно, чтобы на краю осталось RIM_MIN * Thickness металла.
Сетка:
    Grid (N * STEPS + 1) x 4 — боковины и внутренний цилиндр: строки край / внутр. / внутр. / край,
        столбцы по кругу, STEPS на сегмент; точки края лежат на стороне N-угольника.
    Ромбы — N четырёхугольников, треугольники — 2N многоугольников (вершина M и STEPS + 1 точек
        стороны, чтобы совпасть с боковиной без T-стыков). Вершины ставятся формулой по индексу,
        совпавшие сливает Merge by Distance. Все грани плоские.
Точки края и боковин считаются одной и той же цепочкой узлов (rim), углы — от номера сегмента
по модулю N: совпадающие вершины получаются бит в бит, шов не расходится на больших диаметрах.
Внутренние грани гладкие, остальные острые.

Атрибуты на гранях кольца (домен FACE, координаты объекта кольца) — по ним работает My_Facet_Faces:
    facet        — 1 ромб, 2 треугольник со стороны +Y, 3 треугольник со стороны -Y, 0 — не фасета
    facet_center — центр: у ромба геометрический, у треугольника — центр вписанной окружности
    facet_up     — нормаль фасеты наружу
    facet_along  — направление вдоль окружности кольца (лежит в плоскости фасеты)
    facet_r      — радиус вписанной окружности (самый крупный круглый камень)
Номер сегмента фасеты — индекс грани по модулю N (в каждом куске ровно N граней).

My_Facet_Faces (setup_faces(ring)): вход Ring — объект с My_Facet_Ring, Rhombi / Triangles — на каких
фасетах, Face Size — сторона грани-носителя, Offset Z — сдвиг вдоль нормали фасеты (+ наружу). Носитель — квадрат в плоскости фасеты с центром в
facet_center, нормаль facet_up, сторона от первого угла ко второму — facet_along (Face Rotation в
My Instance Face берёт по ней ось X объекта). Расчёт в координатах кольца (Object Info Original),
в конце перенос в свои координаты матрицей Transform у Object Info Relative. Кольцо читается со всеми
его модификаторами: Bevel и Subdivision дробят фасету на грани с теми же атрибутами, поэтому точки
сливаются (Merge by Distance) — на фасету одна грань-носитель.

Скрипт идемпотентен: группы пересобираются на месте, сокеты только добавляются.
"""

import math
import bpy

GROUP_NAME = "My_Facet_Ring"
FACES_GROUP_NAME = "My_Facet_Faces"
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
    ("Count", "NodeSocketInt", 0, 0, 1000),
]
FACES_SOCKETS = [
    ("Ring", "NodeSocketObject", None, None, None),
    ("Rhombi", "NodeSocketBool", True, None, None),
    ("Triangles", "NodeSocketBool", False, None, None),
    ("Face Size", "NodeSocketFloat", 1.0, 0.01, 50.0),
    ("Offset Z", "NodeSocketFloat", 0.0, -50.0, 50.0),
]

DX, DY, GAP = 200.0, 200.0, 150.0


def ensure_interface(ng, sockets):
    """Сокеты по именам: недостающие добавить, существующие не трогать.
    Новый сокет на уже существующем модификаторе в 5.2 получает 0, а не default — проставляем."""
    names = {(it.name, it.in_out) for it in ng.interface.items_tree if it.item_type == "SOCKET"}
    added = []
    for name, kind, default, mn, mx in sockets:
        if (name, "INPUT") in names:
            continue
        s = ng.interface.new_socket(name, in_out="INPUT", socket_type=kind)
        if default is not None:
            s.default_value = default
            added.append((s.identifier, default))
        if mn is not None:
            s.min_value = mn
            s.max_value = mx
    if ("Geometry", "OUTPUT") not in names:
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for obj in bpy.data.objects:
        for md in obj.modifiers:
            if md.type == "NODES" and md.node_group == ng:
                for ident, default in added:
                    getattr(md.properties.inputs, ident).value = default


class Builder:
    """Узлы без координат: раздел запоминается, раскладка — в конце (layout)."""

    def __init__(self, ng, section):
        self.ng = ng
        self.owner = {}
        self.sections = []
        self.section = section

    @property
    def section(self):
        return self._section

    @section.setter
    def section(self, name):
        self._section = name
        if name not in self.sections:
            self.sections.append(name)

    def node(self, kind, **props):
        nd = self.ng.nodes.new(kind)
        self.owner[nd.name] = self.section
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.ng.links.new(a, b)

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.ng.links.new(v, sock)
        else:
            sock.default_value = v

    def fmath(self, op, a, b=None):
        nd = self.node("ShaderNodeMath", operation=op)
        self.put(nd.inputs[0], a)
        if b is not None:
            self.put(nd.inputs[1], b)
        return nd.outputs[0]

    def hyp(self, a, b):
        return self.fmath("SQRT", self.fmath("ADD", self.fmath("POWER", a, 2.0), self.fmath("POWER", b, 2.0)))

    def imath(self, op, a, b):
        nd = self.node("FunctionNodeIntegerMath", operation=op)
        self.put(nd.inputs[0], a)
        self.put(nd.inputs[1], b)
        return nd.outputs[0]

    def switch(self, cond, no, yes):
        nd = self.node("GeometryNodeSwitch", input_type="FLOAT")
        self.put(nd.inputs["Switch"], cond)
        self.put(nd.inputs["False"], no)
        self.put(nd.inputs["True"], yes)
        return nd.outputs[0]

    def pick(self, index, values, kind="FLOAT"):
        """Index Switch по номеру."""
        nd = self.node("GeometryNodeIndexSwitch", data_type=kind)
        while len(nd.index_switch_items) < len(values):
            nd.index_switch_items.new()
        self.put(nd.inputs["Index"], index)
        for i, v in enumerate(values):
            self.put(nd.inputs[i + 1], v)
        return nd.outputs[0]

    def chain(self, geo, kind, sock="Geometry", **props):
        """Узел с одним геометрическим входом, возвращает сам узел."""
        nd = self.node(kind, **props)
        self.ng.links.new(geo, nd.inputs[sock])
        return nd

    def join(self, *geos):
        nd = self.node("GeometryNodeJoinGeometry")
        for geo in geos:
            self.ng.links.new(geo, nd.inputs[0])
        return nd.outputs[0]

    def vec(self, x, y, z):
        nd = self.node("ShaderNodeCombineXYZ")
        for sock, v in zip(nd.inputs, (x, y, z)):
            self.put(sock, v)
        return nd.outputs[0]

    def polar(self, theta, rho, y):
        """Точка кольца: угол от +Z к +X вокруг оси Y, радиус, координата по оси."""
        return self.vec(self.fmath("MULTIPLY", rho, self.fmath("SINE", theta)), y,
                        self.fmath("MULTIPLY", rho, self.fmath("COSINE", theta)))

    def set_position(self, geo, pos):
        nd = self.chain(geo, "GeometryNodeSetPosition")
        self.ng.links.new(pos, nd.inputs["Position"])
        return nd.outputs[0]

    def store(self, geo, name, value, kind):
        """Атрибут на гранях."""
        nd = self.chain(geo, "GeometryNodeStoreNamedAttribute", data_type=kind, domain="FACE")
        nd.inputs["Name"].default_value = name
        self.put(nd.inputs["Value"], value)
        return nd.outputs["Geometry"]

    def named(self, name, kind):
        nd = self.node("GeometryNodeInputNamedAttribute", data_type=kind)
        nd.inputs["Name"].default_value = name
        return nd.outputs["Attribute"]

    def layout(self):
        """Раскладка: столбец — глубина узла в графе, полоса — раздел; раздел обведён фреймом."""
        ng = self.ng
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
        for name in self.sections:
            cols = {}
            for nd in ng.nodes:
                if self.owner.get(nd.name) == name:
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


def new_group(name, sockets):
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.nodes.clear()
    ensure_interface(ng, sockets)
    ng.is_modifier = True
    return ng


def build_group(name=GROUP_NAME):
    """Собрать (или пересобрать) My_Facet_Ring. Возвращает готовую группу."""
    ng = new_group(name, SOCKETS)
    b = Builder(ng, "Sizes")
    fmath, imath, switch, pick = b.fmath, b.imath, b.switch, b.pick

    # --- размеры ---
    g = b.node("NodeGroupInput").outputs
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
    n_pick = switch(fmath("GREATER_THAN", g["Count"], 0.0), n_auto, g["Count"])
    n = fmath("MAXIMUM", fmath("MAXIMUM", n_pick, n_min), 3.0)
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
    b.section = "Sides + inner"
    cols = imath("MULTIPLY", n, STEPS)
    grid = b.node("GeometryNodeMeshGrid")
    b.put(grid.inputs["Size X"], cols)                  # шаг сетки 1: x — номер столбца, y — номер строки
    grid.inputs["Size Y"].default_value = 3.0
    b.put(grid.inputs["Vertices X"], imath("ADD", cols, 1))
    grid.inputs["Vertices Y"].default_value = 4
    sep = b.node("ShaderNodeSeparateXYZ")
    b.link(b.node("GeometryNodeInputPosition").outputs[0], sep.inputs[0])
    gy_abs = fmath("ABSOLUTE", sep.outputs["Y"])        # 1.5 — строки края, 0.5 — внутренние
    th_t, rho_rim = rim(fmath("ROUND", fmath("ADD", sep.outputs["X"], fmath("MULTIPLY", cols, 0.5))))
    # гладкий только внутренний цилиндр (центр грани средней полосы — y = 0)
    smooth = b.chain(grid.outputs["Mesh"], "GeometryNodeSetShadeSmooth", "Mesh", domain="FACE")
    b.put(smooth.inputs["Shade Smooth"], fmath("LESS_THAN", gy_abs, 0.5))
    # строки идут от +H к -H: так нормали наружу
    tube = b.set_position(smooth.outputs["Mesh"], b.polar(
        th_t, switch(fmath("GREATER_THAN", gy_abs, 1.0), ri, rho_rim),
        fmath("MULTIPLY", fmath("SIGN", sep.outputs["Y"]), wh_neg)))

    def ngons(verts):
        """N многоугольников по verts вершин: геометрия, номер сегмента, номер вершины в обходе."""
        circ = b.node("GeometryNodeMeshCircle", fill_type="NGON")
        circ.inputs["Vertices"].default_value = verts
        pts = b.node("GeometryNodePoints")
        b.put(pts.inputs["Count"], n)
        inst = b.chain(pts.outputs[0], "GeometryNodeInstanceOnPoints", "Points")
        b.link(circ.outputs["Mesh"], inst.inputs["Instance"])
        real = b.chain(inst.outputs[0], "GeometryNodeRealizeInstances")
        idx = b.node("GeometryNodeInputIndex").outputs[0]
        return real.outputs[0], imath("DIVIDE_FLOOR", idx, verts), imath("MODULO", idx, verts)

    # --- ромбы: M_(i-1), B_i, M_i, F_i ---
    b.section = "Rhombi"
    geo, seg, c = ngons(4)
    prev = imath("MODULO", imath("ADD", imath("SUBTRACT", seg, 1), n), n)
    th_m = mid_theta(pick(c, [prev, seg, seg, seg], "INT"))
    th_f, rho_f = rim(imath("MULTIPLY", seg, STEPS))
    rhombi = b.set_position(geo, b.polar(pick(c, [th_m, th_f, th_m, th_f]), pick(c, [rm, rho_f, rm, rho_f]),
                                         pick(c, [0.0, wh_neg, 0.0, wh])))
    rhombi = b.store(rhombi, "facet", 1, "INT")

    # --- треугольники: M_i и сторона края от F_(i+1) к F_i; задняя сторона — зеркало ---
    b.section = "Triangles"
    geo, seg, c = ngons(STEPS + 2)
    th_r, rho_r = rim(imath("SUBTRACT", imath("ADD", imath("MULTIPLY", seg, STEPS), STEPS + 1), c))
    apex = b.node("FunctionNodeCompare", data_type="INT", operation="EQUAL")
    b.put([s for s in apex.inputs if s.enabled][0], c)  # одноимённые A/B под разные типы — активные
    apex = apex.outputs[0]
    front = b.set_position(geo, b.polar(switch(apex, th_r, mid_theta(seg)), switch(apex, rho_r, rm),
                                        switch(apex, wh, 0.0)))
    mirror = b.chain(front, "GeometryNodeTransform")
    mirror.inputs["Scale"].default_value = (1.0, -1.0, 1.0)
    back = b.chain(mirror.outputs[0], "GeometryNodeFlipFaces", "Mesh").outputs[0]
    front = b.store(front, "facet", 2, "INT")
    back = b.store(back, "facet", 3, "INT")

    # --- атрибуты фасет: центр, нормаль, направление вдоль кольца, вписанный радиус ---
    b.section = "Facet attributes"
    facets = b.join(rhombi, front, back)
    kind = b.named("facet", "INT")
    seg = imath("MODULO", b.node("GeometryNodeInputIndex").outputs[0], n)   # в каждом куске N граней
    is_tri = fmath("GREATER_THAN", kind, 1.5)
    sgn = pick(kind, [0.0, 0.0, 1.0, -1.0])                                 # сторона треугольника по Y
    th_c = fmath("MULTIPLY", fmath("ADD", seg, fmath("MULTIPLY", is_tri, 0.5)), step)
    # ромб: полудиагонали p (по окружности) и H, вписанный радиус p H / sqrt(p^2 + H^2)
    p = fmath("MULTIPLY", rf, fmath("TANGENT", half))
    r_rh = fmath("DIVIDE", fmath("MULTIPLY", p, wh), b.hyp(p, wh))
    # треугольник: основание 2 b2 на краю (радиус Ra), высота ht до M; вписанный радиус b2 ht / (b2 + бок)
    dr = fmath("SUBTRACT", rm, ra)
    ht = b.hyp(dr, wh)
    b2 = fmath("MULTIPLY", rf, fmath("SINE", half))
    r_tri = fmath("DIVIDE", fmath("MULTIPLY", b2, ht), fmath("ADD", b2, b.hyp(b2, ht)))
    t = fmath("DIVIDE", r_tri, ht)                                          # доля высоты от края до центра
    center = b.polar(th_c, switch(is_tri, rf, fmath("ADD", ra, fmath("MULTIPLY", dr, t))),
                     fmath("MULTIPLY", sgn, fmath("MULTIPLY", wh, fmath("SUBTRACT", 1.0, t))))
    up = b.polar(th_c, switch(is_tri, 1.0, fmath("DIVIDE", wh, ht)),
                 fmath("MULTIPLY", sgn, fmath("DIVIDE", dr, ht)))
    along = b.vec(fmath("COSINE", th_c), 0.0, fmath("MULTIPLY", fmath("SINE", th_c), -1.0))
    facets = b.store(facets, "facet_center", center, "FLOAT_VECTOR")
    facets = b.store(facets, "facet_up", up, "FLOAT_VECTOR")
    facets = b.store(facets, "facet_along", along, "FLOAT_VECTOR")
    facets = b.store(facets, "facet_r", switch(is_tri, r_rh, r_tri), "FLOAT")

    # --- сборка ---
    b.section = "Join"
    flat = b.chain(facets, "GeometryNodeSetShadeSmooth", "Mesh", domain="FACE")
    flat.inputs["Shade Smooth"].default_value = False
    merge = b.chain(b.join(tube, flat.outputs["Mesh"]), "GeometryNodeMergeByDistance")
    merge.inputs["Distance"].default_value = MERGE_DIST
    b.link(merge.outputs["Geometry"], b.node("NodeGroupOutput").inputs["Geometry"])

    b.layout()
    print("Node group '%s' rebuilt: %d nodes" % (name, len(ng.nodes)))
    return ng


def build_faces_group(name=FACES_GROUP_NAME):
    """Собрать (или пересобрать) My_Facet_Faces. Возвращает готовую группу."""
    ng = new_group(name, FACES_SOCKETS)
    b = Builder(ng, "Facets of the ring")
    g = b.node("NodeGroupInput").outputs

    # --- фасеты кольца в его координатах: точка в facet_center ---
    info = b.node("GeometryNodeObjectInfo", transform_space="ORIGINAL")
    info.inputs["As Instance"].default_value = False
    b.link(g["Ring"], info.inputs["Object"])
    pts = b.chain(info.outputs["Geometry"], "GeometryNodeMeshToPoints", "Mesh", mode="FACES")
    b.put(pts.inputs["Selection"], b.pick(b.named("facet", "INT"),
                                          [False, g["Rhombi"], g["Triangles"], g["Triangles"]], "BOOLEAN"))
    b.put(pts.inputs["Position"], b.named("facet_center", "FLOAT_VECTOR"))
    # модификаторы после кольца (Bevel, Subdivision) дробят фасету на несколько граней с теми же
    # атрибутами — точки совпадают, оставляем одну на фасету
    pts = b.chain(pts.outputs["Points"], "GeometryNodeMergeByDistance")
    pts.inputs["Distance"].default_value = 1e-4

    # --- квадрат в плоскости фасеты: Z — нормаль, X — вдоль кольца ---
    b.section = "Carrier faces"
    rot = b.node("FunctionNodeAxesToRotation", primary_axis="Z", secondary_axis="X")
    b.put(rot.inputs["Primary Axis"], b.named("facet_up", "FLOAT_VECTOR"))
    b.put(rot.inputs["Secondary Axis"], b.named("facet_along", "FLOAT_VECTOR"))
    quad = b.node("GeometryNodeMeshGrid")
    b.put(quad.inputs["Size X"], g["Face Size"])
    b.put(quad.inputs["Size Y"], g["Face Size"])
    quad.inputs["Vertices X"].default_value = 2
    quad.inputs["Vertices Y"].default_value = 2
    inst = b.chain(pts.outputs["Geometry"], "GeometryNodeInstanceOnPoints", "Points")
    b.link(quad.outputs["Mesh"], inst.inputs["Instance"])
    b.link(rot.outputs[0], inst.inputs["Rotation"])
    # Offset Z — вдоль нормали фасеты (локальная Z квадрата): + наружу, - в металл
    lift = b.chain(inst.outputs["Instances"], "GeometryNodeTranslateInstances", "Instances")
    b.link(b.vec(0.0, 0.0, g["Offset Z"]), lift.inputs["Translation"])
    lift.inputs["Local Space"].default_value = True
    real = b.chain(lift.outputs["Instances"], "GeometryNodeRealizeInstances")

    # --- из координат кольца в координаты своего объекта ---
    rel = b.node("GeometryNodeObjectInfo", transform_space="RELATIVE")
    b.link(g["Ring"], rel.inputs["Object"])
    tf = b.chain(real.outputs["Geometry"], "GeometryNodeTransform")
    tf.inputs["Mode"].default_value = "Matrix"
    b.link(rel.outputs["Transform"], tf.inputs["Transform"])
    b.link(tf.outputs["Geometry"], b.node("NodeGroupOutput").inputs["Geometry"])

    b.layout()
    print("Node group '%s' rebuilt: %d nodes" % (name, len(ng.nodes)))
    return ng


def setup_faces(ring, name="Facet Faces"):
    """Новый объект с My_Facet_Faces, вход Ring — кольцо. Дальше на него вешается My Instance Face."""
    ng = bpy.data.node_groups.get(FACES_GROUP_NAME) or build_faces_group()
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    coll = ring.users_collection[0] if ring.users_collection else bpy.context.scene.collection
    coll.objects.link(obj)
    md = obj.modifiers.new(FACES_GROUP_NAME, "NODES")
    md.node_group = ng
    ident = next(it.identifier for it in ng.interface.items_tree
                 if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == "Ring")
    getattr(md.properties.inputs, ident).value = ring
    print("Object '%s' created: facet faces of '%s'" % (obj.name, ring.name))
    return obj


def publish():
    """Обе группы — ассетами в каталог MyAsset (запуск на MyAssets.blend; файл сохраняет вызывающий)."""
    groups = [build_group(), build_faces_group()]
    for ng in groups:
        ng.use_fake_user = True
        ng.asset_mark()
        ng.asset_data.catalog_id = CATALOG_ID
    return groups


def main():
    build_group()
    build_faces_group()


if __name__ == "__main__":
    main()
