"""
My_Openwork_Diamond — прорезной узор (ромбическая решётка) с рамкой по краю детали.

Первая версия узора, только ромбы. Новая, с выбором формы отверстий, — My_Openwork
(gn_openwork_build.py). Имена разные, обе можно держать в одном файле и сравнивать.

Задача: на ленту кольца (и любую пластину) нанести сквозной узор из ромбов,
как у RingMenRolex.001: решётка из перемычек Bar Width, по контуру детали
сплошная рамка Frame Width, ромбы у рамки обрезаются её линией.

Работает в плоском пространстве объекта: узор проецируется по оси Z, дыры
сквозные по Z. Для кольца модификатор ставится ДО Curve (после Subsurf),
тогда Curve сам гнёт ленту с дырами — стенки дыр получаются радиальными.

Схема:
    Bounding Box            — габарит детали, высота катеров = Z + запас
    Решётка                 — центры ромбов: две прямоугольные сетки Cell Length × Cell Width,
                              вторая сдвинута на половину ячейки; ромб = Cylinder на 4 вершины,
                              полудиагонали = половина ячейки × k, k = 1 - Bar/2 / d,
                              d = a*b/sqrt(a²+b²) — расстояние от центра ячейки до её стороны
    Рамка                   — верхние грани (normal.z > 0.5) → граничные рёбра → кривая,
                              точки сдвинуты внутрь на Frame Width (перпендикуляр к касательной в XY,
                              сторона — Raycast вниз по верхним граням) → Fill Curve → призма
    Intersect               — ромбы ∩ призма рамки = обрезанные дыры;
                              острова с площадью меньше Min Hole Area выбрасываются
    Difference              — деталь − дыры. Fast Solver = Manifold, иначе Exact.

Интерфейс:
    Geometry, Cell Length, Cell Width, Bar Width, Frame Width, Offset X, Offset Y,
    Min Hole Area, Fast Solver, Show Cutter (вывести катер вместо результата)

Скрипт идемпотентен: узлы пересобираются, сокеты только добавляются.
"""

import bpy

GROUP_NAME = "My_Openwork_Diamond"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset

# (имя, тип, default, min, max)
SOCKETS = [
    ("Cell Length", "FLOAT", 4.8, 0.1, 100.0),
    ("Cell Width", "FLOAT", 4.0, 0.1, 100.0),
    ("Bar Width", "FLOAT", 0.8, 0.0, 100.0),
    ("Frame Width", "FLOAT", 1.0, 0.0, 100.0),
    ("Offset X", "FLOAT", 0.0, -1000.0, 1000.0),
    ("Offset Y", "FLOAT", 0.0, -1000.0, 1000.0),
    ("Min Hole Area", "FLOAT", 0.2, 0.0, 1000.0),
    ("Fast Solver", "BOOLEAN", True, None, None),
    ("Show Cutter", "BOOLEAN", False, None, None),
]
SOCK_TYPE = {"FLOAT": "NodeSocketFloat", "BOOLEAN": "NodeSocketBool"}


def ensure_interface(ng):
    """Сокеты по именам: недостающие добавить, существующие не трогать."""
    have = {(it.name, it.in_out) for it in ng.interface.items_tree if it.item_type == "SOCKET"}
    if ("Geometry", "INPUT") not in have:
        ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for name, typ, default, mn, mx in SOCKETS:
        if (name, "INPUT") in have:
            continue
        s = ng.interface.new_socket(name, in_out="INPUT", socket_type=SOCK_TYPE[typ])
        s.default_value = default
        if mn is not None:
            s.min_value = mn
            s.max_value = mx
    if ("Geometry", "OUTPUT") not in have:
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")


class B:
    """Мелкие помощники: узел, связь по имени активного сокета, математика."""

    def __init__(self, ng):
        self.ng = ng
        self.x = 0

    def node(self, typ, x, y, **props):
        nd = self.ng.nodes.new(typ)
        nd.location = (x, y)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    @staticmethod
    def sock(node, name, out):
        socks = node.outputs if out else node.inputs
        if isinstance(name, int):
            return [s for s in socks if s.enabled][name]
        return next(s for s in socks if s.name == name and s.enabled)

    def link(self, src, dst):
        self.ng.links.new(src, dst)

    def put(self, dst, v):
        """v — сокет (связать) или значение (записать default)."""
        if isinstance(v, bpy.types.NodeSocket):
            self.link(v, dst)
        else:
            dst.default_value = v

    def math(self, op, a, b=None, x=0, y=0):
        m = self.node("ShaderNodeMath", x, y, operation=op)
        self.put(m.inputs[0], a)
        if b is not None:
            self.put(m.inputs[1], b)
        return m.outputs[0]

    def vmath(self, op, a, b=None, x=0, y=0, scale=None):
        m = self.node("ShaderNodeVectorMath", x, y, operation=op)
        self.put(m.inputs[0], a)
        if b is not None:
            self.put(m.inputs[1], b)
        if scale is not None:
            self.put(m.inputs["Scale"], scale)
        out = "Value" if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else "Vector"
        return m.outputs[out]

    def xyz(self, x_, y_, z_, x=0, y=0):
        c = self.node("ShaderNodeCombineXYZ", x, y)
        for i, v in enumerate((x_, y_, z_)):
            self.put(c.inputs[i], v)
        return c.outputs[0]

    def sep(self, v, x=0, y=0):
        s = self.node("ShaderNodeSeparateXYZ", x, y)
        self.link(v, s.inputs[0])
        return s.outputs


def build_group(name=GROUP_NAME):
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.is_modifier = True
    ng.nodes.clear()
    ensure_interface(ng)
    b = B(ng)
    gi = b.node("NodeGroupInput", -2400, 0)
    G = lambda n: b.sock(gi, n, True)
    geo = G("Geometry")

    # --- габарит ---
    bb = b.node("GeometryNodeBoundBox", -2100, 400)
    b.link(geo, bb.inputs[0])
    mn = b.sep(bb.outputs["Min"], -1900, 500)
    mx = b.sep(bb.outputs["Max"], -1900, 300)
    margin = 1.0
    z0 = b.math("SUBTRACT", mn[2], margin, -1700, 600)
    z1 = b.math("ADD", mx[2], margin, -1700, 500)
    height = b.math("SUBTRACT", z1, z0, -1500, 600)
    zmid = b.math("MULTIPLY", b.math("ADD", z0, z1, -1500, 450), 0.5, -1300, 450)
    cx = b.math("MULTIPLY", b.math("ADD", mn[0], mx[0], -1700, 350), 0.5, -1500, 350)
    cy = b.math("MULTIPLY", b.math("ADD", mn[1], mx[1], -1700, 250), 0.5, -1500, 250)
    sx = b.math("SUBTRACT", mx[0], mn[0], -1700, 150)
    sy = b.math("SUBTRACT", mx[1], mn[1], -1700, 50)

    # --- размер ромба: k = 1 - (Bar/2) / d ---
    a = b.math("MULTIPLY", G("Cell Length"), 0.5, -2100, -300)
    bh = b.math("MULTIPLY", G("Cell Width"), 0.5, -2100, -400)
    hyp = b.vmath("LENGTH", b.xyz(a, bh, 0, -1900, -350), x=-1700, y=-350)
    d = b.math("DIVIDE", b.math("MULTIPLY", a, bh, -1700, -250), hyp, -1500, -300)
    k = b.math("SUBTRACT", 1.0, b.math("DIVIDE", b.math("MULTIPLY", G("Bar Width"), 0.5, -1500, -450), d, -1300, -450), -1100, -400)
    k = b.math("MAXIMUM", k, 0.0, -900, -400)
    ha = b.math("MULTIPLY", a, k, -700, -300)
    hb = b.math("MULTIPLY", bh, k, -700, -400)

    # ромб: Cylinder на 4 вершины (вершины на осях X/Y), радиус 1 → масштаб полудиагоналями
    cyl = b.node("GeometryNodeMeshCylinder", -700, -600, fill_type="NGON")
    cyl.inputs["Vertices"].default_value = 4
    cyl.inputs["Radius"].default_value = 1.0
    b.link(height, cyl.inputs["Depth"])
    dia = b.node("GeometryNodeTransform", -500, -600)
    b.link(cyl.outputs["Mesh"], dia.inputs["Geometry"])
    b.link(b.xyz(ha, hb, 1.0, -500, -750), dia.inputs["Scale"])

    # --- решётка центров: две сетки, вторая сдвинута на полъячейки ---
    def count(size, cell, x, y):
        c = b.math("CEIL", b.math("DIVIDE", size, cell, x, y), None, x + 150, y)
        return b.math("ADD", c, 3.0, x + 300, y)

    nx = count(sx, G("Cell Length"), -1300, 100)
    ny = count(sy, G("Cell Width"), -1300, 0)

    def grid(dx, dy, y):
        g = b.node("GeometryNodeMeshGrid", -800, y)
        b.link(b.math("MULTIPLY", b.math("SUBTRACT", nx, 1.0, -1000, y + 100), G("Cell Length"), -900, y + 100), g.inputs["Size X"])
        b.link(b.math("MULTIPLY", b.math("SUBTRACT", ny, 1.0, -1000, y), G("Cell Width"), -900, y), g.inputs["Size Y"])
        b.link(nx, g.inputs["Vertices X"])
        b.link(ny, g.inputs["Vertices Y"])
        t = b.node("GeometryNodeTransform", -600, y)
        b.link(g.outputs["Mesh"], t.inputs["Geometry"])
        ox = b.math("ADD", b.math("ADD", cx, G("Offset X"), -800, y - 150), dx, -700, y - 150)
        oy = b.math("ADD", b.math("ADD", cy, G("Offset Y"), -800, y - 250), dy, -700, y - 250)
        b.link(b.xyz(ox, oy, zmid, -600, y - 200), t.inputs["Translation"])
        return t.outputs[0]

    half_l = b.math("MULTIPLY", G("Cell Length"), 0.5, -1000, 300)
    half_w = b.math("MULTIPLY", G("Cell Width"), 0.5, -1000, 200)
    g1 = grid(half_l, 0.0, 200)
    g2 = grid(0.0, half_w, -50)
    pts_join = b.node("GeometryNodeJoinGeometry", -400, 100)
    b.link(g2, pts_join.inputs[0])
    b.link(g1, pts_join.inputs[0])
    iop = b.node("GeometryNodeInstanceOnPoints", -200, 0)
    b.link(pts_join.outputs[0], iop.inputs["Points"])
    b.link(dia.outputs[0], iop.inputs["Instance"])
    real = b.node("GeometryNodeRealizeInstances", 0, 0)
    b.link(iop.outputs[0], real.inputs[0])
    lattice = real.outputs[0]

    # --- рамка: контур верхних граней, сдвиг внутрь на Frame Width ---
    nrm = b.node("GeometryNodeInputNormal", -2100, -1100)
    nz = b.sep(nrm.outputs[0], -1900, -1100)
    not_top = b.math("LESS_THAN", nz[2], 0.5, -1700, -1100)
    del_top = b.node("GeometryNodeDeleteGeometry", -1500, -1000, domain="FACE")
    b.link(geo, del_top.inputs["Geometry"])
    b.link(not_top, del_top.inputs["Selection"])
    top = del_top.outputs[0]
    en = b.node("GeometryNodeInputMeshEdgeNeighbors", -1500, -1200)
    border = b.math("COMPARE", en.outputs["Face Count"], 1.0, -1300, -1200)
    m2c = b.node("GeometryNodeMeshToCurve", -1100, -1000)
    b.link(top, m2c.inputs["Mesh"])
    b.link(border, m2c.inputs["Selection"])

    pos = b.node("GeometryNodeInputPosition", -1100, -1300)
    tan = b.node("GeometryNodeInputTangent", -1100, -1400)
    perp = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", tan.outputs[0], (0.0, 0.0, 1.0), -900, -1400), None, -700, -1400)
    # сторона: Raycast вниз из точки, чуть сдвинутой вдоль perp, по верхним граням
    probe = b.vmath("ADD", b.vmath("ADD", pos.outputs[0], b.vmath("SCALE", perp, None, -700, -1550, scale=0.01), -500, -1550),
                    (0.0, 0.0, 1000.0), -300, -1550)
    rc = b.node("GeometryNodeRaycast", -100, -1500)
    b.link(top, rc.inputs["Target Geometry"])
    b.link(probe, b.sock(rc, "Source Position", False))
    rc.inputs["Ray Direction"].default_value = (0.0, 0.0, -1.0)
    rc.inputs["Ray Length"].default_value = 3000.0
    sign = b.math("SUBTRACT", b.math("MULTIPLY", rc.outputs["Is Hit"], 2.0, 100, -1500), 1.0, 300, -1500)
    shift = b.vmath("SCALE", perp, None, 500, -1400, scale=b.math("MULTIPLY", sign, G("Frame Width"), 500, -1550))
    pz = b.sep(pos.outputs[0], 300, -1300)
    newpos = b.vmath("ADD", b.xyz(pz[0], pz[1], 0.0, 500, -1250), shift, 700, -1300)
    setp = b.node("GeometryNodeSetPosition", 900, -1000)
    b.link(m2c.outputs[0], setp.inputs["Geometry"])
    b.link(newpos, setp.inputs["Position"])
    fill = b.node("GeometryNodeFillCurve", 1100, -1000)
    b.link(setp.outputs[0], fill.inputs[0])
    # призма: дно на z0, Extrude вверх на height; Extrude выбрасывает исходные грани —
    # возвращаем их вывернутыми и завариваем
    down = b.node("GeometryNodeTransform", 1300, -1000)
    b.link(fill.outputs[0], down.inputs["Geometry"])
    b.link(b.xyz(0.0, 0.0, z0, 1100, -1150), down.inputs["Translation"])
    ext = b.node("GeometryNodeExtrudeMesh", 1500, -1000, mode="FACES")
    b.link(down.outputs[0], ext.inputs["Mesh"])
    b.link(b.xyz(0.0, 0.0, height, 1300, -1200), ext.inputs["Offset"])
    ext.inputs["Individual"].default_value = False
    flip = b.node("GeometryNodeFlipFaces", 1500, -1250)
    b.link(down.outputs[0], flip.inputs[0])
    jn = b.node("GeometryNodeJoinGeometry", 1700, -1100)
    b.link(flip.outputs[0], jn.inputs[0])
    b.link(ext.outputs["Mesh"], jn.inputs[0])
    mrg = b.node("GeometryNodeMergeByDistance", 1900, -1100)
    b.link(jn.outputs[0], mrg.inputs["Geometry"])
    mrg.inputs["Distance"].default_value = 1e-5
    frame_prism = mrg.outputs[0]

    # --- Boolean: два решателя, Switch по Fast Solver ---
    def boolean(op, m1, m2, x, y):
        outs = []
        for i, solver in enumerate(("EXACT", "MANIFOLD")):
            mb = b.node("GeometryNodeMeshBoolean", x, y - 250 * i, operation=op, solver=solver)
            if op == "INTERSECT":
                b.link(m1, b.sock(mb, "Mesh", False))
                b.link(m2, b.sock(mb, "Mesh", False))
            else:
                b.link(m1, mb.inputs["Mesh 1"])
                b.link(m2, mb.inputs["Mesh 2"])
            outs.append(mb.outputs["Mesh"])
        sw = b.node("GeometryNodeSwitch", x + 250, y, input_type="GEOMETRY")
        b.link(G("Fast Solver"), sw.inputs["Switch"])
        b.link(outs[0], sw.inputs["False"])
        b.link(outs[1], sw.inputs["True"])
        return sw.outputs[0]

    holes = boolean("INTERSECT", lattice, frame_prism, 2200, -300)

    # мелкие обрезки у рамки: площадь острова по верхним граням < Min Hole Area — удалить
    isl = b.node("GeometryNodeInputMeshIsland", 2650, -600)
    area = b.node("GeometryNodeInputMeshFaceArea", 2650, -700)
    nrm2 = b.node("GeometryNodeInputNormal", 2650, -800)
    up = b.math("GREATER_THAN", b.sep(nrm2.outputs[0], 2700, -850)[2], 0.5, 2850, -800)
    acc = b.node("GeometryNodeAccumulateField", 3000, -650, data_type="FLOAT", domain="FACE")
    b.link(b.math("MULTIPLY", area.outputs[0], up, 2850, -700), acc.inputs["Value"])
    b.link(isl.outputs["Island Index"], acc.inputs["Group ID"])
    small = b.math("LESS_THAN", acc.outputs["Total"], G("Min Hole Area"), 3200, -650)
    drop = b.node("GeometryNodeDeleteGeometry", 3400, -300, domain="FACE")
    b.link(holes, drop.inputs["Geometry"])
    b.link(small, drop.inputs["Selection"])
    cutter = drop.outputs[0]

    result = boolean("DIFFERENCE", geo, cutter, 3600, 0)
    show = b.node("GeometryNodeSwitch", 4100, 0, input_type="GEOMETRY")
    b.link(G("Show Cutter"), show.inputs["Switch"])
    b.link(result, show.inputs["False"])
    b.link(cutter, show.inputs["True"])
    go = b.node("NodeGroupOutput", 4300, 0)
    b.link(show.outputs[0], go.inputs[0])
    print("built", ng.name, len(ng.nodes), "nodes")
    return ng


def setup(ob, before="Curve", values=None):
    """Модификатор My_Openwork_Diamond на объекте ob, перед модификатором before (если есть)."""
    ng = build_group()
    md = next((m for m in ob.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        md = ob.modifiers.new("Openwork Diamond", "NODES")
        md.node_group = ng
        if before and before in ob.modifiers:
            # new() ставит перед закреплёнными в конце (Smooth by Angle) — индекс брать по имени
            ob.modifiers.move(ob.modifiers.find(md.name), ob.modifiers.find(before))
            md = ob.modifiers["Openwork Diamond"]
    ids = {it.name: it.identifier for it in ng.interface.items_tree
           if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    for k, v in (values or {}).items():
        getattr(md.properties.inputs, ids[k]).value = v
    ob.update_tag()
    return md


def publish():
    """Группа — ассетом в каталог MyAsset (запуск на MyAssets.blend; файл сохраняет вызывающий).

    До переименования мастер этой версии назывался My_Openwork: его узнаём по отсутствию входа Shape
    и переименовываем, чтобы имя освободилось для новой версии.
    """
    old = bpy.data.node_groups.get("My_Openwork")
    if old and GROUP_NAME not in bpy.data.node_groups and "Shape" not in old.interface.items_tree:
        old.name = GROUP_NAME
    ng = build_group()
    ng.use_fake_user = True
    ng.asset_mark()
    ng.asset_data.catalog_id = CATALOG_ID
    return ng


def main():
    build_group()


if __name__ == "__main__":
    main()
