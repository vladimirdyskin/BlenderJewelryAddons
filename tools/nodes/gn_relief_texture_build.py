"""
My_Relief_Texture — рельефная текстура только на верхней поверхности. Замена связки Remesh + Displace.

Модификатор ПЕРЕД My_Engraving и Boolean с посадками: мельчится чистая сетка Subdivision + Solidify.
После резов на месте квадов веера длинных треугольников, рельеф по ним идёт лучами (проверено).
Канавки рельеф не искажает: в атрибутах relief_off (сдвиг обратно к гладкой поверхности) и relief_n
(её нормаль) группа оставляет исходную поверхность, My_Engraving ставит канавки по ней.

Схема:
    Зона — грани, чья нормаль отклонена от Z объекта не больше Max Angle, кроме граней канавок
    (атрибут "engraved" от My_Engraving). Остальная геометрия проходит без изменений.
    Мельчится только зона, Subdivide раз. Новые точки на её границе схлопываются в соседнюю старую
    вершину: граница остаётся прежней, меш замкнутым, без T-стыков.
    Сдвиг вдоль сглаженной нормали: (высота - Midlevel) * Strength, мм; к границе зоны сходит
    на нет на Edge Fade. Mask — поле 0..1: на модификаторе сюда подставляется vertex group.
    Image — картинка высот (белое выше), проекции по трём осям со смешиванием по нормали, UV не нужны.
    Пусто — процедурный шум. Size — мм на повтор картинки; Stretch > 1 вытягивает рисунок вдоль Y
    (штрихи), Rotation поворачивает его вокруг Z.

Помощники сборки и интерфейса — gn_stone_setting_build.py (сокеты только добавляются, узлы пересобираются).
Запуск: exec(open(путь).read(), ns); ns["main"]().
    setup(ob, image=None, before=None) — модификатор на объект, before — имя модификатора, перед которым встать.
    publish() — ассет в каталог MyAsset (на MyAssets.blend, файл сохраняет вызывающий).
"""

import importlib.util
import os

import bpy

REPO = os.path.expanduser("~/GitHub/BlenderJewelryAddons")
STONE_PATH = os.path.join(REPO, "tools", "nodes", "gn_stone_setting_build.py")

GROUP_NAME = "My_Relief_Texture"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset
ENGRAVED = "engraved"
ATTR_N = "relief_n"     # сглаженная нормаль зоны до рельефа, читает My_Engraving
ATTR_OFF = "relief_off" # от точки рельефа к гладкой поверхности, читает My_Engraving
MERGE = 1e-6            # мм: слияние совпавших точек границы
SNAP = 5e-6             # мм: точка зоны ближе этого к старой точке края — она и есть
NOISE_SCALE = 4.0       # пятен шума на Size: плотность как у картинки-альфы того же размера

# (имя, тип, default, min, max, панель, subtype)
SOCKETS = [
    ("Image", "NodeSocketImage", None, None, None, None, None),
    ("Strength", "NodeSocketFloat", 0.15, None, None, None, None),
    ("Midlevel", "NodeSocketFloat", 0.5, 0.0, 1.0, None, None),
    ("Size", "NodeSocketFloat", 4.0, 0.01, None, None, None),
    ("Stretch", "NodeSocketFloat", 1.0, 0.01, None, None, None),
    ("Rotation", "NodeSocketFloat", 0.0, None, None, None, "ANGLE"),
    ("Edge Fade", "NodeSocketFloat", 0.3, 0.0, None, None, None),
    ("Max Angle", "NodeSocketFloat", 1.3963, 0.0, 3.1416, None, "ANGLE"),
    ("Mask", "NodeSocketFloat", 1.0, 0.0, 1.0, None, None),
    ("Subdivide", "NodeSocketInt", 3, 0, 4, None, None),
]

_SS = []


def stone_builder():
    """Модуль gn_stone_setting_build.py: begin, sep, combine, join, finish."""
    if not _SS:
        spec = importlib.util.spec_from_file_location("gn_stone_setting_ref", STONE_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _SS.append(mod)
    return _SS[0]


def border_edge(b, ss, x, y):
    """Ребро на границе меша (одна грань)."""
    return ss.icmp(b, "EQUAL", b.node("GeometryNodeInputMeshEdgeNeighbors", x, y).outputs[0], 1, x + 200, y)


def weld(b, geo, x, y):
    """Слить совпавшие точки. Без Selection: признак края с рёбер на точки переходит не «если хоть одно»,
    часть точек осталась бы неслитой (замер)."""
    n = b.node("GeometryNodeMergeByDistance", x, y)
    b.link(geo, n.inputs["Geometry"])
    n.inputs["Distance"].default_value = MERGE
    return n.outputs["Geometry"]


def refine(b, ss, geo, count, x, y):
    """Subdivide Mesh count раз; новые точки границы — в соседнюю старую вершину."""
    rin = b.node("GeometryNodeRepeatInput", x, y)
    rout = b.node("GeometryNodeRepeatOutput", x + 1800, y)
    rin.pair_with_output(rout)
    b.link(count, rin.inputs["Iterations"])
    b.link(geo, rin.inputs["Geometry"])
    size = b.node("GeometryNodeAttributeDomainSize", x + 200, y - 200, component="MESH")
    b.link(rin.outputs["Geometry"], size.inputs[0])
    sub = b.node("GeometryNodeSubdivideMesh", x + 200, y)
    b.link(rin.outputs["Geometry"], sub.inputs["Mesh"])
    sub.inputs["Level"].default_value = 1
    # старые вершины идут первыми, поэтому новая — по индексу
    idx = b.node("GeometryNodeInputIndex", x + 400, y - 200).outputs[0]
    new = ss.icmp(b, "GREATER_EQUAL", idx, size.outputs["Point Count"], x + 600, y - 200)
    eov = b.node("GeometryNodeEdgesOfVertex", x + 600, y - 400)
    b.link(b.node("GeometryNodeInputMeshEdgeNeighbors", x + 400, y - 400).outputs[0], eov.inputs["Weights"])
    ev = b.node("GeometryNodeInputMeshEdgeVertices", x + 600, y - 650)

    def at_edge(dtype, value, yy):
        n = b.node("GeometryNodeFieldAtIndex", x + 800, yy, data_type=dtype, domain="EDGE")
        b.link(eov.outputs["Edge Index"], n.inputs["Index"])
        b.link(value, n.inputs["Value"])
        return n.outputs[0]

    v1 = at_edge("INT", ev.outputs["Vertex Index 1"], y - 400)
    p1 = at_edge("FLOAT_VECTOR", ev.outputs["Position 1"], y - 600)
    p2 = at_edge("FLOAT_VECTOR", ev.outputs["Position 2"], y - 800)
    other = b.switch("VECTOR", ss.icmp(b, "EQUAL", v1, idx, x + 1000, y - 400), p1, p2, x + 1200, y - 400)
    faces = at_edge("INT", b.node("GeometryNodeInputMeshEdgeNeighbors", x + 600, y - 1000).outputs[0], y - 1000)
    on_border = ss.icmp(b, "EQUAL", faces, 1, x + 1000, y - 1000)
    sp = b.node("GeometryNodeSetPosition", x + 1400, y)
    b.link(sub.outputs[0], sp.inputs["Geometry"])
    b.link(b.boolean("AND", new, on_border, x + 1200, y - 200), sp.inputs["Selection"])
    b.link(other, sp.inputs["Position"])
    b.link(weld(b, sp.outputs["Geometry"], x + 1600, y), rout.inputs["Geometry"])
    return rout.outputs["Geometry"]


def height(b, ss, gi, normal, x, y):
    """Высота 0..1 в точке: картинка или шум."""
    div = ss.combine(b, gi(None, "Size"), b.math("MULTIPLY", gi(None, "Size"), gi(None, "Stretch"), x, y - 200),
                     gi(None, "Size"), x + 200, y - 200)

    def turn(v, yy):
        n = b.node("ShaderNodeVectorRotate", x + 200, yy, rotation_type="Z_AXIS")
        b.link(v, n.inputs["Vector"])
        b.link(gi(None, "Rotation"), n.inputs["Angle"])
        return n.outputs[0]

    p = b.vmath("DIVIDE", turn(b.node("GeometryNodeInputPosition", x, y).outputs[0], y), div, x + 400, y)
    noise = b.node("ShaderNodeTexNoise", x + 600, y)
    b.link(p, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = NOISE_SCALE
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.6
    rng = b.node("ShaderNodeMapRange", x + 800, y, interpolation_type="SMOOTHSTEP")
    b.link(noise.outputs[0], rng.inputs["Value"])
    rng.inputs["From Min"].default_value = 0.35
    rng.inputs["From Max"].default_value = 0.65

    # картинка: проекции вдоль X, Y, Z; вес — компонента нормали в 4-й степени
    c = ss.sep(b, p, x + 600, y - 400)
    w = ss.sep(b, turn(normal, y - 900), x + 400, y - 900)
    total, wsum = None, None
    for i, (u, v) in enumerate(((2, 1), (0, 2), (0, 1))):
        yy = y - 400 - 250 * i
        img = b.node("GeometryNodeImageTexture", x + 1000, yy, interpolation="Cubic", extension="REPEAT")
        b.link(gi(None, "Image"), img.inputs["Image"])
        b.link(ss.combine(b, c[u], c[v], 0.0, x + 800, yy), img.inputs["Vector"])
        sq = b.math("MULTIPLY", w[i], w[i], x + 1000, yy - 120)
        wi = b.math("MULTIPLY", sq, sq, x + 1200, yy - 120)
        part = b.math("MULTIPLY", img.outputs["Color"], wi, x + 1400, yy)
        total = part if total is None else b.math("ADD", total, part, x + 1600, yy)
        wsum = wi if wsum is None else b.math("ADD", wsum, wi, x + 1600, yy - 120)
    pic = b.math("DIVIDE", total, wsum, x + 1800, y - 700)
    info = b.node("GeometryNodeImageInfo", x + 1600, y - 200)
    b.link(gi(None, "Image"), info.inputs["Image"])
    return b.switch("FLOAT", ss.icmp(b, "GREATER_THAN", info.outputs["Width"], 0, x + 1800, y - 200),
                    rng.outputs["Result"], pic, x + 2000, y)


def build_group():
    ss = stone_builder()
    ss.SOCKETS[GROUP_NAME] = SOCKETS
    ng, b, gi = ss.begin(GROUP_NAME)

    b.section("Zone")
    nz = ss.sep(b, b.node("GeometryNodeInputNormal", 0, -200).outputs[0], 200, -200)[2]
    up = b.cmp("GREATER_THAN", nz, b.math("COSINE", gi(None, "Max Angle"), None, 200, -400), 400, -200)
    free = b.boolean("NOT", b.named(ENGRAVED, "BOOLEAN", 200, -600).outputs["Attribute"], None, 400, -600)
    part = b.node("GeometryNodeSeparateGeometry", 800, 0, domain="FACE")
    b.link(b.g("Geometry"), part.inputs["Geometry"])
    b.link(b.boolean("AND", up, free, 600, -200), part.inputs["Selection"])
    rest = part.outputs["Inverted"]
    # многоугольники после Boolean бывают вогнутыми: Subdivide через их центр вывернул бы грани
    tri = b.node("GeometryNodeTriangulate", 1000, 0)
    b.link(part.outputs["Selection"], tri.inputs["Mesh"])
    b.link(ss.icmp(b, "GREATER_THAN", b.node("GeometryNodeInputMeshFaceNeighbors", 600, -450).outputs["Vertex Count"],
                   4, 800, -450), tri.inputs["Selection"])
    zone = ss.store(b, tri.outputs[0], ATTR_N, "FLOAT_VECTOR", "POINT",
                    b.node("GeometryNodeInputNormal", 1000, -300).outputs[0], 1200, 0)
    rim = b.node("GeometryNodeSeparateGeometry", 1400, -400, domain="EDGE")
    b.link(zone, rim.inputs["Geometry"])
    b.link(border_edge(b, ss, 1000, -600), rim.inputs["Selection"])

    b.section("Refine")
    fine = refine(b, ss, zone, gi(None, "Subdivide"), 1800, 0)

    b.section("Height")
    nrm = b.vmath("NORMALIZE", b.named(ATTR_N, "FLOAT_VECTOR", 4200, -700).outputs["Attribute"], None, 4400, -700)
    h = height(b, ss, gi, nrm, 4600, -600)

    b.section("Displace")
    x = 7000
    prox = b.node("GeometryNodeProximity", x, -300, target_element="EDGES")
    b.link(rim.outputs["Selection"], prox.inputs[0])
    fade = b.node("ShaderNodeMapRange", x + 200, -300, interpolation_type="SMOOTHSTEP")
    b.link(prox.outputs["Distance"], fade.inputs["Value"])
    b.link(b.math("MAXIMUM", gi(None, "Edge Fade"), 1e-4, x, -500), fade.inputs["From Max"])
    amount = b.math("MULTIPLY", b.math("SUBTRACT", h, gi(None, "Midlevel"), x + 200, -600), gi(None, "Strength"),
                    x + 400, -600)
    amount = b.math("MULTIPLY", b.math("MULTIPLY", amount, fade.outputs["Result"], x + 600, -400),
                    gi(None, "Mask"), x + 800, -400)
    keep = ss.store(b, fine, ATTR_OFF, "FLOAT_VECTOR", "POINT",
                    b.vmath("SCALE", nrm, b.math("MULTIPLY", amount, -1.0, x + 800, -200), x + 1000, -200), x + 1000, 0)
    sp = b.node("GeometryNodeSetPosition", x + 1200, 0)
    b.link(keep, sp.inputs["Geometry"])
    b.link(b.vmath("SCALE", b.named(ATTR_OFF, "FLOAT_VECTOR", x + 800, -700).outputs["Attribute"], -1.0,
                   x + 1000, -700), sp.inputs["Offset"])
    # слияние усредняет координаты, и край зоны уходит на последний знак float: вернуть точно на место
    back = b.node("GeometryNodeProximity", x + 1200, -300, target_element="POINTS")
    b.link(rim.outputs["Selection"], back.inputs[0])
    exact = b.node("GeometryNodeSetPosition", x + 1400, 0)
    b.link(sp.outputs["Geometry"], exact.inputs["Geometry"])
    b.link(b.cmp("LESS_THAN", back.outputs["Distance"], SNAP, x + 1200, -500), exact.inputs["Selection"])
    b.link(back.outputs["Position"], exact.inputs["Position"])
    x += 200
    smf = b.node("GeometryNodeSetShadeSmooth", x + 1400, 0, domain="FACE")
    b.link(exact.outputs["Geometry"], smf.inputs["Mesh"])
    out = weld(b, ss.join(b, [rest, smf.outputs["Mesh"]], x + 1800, 0), x + 2000, 0)
    return ss.finish(b, ng, out, x + 2200)


def setup(ob, image=None, before=None):
    """Модификатор My_Relief_Texture на объект (уже есть — тот же)."""
    ng = bpy.data.node_groups.get(GROUP_NAME) or build_group()
    ob = bpy.data.objects[ob] if isinstance(ob, str) else ob
    md = next((m for m in ob.modifiers if m.type == "NODES" and m.node_group == ng), None)
    if md is None:
        ob.modifiers.new(GROUP_NAME, "NODES").node_group = ng
        if before:
            ob.modifiers.move(len(ob.modifiers) - 1, ob.modifiers.find(before))
        md = ob.modifiers[GROUP_NAME]
    if image is not None:
        keys = stone_builder().mods()[1].socket_keys(ng)
        image = bpy.data.images[image] if isinstance(image, str) else image
        getattr(md.properties.inputs, keys[(None, "Image")]).value = image
    ob.update_tag()
    print("Relief texture set up on '%s'" % ob.name)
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
