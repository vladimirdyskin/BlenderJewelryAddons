"""Parametric through-holes for a flat band, before its Curve modifier.

Cell dimensions preserve the original staggered diamond pattern. Nonzero
hole dimensions override the corresponding clear opening. Other layouts
use projected cutter bounds plus the requested minimum web thickness.
"""
import math
import bpy

GROUP_NAME = "My_Openwork"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset

# (имя, тип, default, min, max)
SHAPES = ("Diamond", "Square", "Circle", "Oval")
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
    ("Shape", "MENU", None, None, None),
    ("Staggered", "BOOLEAN", True, None, None),
    ("Hole Angle", "FLOAT", 0.0, -math.tau, math.tau),
    ("Hole Length", "FLOAT", 0.0, 0.0, 100.0),
    ("Hole Width", "FLOAT", 0.0, 0.0, 100.0),
]
SOCK_TYPE = {"FLOAT": "NodeSocketFloat", "BOOLEAN": "NodeSocketBool", "MENU": "NodeSocketMenu"}


def ensure_interface(ng):
    """Сокеты по именам: недостающие добавить, существующие не трогать."""
    have = {(it.name, it.in_out) for it in ng.interface.items_tree if it.item_type == "SOCKET"}
    if ("Geometry", "INPUT") not in have:
        ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for name, typ, default, mn, mx in SOCKETS:
        if (name, "INPUT") in have:
            continue
        s = ng.interface.new_socket(name, in_out="INPUT", socket_type=SOCK_TYPE[typ])
        if name == "Hole Angle":
            s.subtype = "ANGLE"
            s.description = "Rotate each diamond or oval around its own center"
        elif name == "Staggered":
            s.description = "Shift alternate rows by half the horizontal pitch"
        elif name == "Hole Length":
            s.description = "Clear length, square side or circle diameter. Zero uses Cell Length"
        elif name == "Hole Width":
            s.description = "Clear diamond or oval width. Zero uses Cell Width"
        if default is not None:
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

    def choose(condition, yes, no, x, y, kind="FLOAT"):
        sw = b.node("GeometryNodeSwitch", x, y, input_type=kind)
        b.link(condition, sw.inputs["Switch"])
        b.put(sw.inputs["True"], yes)
        b.put(sw.inputs["False"], no)
        return sw.outputs[0]

    menu = b.node("GeometryNodeMenuSwitch", -2100, 2100, data_type="INT")
    menu.enum_items.clear()
    for shape in SHAPES:
        menu.enum_items.new(shape)
    b.link(G("Shape"), menu.inputs["Menu"])
    for i, shape in enumerate(SHAPES):
        menu.inputs[shape].default_value = i
    ng.interface.items_tree["Shape"].default_value = SHAPES[0]
    shape = menu.outputs[0]
    diamond = b.math("COMPARE", shape, 0, -1900, 2150)
    square = b.math("COMPARE", shape, 1, -1900, 1920)
    rounded = b.math("GREATER_THAN", shape, 1, -1900, 1690)
    oval = b.math("COMPARE", shape, 3, -1900, 1460)
    elongated = b.math("MAXIMUM", diamond, oval, -1700, 1870)
    angle = choose(elongated, G("Hole Angle"), 0, -1500, 1870)
    aligned = b.math("COMPARE", angle, 0, -1300, 2120)
    aligned.node.inputs[2].default_value = 1e-7
    packed = b.math("MULTIPLY", b.math("MULTIPLY", diamond, G("Staggered"), -1500, 2150),
                    aligned, -1100, 2120)

    # Inset each original diamond side by half the web width.
    bar = G("Bar Width")
    length, width = G("Cell Length"), G("Cell Width")
    hyp = b.vmath("LENGTH", b.xyz(length, width, 0, -2100, 1180), x=-1900, y=1180)
    ratio = b.math("DIVIDE", hyp, b.math("MULTIPLY", length, width, -1900, 960), -1700, 1180)
    inset = b.math("MULTIPLY", ratio, bar, -1500, 1180)
    factor = b.math("SUBTRACT", 1, inset, -1300, 1180)

    def opening(cell, key, y):
        default = choose(packed, b.math("MULTIPLY", cell, factor, -1100, y),
                         b.math("SUBTRACT", cell, bar, -1100, y - 230), -900, y)
        explicit = b.math("GREATER_THAN", G(key), 0, -900, y - 230)
        return choose(explicit, G(key), default, -700, y)

    dx = opening(length, "Hole Length", 1400)
    dy = choose(elongated, opening(width, "Hole Width", 925), dx, -500, 925)
    valid = b.math("GREATER_THAN", b.math("MINIMUM", dx, dy, -300, 900), 0, -100, 900)

    # Radius 0.5 gives a unit diameter. The square needs a unit side.
    cyl = b.node("GeometryNodeMeshCylinder", -700, 1850, fill_type="NGON")
    b.link(choose(rounded, 48, 4, -900, 1850, "INT"), cyl.inputs["Vertices"])
    b.link(choose(square, math.sqrt(0.5), 0.5, -900, 2100), cyl.inputs["Radius"])
    b.link(height, cyl.inputs["Depth"])
    tool = b.node("GeometryNodeTransform", -300, 1850)
    b.link(cyl.outputs["Mesh"], tool.inputs["Geometry"])
    b.link(b.xyz(dx, dy, 1, -500, 1550), tool.inputs["Scale"])
    rotation = choose(square, math.pi / 4, angle, -700, 2150)
    b.link(b.xyz(0, 0, rotation, -500, 2050), tool.inputs["Rotation"])

    # A rotated cutter changes its bounds, never the direction of the rows.
    bounds = b.node("GeometryNodeBoundBox", -100, 1850)
    b.link(tool.outputs[0], bounds.inputs[0])
    span = b.sep(b.vmath("SUBTRACT", bounds.outputs["Max"], bounds.outputs["Min"],
                         100, 1850), 300, 1850)
    # Expand the clear diamond by half a web on all four sides.
    diagonal = b.vmath("LENGTH", b.xyz(dx, dy, 0, -300, 1350), x=-100, y=1350)
    extra = b.math("MULTIPLY", diagonal, bar, 100, 1350)

    def pitch(size, other, projected, multiplier, y):
        padded = b.math("ADD", size, b.math("DIVIDE", extra, other, 300, y), 500, y)
        step = b.math("ADD", projected, bar, 500, y - 230)
        if multiplier == 2:
            step = b.math("MULTIPLY", step, 2, 700, y - 230)
        return choose(packed, padded, step, 900, y)

    px = pitch(dx, dy, span[0], 1, 1580)
    py = pitch(dy, dx, span[1], 2, 1100)

    # Both grids have the same pitch. The second one fills the odd rows.
    def extent(size, cell, y):
        count = b.math("CEIL", b.math("DIVIDE", size, cell, 1100, y), None, 1300, y)
        count = b.math("ADD", count, 3, 1500, y)
        span = b.math("MULTIPLY", b.math("SUBTRACT", count, 1, 1700, y), cell, 1900, y)
        return count, span

    nx, sx_grid = extent(sx, px, 1750)
    ny, sy_grid = extent(sy, py, 1500)
    grid = b.node("GeometryNodeMeshGrid", 2100, 1750)
    for key, value in (("Size X", sx_grid), ("Size Y", sy_grid),
                       ("Vertices X", nx), ("Vertices Y", ny)):
        b.link(value, grid.inputs[key])

    ox = b.math("ADD", cx, G("Offset X"), 1700, 1200)
    oy = b.math("ADD", cy, G("Offset Y"), 1700, 950)
    shift_x = choose(G("Staggered"), b.math("MULTIPLY", px, 0.5, 1300, 1050), 0, 1500, 1050)
    shift_y = b.math("MULTIPLY", py, 0.5, 1500, 800)
    join = b.node("GeometryNodeJoinGeometry", 2550, 1550)
    for x, y, row in ((b.math("ADD", ox, shift_x, 1900, 1200), oy, 1450),
                      (ox, b.math("ADD", oy, shift_y, 1900, 950), 1100)):
        move = b.node("GeometryNodeTransform", 2320, row)
        b.link(grid.outputs[0], move.inputs["Geometry"])
        b.link(b.xyz(x, y, zmid, 2100, row - 40), move.inputs["Translation"])
        b.link(move.outputs[0], join.inputs[0])

    iop = b.node("GeometryNodeInstanceOnPoints", 2750, 1550)
    b.link(join.outputs[0], iop.inputs["Points"])
    b.link(tool.outputs[0], iop.inputs["Instance"])
    real = b.node("GeometryNodeRealizeInstances", 2950, 1550)
    b.link(iop.outputs[0], real.inputs[0])
    enabled = b.node("GeometryNodeSwitch", 3150, 1550, input_type="GEOMETRY")
    b.link(valid, enabled.inputs["Switch"])
    b.link(real.outputs[0], enabled.inputs["True"])
    lattice = enabled.outputs[0]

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
    # Miter corners so Frame Width is measured normal to the edge.
    prev = b.node("GeometryNodeOffsetPointInCurve", -1100, -1900)
    prev.inputs["Offset"].default_value = -1
    sample = b.node("GeometryNodeFieldAtIndex", -900, -1900, data_type="FLOAT_VECTOR", domain="POINT")
    b.link(prev.outputs["Point Index"], sample.inputs["Index"])
    b.link(pos.outputs[0], sample.inputs["Value"])
    edge = b.vmath("SUBTRACT", pos.outputs[0], sample.outputs["Value"], -700, -1900)
    edge_normal = b.vmath("CROSS_PRODUCT", edge, (0, 0, 1), -500, -1900)
    unit = b.vmath("NORMALIZE", edge_normal, None, -300, -1900)
    cosine = b.vmath("DOT_PRODUCT", perp, unit, -100, -1950)
    limit = b.math("MAXIMUM", cosine, 0.25, 100, -1950)
    distance = b.math("DIVIDE", G("Frame Width"), limit, 300, -1950)
    shift = b.vmath("SCALE", perp, None, 500, -1500,
                    scale=b.math("MULTIPLY", sign, distance, 500, -1800))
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
    """Модификатор My_Openwork на объекте ob, перед модификатором before (если есть)."""
    ng = build_group()
    md = next((m for m in ob.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        md = ob.modifiers.new("Openwork", "NODES")
        md.node_group = ng
        if before and before in ob.modifiers:
            # new() ставит перед закреплёнными в конце (Smooth by Angle) — индекс брать по имени
            ob.modifiers.move(ob.modifiers.find(md.name), ob.modifiers.find(before))
            md = ob.modifiers["Openwork"]
    ids = {it.name: it.identifier for it in ng.interface.items_tree
           if it.item_type == "SOCKET" and it.in_out == "INPUT"}
    for k, v in (values or {}).items():
        getattr(md.properties.inputs, ids[k]).value = v
    ob.update_tag()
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
