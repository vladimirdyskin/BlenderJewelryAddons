"""Рекламный облёт камерой: общий план, крупные планы камней, линия камней.

Коллекция `Camera Tour`:
  - `Shot NN …` — статичные камеры, по одной на ключевой ракурс (они же — Camera Views
    для iJewel: позиция + точка взгляда в custom prop `tour_target`);
  - `TourCam` + `TourCam Target` — камера для просмотра/рендера в Blender: летит по тем же
    ракурсам с плавным разгоном/торможением, между планами — склейки (CONSTANT).

Ракурсы заданы в мм в мировых координатах сцены RingPear4 (центры камней измерены
по depsgraph). Изделия не трогаются. Повторный прогон пересобирает коллекцию.

Запуск через MCP: exec(open(path).read(), ns); ns["main"](). Откат: ns["remove"]().
"""
import bpy
from mathutils import Matrix, Vector

FPS = 25
COLL = "Camera Tour"
LENS = 50.0

# Центры камней (мир, мм) и направления «лица» камня — замер в RingPear4
PEND = Vector((34.08, -0.58, 6.4))      # Pear_10ct, кулон
RING_HEAD = Vector((0.0, 2.87, 10.42))  # Pear_5ct, кольцо


def _rotz(v, deg):
    return Matrix.Rotation(__import__("math").radians(deg), 3, 'Z') @ v


_PN = Vector((-0.39, -0.92, 0.0))  # нормаль камня кулона
EAR_L = Vector((-43.37, -4.26, 7.33))   # Pear_2ct, левая серьга
EAR_R = Vector((-24.46, 4.86, 7.33))    # правая
_EN = Vector((0.37, -0.93, 0.0))        # куда смотрят серьги

# (имя, позиция, цель)
SHOTS = [
    ("01 Wide",          (-5, -165, 60),  (-4, 3, 9)),
    ("02 Push In",       (-2, -95, 38),   (-2, 3, 9)),
    ("03 Pendant A",     tuple(PEND + _rotz(_PN, -30) * 48 + Vector((0, 0, 6))), tuple(PEND)),
    ("04 Pendant B",     tuple(PEND + _rotz(_PN, 30) * 48 + Vector((0, 0, 6))),  tuple(PEND)),
    # ряд камней на шинке кольца (смотрят в +X) → вверх к центральному камню
    ("05 Ring Row A",    (21, 1, 9),      (9, 11, 3)),  # между кольцом и кулоном (x 10..25)
    ("06 Ring Row B",    (13, -24, 24),   tuple(RING_HEAD)),
    # серьги смотрят в (0.37, −0.93): проезд вдоль пары спереди
    ("07 Earrings A",    tuple(EAR_L + _EN * 45 + Vector((0, 0, 8))), tuple(EAR_L)),
    ("08 Earrings B",    tuple(EAR_R + _EN * 45 + Vector((0, 0, 8))), tuple(EAR_R)),
]

# Монтаж для TourCam: (ракурс, кадр); cut=True — склейка ПЕРЕД этим ключом
EDIT = [
    ("01 Wide", 0, False), ("01 Wide", 12, False),
    ("02 Push In", 112, False),
    ("03 Pendant A", 113, True), ("04 Pendant B", 213, False),
    ("05 Ring Row A", 214, True), ("06 Ring Row B", 314, False),
    ("07 Earrings A", 315, True), ("08 Earrings B", 415, False),
    ("01 Wide", 490, False),   # отъезд на общий план — петля
]


def _look(pos, tgt):
    """Матрица камеры в pos, смотрящей на tgt (верх — +Z)."""
    pos, tgt = Vector(pos), Vector(tgt)
    q = (tgt - pos).to_track_quat('-Z', 'Y')
    return Matrix.Translation(pos) @ q.to_matrix().to_4x4()


def _cam(name, coll):
    data = bpy.data.cameras.new(name)
    data.lens = LENS
    data.clip_start = 0.5
    data.clip_end = 2000.0
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    return ob


def remove():
    coll = bpy.data.collections.get(COLL)
    if not coll:
        return
    for ob in list(coll.objects):
        data = ob.data
        bpy.data.objects.remove(ob)
        if data and data.users == 0:
            bpy.data.cameras.remove(data)
    bpy.data.collections.remove(coll)
    print("Camera tour removed")


def main():
    sc = bpy.context.scene
    remove()
    coll = bpy.data.collections.new(COLL)
    sc.collection.children.link(coll)

    shots = {}
    for name, pos, tgt in SHOTS:
        ob = _cam("Shot " + name, coll)
        ob.matrix_world = _look(pos, tgt)
        ob["tour_target"] = tgt
        shots[name] = (pos, tgt)

    # Камера просмотра: позиция + цель через Track To
    cam = _cam("TourCam", coll)
    tgt_ob = bpy.data.objects.new("TourCam Target", None)
    tgt_ob.empty_display_size = 2.0
    coll.objects.link(tgt_ob)
    con = cam.constraints.new('TRACK_TO')
    con.target = tgt_ob
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'

    cuts = set()
    for name, f, cut in EDIT:
        pos, tgt = shots[name]
        cam.location = pos
        tgt_ob.location = tgt
        cam.keyframe_insert("location", frame=f)
        tgt_ob.keyframe_insert("location", frame=f)
        if cut:
            cuts.add(f - 1)
    # Склейка: отрезок, который кончается на кадре f-1, держится до f (CONSTANT)
    for ob in (cam, tgt_ob):
        ad = ob.animation_data
        from bpy_extras import anim_utils
        bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        for fc in bag.fcurves:
            for kp in fc.keyframe_points:
                if int(round(kp.co.x)) in cuts:
                    kp.interpolation = 'CONSTANT'

    sc.camera = cam
    sc.render.fps = FPS
    sc.frame_start = 0
    sc.frame_end = EDIT[-1][1]
    sc.frame_set(0)
    print("Camera tour: %d shots, frames 0-%d" % (len(SHOTS), sc.frame_end))
