"""Рекламный облёт камерой: общий план, крупные планы камней, линия камней.

Коллекция `Camera Tour` с одной камерой `TourCam`: ракурсы SHOTS склеены по монтажу EDIT
(плавный разгон/торможение внутри плана, склейки между планами) и запечены в ключи
location + quaternion на каждый кадр — без цели и констрейнтов, чтобы вся анимация
камеры ушла в glTF одним треком.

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

# Вертикальное видео 9:16 (камера Sensor Fit по высоте, LENS 50)
RES = (1080, 1920)

# (имя, позиция, цель)
SHOTS = [
    # ряд не влезает в узкий кадр: проезд вдоль витрины спереди, от серёг к кулону
    ("01 Pan A",         (-36, -72, 22),  (-36, 3, 14)),
    ("02 Pan B",         (32, -72, 22),   (32, 3, 12)),
    ("03 Pendant A",     tuple(PEND + _rotz(_PN, -30) * 48 + Vector((0, 0, 6))), tuple(PEND)),
    ("04 Pendant B",     tuple(PEND + _rotz(_PN, 30) * 48 + Vector((0, 0, 6))),  tuple(PEND)),
    # ряд камней на шинке кольца (смотрят в +X) → вверх к центральному камню
    ("05 Ring Row A",    (21, 1, 9),      (9, 11, 3)),  # между кольцом и кулоном (x 10..25)
    ("06 Ring Row B",    (13, -24, 24),   tuple(RING_HEAD)),
    # серьга (смотрит в (0.37, −0.93)): подъём камеры от камня к швензе
    ("07 Earrings A",    tuple(EAR_L + _EN * 42 + Vector((0, 0, -2))), tuple(EAR_L + Vector((0, 0, 2)))),
    ("08 Earrings B",    tuple(EAR_L + _EN * 42 + Vector((0, 0, 16))), tuple(EAR_L + Vector((0, 0, 14)))),
    # финал: отъезд на кольцо в центре, по краям — соседние изделия
    ("09 Final",         (-2, -80, 26),   (-2, 3, 10)),
]

# Монтаж для TourCam: (ракурс, кадр); cut=True — склейка ПЕРЕД этим ключом
EDIT = [
    ("01 Pan A", 0, False), ("01 Pan A", 12, False),
    ("02 Pan B", 112, False),
    ("03 Pendant A", 113, True), ("04 Pendant B", 213, False),
    ("05 Ring Row A", 214, True), ("06 Ring Row B", 314, False),
    ("07 Earrings A", 315, True), ("08 Earrings B", 415, False),
    ("09 Final", 490, False),  # отъезд на кольцо
    ("09 Final", 528, False),  # задержка на финале 1.5 с (38 кадров); петля — склейка на 01
]


def _look(pos, tgt):
    """Матрица камеры в pos, смотрящей на tgt (верх — +Z)."""
    pos, tgt = Vector(pos), Vector(tgt)
    q = (tgt - pos).to_track_quat('-Z', 'Y')
    return Matrix.Translation(pos) @ q.to_matrix().to_4x4()


def _cam(name, coll):
    data = bpy.data.cameras.new(name)
    data.lens = LENS
    data.sensor_fit = 'VERTICAL'
    data.sensor_height = 36.0  # 36 мм по высоте кадра: вертикальный FOV 39.6°
    data.clip_start = 0.5
    data.clip_end = 2000.0
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    return ob


def _fcurves(ob):
    from bpy_extras import anim_utils
    ad = ob.animation_data
    return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves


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

    shots = {name: (pos, tgt) for name, pos, tgt in SHOTS}

    # Черновик: камера + цель через Track To, ключи по монтажу (Bezier = плавный разгон)
    cam = _cam("TourCam", coll)
    tgt_ob = bpy.data.objects.new("TourCam Target", None)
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
    for ob in (cam, tgt_ob):
        for fc in _fcurves(ob):
            for kp in fc.keyframe_points:
                if int(round(kp.co.x)) in cuts:
                    kp.interpolation = 'CONSTANT'  # склейка перед следующим ключом

    # Запекание в одну самостоятельную камеру: ключ на каждом кадре, без цели и
    # констрейнта — так её анимация целиком уходит в glTF.
    end = EDIT[-1][1]
    mats = []
    for f in range(end + 1):
        sc.frame_set(f)
        mats.append(cam.matrix_world.copy())
    cam.animation_data_clear()
    cam.constraints.remove(con)
    bpy.data.objects.remove(tgt_ob)
    cam.rotation_mode = 'QUATERNION'
    prev = None
    for f, m in enumerate(mats):
        loc, rot, _ = m.decompose()
        if prev is not None:
            rot.make_compatible(prev)  # без переворота знака кватерниона
        prev = rot
        cam.location = loc
        cam.rotation_quaternion = rot
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
    for fc in _fcurves(cam):
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT' if int(round(kp.co.x)) in cuts else 'LINEAR'

    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.fps = FPS
    sc.frame_start = 0
    sc.frame_end = EDIT[-1][1]
    sc.frame_set(0)
    print("Camera tour: 1 baked camera, %d shots, frames 0-%d" % (len(SHOTS), sc.frame_end))
