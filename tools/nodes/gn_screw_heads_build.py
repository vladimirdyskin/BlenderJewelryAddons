"""
My_Screw_Heads — «винты» по кругу кольца: кольцевая канавка и шлиц в центре.

Модификатор на самом кольце (после My_Ring и т. п.), вместо двух катеров с Array и Boolean.
Ось кольца — Y, центр в origin, первый винт сверху (+Z), винты по середине ширины (Y = 0).

Интерфейс (мм):
    Count        — число винтов, угол между ними считается сам
    Diameter     — наружный диаметр канавки (весь элемент)
    Groove Width — ширина кольцевого пропила; головка винта = Diameter - 2 * Groove Width
    Slot Width   — ширина пропила (шлица) в центре; идёт вдоль окружности кольца
    Groove Depth — глубина кольцевого пропила от поверхности кольца в центре винта
    Slot Depth   — глубина шлица в середине, отсчёт тот же

Поверхность каждый винт находит сам лучом снаружи к оси, поэтому при смене размера и толщины
кольца глубина сохраняется. Дно канавки плоское, дно шлица — дугой: к концам поднимается
пропорционально Slot Depth (профиль снят с ручного катера ObrCartier5mm). Ширина или глубина 0 — пропила нет.
Вложенные инстансы (камни) проходят мимо Boolean нетронутыми.

Boolean — Manifold: меш кольца должен быть замкнут. Канавки и шлицы перекрываются, а Manifold
не склеивает перекрытия внутри одного меша, поэтому они идут отдельными операндами (инстансами).

Запуск: setup(ring) — модификатор на объекте; publish() — на открытом MyAssets.blend.
Скрипт идемпотентен: группа пересобирается на месте, сокеты только добавляются.
"""
from pathlib import Path
import math
import runpy

import bpy

GROUP_NAME = "My_Screw_Heads"
CATALOG_ID = "0d8c4291-31b6-4372-87df-d74166d6de54"     # MyAsset
SEGMENTS = 96        # граней на окружность канавки
SHARP_ANGLE = 30.0   # градусы: острые рёбра у граней пропилов
SLOT_STEPS = 32      # отрезков дуги дна шлица
# дно шлица: подъём = ARC_RISE * Slot Depth * (t² - t³ / 3), t = |x| / (ARC_SPAN * радиус головки)
ARC_RISE = 0.4915    # 0.3047 мм при глубине 0.62
ARC_SPAN = 1.0725    # 1.3824 мм при радиусе головки 1.289
CUT = "_sh_cut"      # временный атрибут граней пропила

# (имя, тип, default, min, max)
SOCKETS = [
    ("Geometry", "NodeSocketGeometry", None, None, None),
    ("Count", "NodeSocketInt", 8, 0, 200),
    ("Diameter", "NodeSocketFloat", 3.22, 0.1, 50.0),
    ("Groove Width", "NodeSocketFloat", 0.32, 0.0, 10.0),
    ("Slot Width", "NodeSocketFloat", 0.37, 0.0, 10.0),
    ("Groove Depth", "NodeSocketFloat", 0.66, 0.0, 20.0),
    ("Slot Depth", "NodeSocketFloat", 0.62, 0.0, 20.0),
]


def build_group(name=GROUP_NAME):
    """Собрать (или пересобрать) My_Screw_Heads. Возвращает готовую группу."""
    helpers = runpy.run_path(str(Path(__file__).with_name("gn_facet_ring_build.py")))
    ng = helpers["new_group"](name, SOCKETS)
    b = helpers["Builder"](ng, "Sizes")
    m = b.fmath
    g = b.node("NodeGroupInput").outputs

    # --- размеры ---
    outer = m("MULTIPLY", g["Diameter"], 0.5)
    groove = m("MINIMUM", g["Groove Width"], m("MULTIPLY", outer, 0.9))
    head = m("SUBTRACT", outer, groove)                                 # радиус головки
    # углы шлица лежат внутри канавки: не выходят за её наружную стенку и не оставляют перемычек
    corner = m("SUBTRACT", outer, m("MULTIPLY", groove, 0.1))
    slot_max = m("MULTIPLY", m("SQRT", m("SUBTRACT", m("POWER", corner, 2.0), m("POWER", head, 2.0))), 1.96)
    # без канавки шлиц — просто паз внутри круга Diameter
    has_groove = m("MULTIPLY", m("GREATER_THAN", groove, 0.0), m("GREATER_THAN", g["Groove Depth"], 0.0))
    slot = m("MINIMUM", g["Slot Width"], b.switch(has_groove, outer, slot_max))
    slot_half = m("SQRT", m("SUBTRACT", m("POWER", corner, 2.0), m("POWER", m("MULTIPLY", slot, 0.5), 2.0)))

    # --- тела пропилов: Z — наружу от поверхности, X — вдоль окружности кольца ---
    b.section = "Cutters"

    def height(depth):
        """Высота и середина по Z: от дна до запаса над поверхностью."""
        return m("ADD", depth, outer), m("MULTIPLY", m("SUBTRACT", outer, depth), 0.5)

    def moved(geo, z):
        nd = b.chain(geo, "GeometryNodeTransform")
        b.link(b.vec(0.0, 0.0, z), nd.inputs["Translation"])
        return b.store(nd.outputs[0], CUT, True, "BOOLEAN")

    h, z = height(g["Groove Depth"])
    path = b.node("GeometryNodeCurvePrimitiveCircle", mode="RADIUS")
    path.inputs["Resolution"].default_value = SEGMENTS
    b.put(path.inputs["Radius"], m("SUBTRACT", outer, m("MULTIPLY", groove, 0.5)))
    prof = b.node("GeometryNodeCurvePrimitiveQuadrilateral", mode="RECTANGLE")
    b.put(prof.inputs["Width"], groove)
    b.put(prof.inputs["Height"], h)
    tube = b.chain(path.outputs["Curve"], "GeometryNodeCurveToMesh", "Curve")
    b.link(prof.outputs["Curve"], tube.inputs["Profile Curve"])
    groove_body = moved(tube.outputs["Mesh"], z)

    h, z = height(g["Slot Depth"])
    cube = b.node("GeometryNodeMeshCube")
    b.link(b.vec(m("MULTIPLY", slot_half, 2.0), slot, h), cube.inputs["Size"])
    cube.inputs["Vertices X"].default_value = SLOT_STEPS + 1
    xyz = b.chain(b.node("GeometryNodeInputPosition").outputs[0], "ShaderNodeSeparateXYZ", "Vector").outputs
    t = m("DIVIDE", m("ABSOLUTE", xyz["X"]), m("MULTIPLY", head, ARC_SPAN))
    rise = m("MULTIPLY", m("MULTIPLY", g["Slot Depth"], ARC_RISE),
             m("SUBTRACT", m("POWER", t, 2.0), m("DIVIDE", m("POWER", t, 3.0), 3.0)))
    arc = b.chain(cube.outputs["Mesh"], "GeometryNodeSetPosition")
    b.link(m("LESS_THAN", xyz["Z"], 0.0), arc.inputs["Selection"])      # только нижние точки
    b.link(b.vec(0.0, 0.0, rise), arc.inputs["Offset"])
    slot_body = moved(arc.outputs[0], z)

    # --- точки винтов на поверхности кольца ---
    b.section = "Points on the ring surface"
    parts = b.chain(g["Geometry"], "GeometryNodeSeparateComponents").outputs
    ring = parts["Mesh"]
    box = b.chain(ring, "GeometryNodeBoundBox")
    far = b.node("ShaderNodeVectorMath", operation="DISTANCE")
    b.link(box.outputs["Min"], far.inputs[0])
    b.link(box.outputs["Max"], far.inputs[1])
    far = far.outputs["Value"]                                          # заведомо снаружи кольца
    angle = m("MULTIPLY", b.node("GeometryNodeInputIndex").outputs[0],
              m("DIVIDE", 2.0 * math.pi, m("MAXIMUM", g["Count"], 1.0)))
    points = b.node("GeometryNodePoints")
    b.link(g["Count"], points.inputs["Count"])
    b.link(b.polar(angle, far, 0.0), points.inputs["Position"])
    ray = b.node("GeometryNodeRaycast")
    b.link(ring, ray.inputs["Target Geometry"])
    b.link(b.polar(angle, -1.0, 0.0), ray.inputs["Ray Direction"])
    b.link(far, ray.inputs["Ray Length"])
    on_ring = b.chain(points.outputs[0], "GeometryNodeSetPosition")
    b.link(ray.outputs["Is Hit"], on_ring.inputs["Selection"])
    b.link(ray.outputs["Hit Position"], on_ring.inputs["Position"])

    def placed(body, width, depth):
        nd = b.chain(on_ring.outputs[0], "GeometryNodeInstanceOnPoints", "Points")
        b.link(body, nd.inputs["Instance"])
        b.link(b.vec(0.0, angle, 0.0), nd.inputs["Rotation"])
        b.link(m("MULTIPLY", m("GREATER_THAN", width, 0.0), m("GREATER_THAN", depth, 0.0)), nd.inputs["Selection"])
        return nd.outputs["Instances"]

    grooves = placed(groove_body, groove, g["Groove Depth"])
    slots = placed(slot_body, slot, g["Slot Depth"])

    # --- вычитание; края пропилов острые, стенки гладкие ---
    b.section = "Cut"
    cut = b.node("GeometryNodeMeshBoolean", operation="DIFFERENCE", solver="MANIFOLD")
    b.link(ring, cut.inputs["Mesh 1"])
    b.link(grooves, cut.inputs["Mesh 2"])
    b.link(slots, cut.inputs["Mesh 2"])
    # у катеров материала нет, и Boolean даёт стенкам номер несуществующего слота — ставим первый слот кольца
    mat = b.chain(cut.outputs["Mesh"], "GeometryNodeSetMaterialIndex")
    b.link(b.named(CUT, "BOOLEAN"), mat.inputs["Selection"])
    smooth = b.chain(mat.outputs[0], "GeometryNodeSetShadeSmooth", "Mesh", domain="FACE")
    b.link(b.named(CUT, "BOOLEAN"), smooth.inputs["Selection"])
    # на рёбрах атрибут граней истинен, если пропилу принадлежит хотя бы одна из соседних граней
    edge_angle = b.node("GeometryNodeInputMeshEdgeAngle").outputs["Unsigned Angle"]
    sharp = b.chain(smooth.outputs[0], "GeometryNodeSetShadeSmooth", "Mesh", domain="EDGE")
    b.link(m("MULTIPLY", b.named(CUT, "BOOLEAN"), m("GREATER_THAN", edge_angle, math.radians(SHARP_ANGLE))),
           sharp.inputs["Selection"])
    sharp.inputs["Shade Smooth"].default_value = False
    clean = b.chain(sharp.outputs[0], "GeometryNodeRemoveAttribute")
    clean.inputs["Name"].default_value = CUT
    out = b.node("NodeGroupOutput")
    b.link(b.join(clean.outputs[0], parts["Curve"], parts["Instances"]), out.inputs["Geometry"])

    b.layout()
    print("Node group '%s' rebuilt: %d nodes" % (name, len(ng.nodes)))
    return ng


def setup(ob, values=None):
    """Модификатор My_Screw_Heads на кольце ob; values — {имя входа: значение}."""
    ng = bpy.data.node_groups.get(GROUP_NAME) or build_group()
    md = next((x for x in ob.modifiers if x.type == "NODES" and x.node_group == ng), None)
    if md is None:
        md = ob.modifiers.new("Screw Heads", "NODES")
        md.node_group = ng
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
