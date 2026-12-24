"""
Каст с крапанами из четырёх групп — модификаторы одного стека на одном объекте:
    My_Stone -> My_Stone_Prongs -> My_Stone_Cast -> My_Setting_Bool.
Та же геометрия, что у монолитов My_Round_Cast (tools/nodes/gn_round_cast_build.py) и My_Gem_Cast
(tools/nodes/gn_gem_cast_build.py), только для двух огранок: Round и Emerald.

Канал данных — атрибуты на инстансе камня (домен INSTANCE), как у связки My_Gems_Curve:
    gem_r (W/2, > 0 — это камень), gem_size (Width), gem_length, gem_cut (0 Round, 1 Emerald),
    gem_table, gem_culet (мм, Bounding Box камня-единицы * Width), gem_crown (путь по короне:
    Width * (0.5 - край площадки); Round — max length(xy) вершин площадки, Emerald — max |x|),
    gem_cx, gem_cy (срез угла изумруда вдоль X и вдоль Y, мм; Round — 0), set_tilt, set_below,
    set_subdiv, set_on. Следующие группы читают их одним значением: индекс первого инстанса
    с gem_r > 0 (Attribute Statistic) -> Sample Index. На инстансе камня не делать Remove Attribute /
    Merge by Distance / Set Material / Delete Geometry — JewelCraft должен видеть инстанс Diam.

My_Stone: камень-единица Diam (габарит XY 1 x 1 по центру, рундист на z = 0). Diam пуст (или без
    меша) — встроенный камень огранки Cut: Round — RWPRound, Emerald — Unit Emerald (builtin_stone);
    объекты записаны в узле, с ассетом приходят в файл сами. Stone Material: задан — Set Material на
    показанном камне (инстанс становится копией меша, JewelCraft такой камень не видит); пуст — камень
    не трогается. «Пуст» узлами: грань пробной сетки после Set Material(пусто) попадает в Material
    Selection без материала. ShowStone — инстанс
    объекта Diam с масштабом (W, L, sz); выключен — невидимый носитель: инстанс меша Diam
    (Object Info без As Instance -> Geometry to Instance) с масштабом 0. Атрибуты те же, камень
    восстанавливается сбросом матрицы инстанса на масштаб (W, L, sz). Round: L = W.
    Правило входов: на каждой огранке вход либо работает, либо спрятан из панели модификатора (cut_input: вход висит
        на Menu Switch от Cut, и Blender сам убирает его там, где он не нужен). У всех входов формы 0 — как у камня.
        Проверка — tools/tests/test_stone_params.py.
    Length — все, кроме Round (у него L = W).
    Squareness (Cushion, Oval), %: камень и его контур квадратнее — точки по радиусу к суперэллипсу степени
    n0 (0 %, как сейчас: кушон CUSHION_N0, овал OVAL_N0) .. CUSHION_N1 (100 %).
    Corner (все с углами, то есть кроме Round, Oval, Cushion), мм: длина скоса угла на рундисте; 0 — как у камня.
    Emerald, Asscher, Octagon, Radiant, Flanders меняют свой скос (у Radiant, Flanders грани павильона и короны при
    этом гнутся, замер: до 10° в 0.5-1.75 исходного скоса), остальным острые вершины срезаются.
    Taper Angle (TAPER_CUTS — четырёхугольные), градусы: наклон каждой боковой стороны к оси; 0 — как у камня.
    Side Bulge (BULGE_CUTS — все, кроме Round и Oval), %: выпуклость сторон сверху в % ширины сверх своей; минус —
    вогнутость. Габарит остаётся Width x Length. У Trillion грани остаются плоскими. Сверху ограничено BULGE_MAX.
    Girdle (все), мм: средняя толщина рундиста; 0 — как у камня. Всё над рундистом поднимается (gem_lift), с Height
    полная высота остаётся Height. У Cushion и Heart рундист волной: самое тонкое место тоньше заданного.
    Squareness / Corner / Taper Angle / Side Bulge / Girdle в работе — камень инстанс изменённой копии
    меша (JewelCraft не видит).
    Height — полная высота камня (от калетты до площадки), мм: масштаб по Z sz = Height / высота камня-единицы,
    камень растягивается целиком (как масштаб Z у камня JewelCraft) и остаётся инстансом; 0 — sz = W
    (пропорция огранки). gem_table, gem_culet считаются с sz, сам sz — атрибут gem_sz: по нему следующие
    группы восстанавливают меш камня и масштабируют Cutter (у камня без gem_sz — W).
    Срез угла изумруда — по мешу: среди вершин с |y| >= 0.5 - EPS max |x| = 0.5 - cx, и наоборот.
My_Stone_Prongs: низ крапана плоский на gem_culet - set_below, вровень с низом каста: клетка строится ниже на
    ø tan |T|, после Subdivision вершины ниже этой плоскости поднимаются на неё (Flat Foot).
    Клетка build_prong_cage из gn_round_cast_build.py (Set = set_on), сдвиг и наклон,
    Subdivision Surface уровнем set_subdiv (0 — голая клетка с crease_edge). Места: Round — Count
    точек на окружности W/2 + ø * (0.5 - I/100), поворот ° Z; Emerald — 4 середины срезов углов
    + n * ø * (0.5 - I/100), n — наружная нормаль среза. Ось X крапана — по n.
    Layout: By Cut — места огранки, как описано выше (Count действует у Round и Marquise, ° Z — у Round); By Count —
    Count крапанов поровну по длине контура любой огранки, ° Z двигает их вдоль контура (0 — от +X, 90° — от +Y),
    место ближе SITE_SNAP к острой вершине встаёт на неё.
    Aim Center (только огранки с контуром): ось X крапана — от нормали контура (0) к радиусу от центра камня (100 %).
    Foot Offset (мм): нога крапана к центру камня (-) / наружу (+) по его оси X: 0 на плоскости рундиста, полный у стопы,
    линейно — стопа сходится с кастом, который в углах с Tilt уходит внутрь быстрее крапана (Round, Claw, Tab);
    у V-крапана — так же, по биссектрисе угла.
    Tip = Claw — крапан-коготь (build_claw_cage), клетка 16 вершин: без Set — прямое острие (4 кольца:
    основание, шейка, плечо на площадке + Above Table, кончик на Claw Length ø выше, Claw Tip % от hb);
    Set — коготь дугой по прежним крапанам Владимира (4 кольца: пятка, колено, плечо на рундисте,
    кончик-клин): верх крюка на Set Height % высоты площадки, остриё на Set Cover % пути по короне,
    Claw Bow — выгиб ноги наружу от прямой (мм), Claw Swell — утолщение у колена (%). Round — как был.
    Места крапанов: вершины без рёбер собственного меша объекта (мм) > вершины без рёбер Outline > встроенные;
    место — его проекция на предел петли рундиста (поставленная примерно точка садится на рундист).
    Путь по короне на контуре — свой у каждого места (до края площадки по нормали места), один на все —
    минимум; корона когтя на контуре начинается с верха рундиста у места с кратчайшим путём.
My_Stone_Cast: стенка как у монолитов (верх Z Offset, низ gem_culet - set_below, наклон set_tilt,
    высота не меньше MIN_CAST), прорезь посередине высоты. Одна ветка на обе огранки: путь из
    8 точек x профиль 4 точки через Curve to Mesh (только топология), на точке пути P (контур) и
    B (сдвиг на единицу отступа), на точке профиля (d, z): Set Position = P + B d на высоте z.
    Round: P = dir W/2 / CAST_SHRINK, B = dir / CAST_SHRINK, dir через 45°, crease 1 на рёбрах вдоль
    пути. Emerald: P — вершины восьмиугольника рундиста, B = (n1 + n2) / (1 + n1 . n2) (точная
    митра), crease 1 на всех рёбрах.
    Type = Bezel — глухой каст: тот же путь, профиль 7 точек (клетка 56 вершин), d — от контура
    рундиста наружу, z — от плоскости рундиста; h = gem_table, c = gem_crown, zb = gem_culet -
    set_below, zt = Height% h, cov = Bezel Cover% c, clr = BEZEL_CLEAR * W, d_out(z) = Wall + z tan T,
    d_in(z) = d_out(z) - (Wall + Seat), верх — плоскость через (0, zt), наружу вниз на BEZEL_BEVEL.
        Не Set: (d_out(zb), zb), (Wall, 0), верх снаружи и внутри при d_out(zt) / d_in(zt),
            (d_in(zt/2), zt/2), (d_in(0), 0), (d_in(zb), zb).
        Set: губа (-cov, zt) — (-cov, 0) уходит в камень (рез камнем даёт контакт ровно на cov),
            наружный верх d3 = d_out(zt) - (cov + clr). Низ открыт (трубка), прорези нет.
        Своя посадка (как у My_Setting_Bool, общие помощники stone_mesh / seat_operands): Bezel Cutter
        или авто-катер (копия камня калеттой над верхом каста), Set — оболочка камня и Bezel Cutter
        ниже рундиста. Камень в потоке помечается set_seated — My_Setting_Bool посадку и оболочку камня
        не режет второй раз. В режиме Stones носителя в потоке нет — пометить нечего.
    Type = Basket — корзинка: два замкнутых ранта по тому же пути (клетка 2 x 8 x 4 = 64), сечение t x Rail
        (t = Cast Thickness), наружная линия d_out(z) = XY Offset + z tan T (рант идёт по наклону крапанов);
        верхний — верх на Z Offset, нижний — низ на gem_culet - set_below; Rail не больше высоты каста.
        Upper Rail выключен — только нижний рант (клетка 8 x 4 = 32).
        Rail Shape Round — круглый/овальный провод (SubD без crease вдоль пути, клетка больше в RAIL_EDGE),
        Flat — точный прямоугольник (crease вдоль пути). Emerald — углы пути острые. Посадку режет
        My_Setting_Bool, прорези нет.
    Предел сужения (рамка Offset Limit): сторона пути, которая при отступе внутрь (Tilt, толщина) стала бы короче
        CAST_KEEP своей длины, схлопывается: цепочка таких сторон сходится в точку пересечения отступов соседних
        сторон, точки цепочки — её уменьшенная копия (самопересечение внутренней стенки изумруда 8 x 10 при Tilt 14°,
        плечи острия триллианта). Пока стороны не короче KEEP — геометрия прежняя.
    Edge Round (set_round) > 0 — рёбра каста скруглены: вместо crease у каждого угла сечения две опорные точки
        на EDGE_HOLD * Edge Round от него (не дальше HOLD_MAX стороны) — hold_corners; грани остаются плоскими
        и на месте, срезается сам угол (около 0.35 Edge Round у прямого). Круглый рант — без них. Вертикальные
        рёбра: так же опорные точки пути у острой вершины с поворотом меньше 60° (срезы изумруда, ашера,
        октагона), у глухого каста — у всех острых; прямые и острые углы остальных типов остаются острыми
        (в них стоят крапана, скругление отодвинуло бы угол каста от крапана). У глухого каста острыми остаются
        наружное ребро на рундисте и внутренний угол губы Set (размер Wall и заход Bezel Cover точные).
        Рёбра булеанов (прорезь, посадка, край расточки) не скругляются. Edge Round 0 — клетка прежняя.
    Stones (у Prongs и Cast): задан — атрибуты камня с вычисленной геометрии этого объекта, своя
    геометрия переносится в координаты своего объекта (Transform у Object Info Relative).
My_Setting_Bool: меш — металл, инстансы проходят нетронутыми и присоединяются в конце.
    set_subdiv = 0 (камень есть) — всё насквозь без изменений. Металл — острова (Mesh Island ->
    Split to Instances), каждый — отдельный операнд Manifold.
    BoolCutter: Union(острова) - посадка - общие резаки. Посадка без Set: Cutter * (W, L, W) или
        авто-катер My_Gem_Cast (оболочка камня * CUTTER_GROW по XY и его копии над верхом металла);
        Set: оболочка камня * SET_GROW по XY и Cutter ниже z = -SET_CLIP * W (Cutter пуст — без
        пересечения: Intersect с пустым операндом даёт сам ящик).
    Без BoolCutter: оболочки отдельно, каждый остров минус (общие резаки + оболочка камня при Set) —
        For Each по инстансам-островам; вычитать нечего — металл как есть.
    Общие резаки: BoolObject и объекты BoolCollection (Relative, Separate Children) — отдельные
    операнды, при любом BoolCutter. Камень для оболочек — копия инстанса камня из потока.
    Затем Smooth by Angle 30°, Realize All; ShowCutter показывает использованные операнды посадки.
    Камень с set_seated (посажен глухим кастом): без посадки и оболочки камня, union и общие резаки — как обычно.

Интерфейс: ensure_interface из gn_round_cast_build.py (ключ — панель + имя, сокеты только
добавляются, узлы пересобираются). Cut (Menu Switch): значение на модификаторах запоминается
до пересборки и возвращается после (новые id пунктов меню). Помощник B — gn_prongs_build.py.
"""

import bpy
import importlib.util
import os
from math import atan2, pi, sin, tan

REPO = os.path.expanduser("~/GitHub/BlenderJewelryAddons")
PRONGS_PATH = os.path.join(REPO, "tools", "nodes", "gn_prongs_build.py")
ROUND_PATH = os.path.join(REPO, "tools", "nodes", "gn_round_cast_build.py")
GEM_PATH = os.path.join(REPO, "tools", "nodes", "gn_gem_cast_build.py")
OUTLINE_PATH = os.path.join(REPO, "jewel_tools", "gem_outline.py")

STONE, PRONGS, CAST, BOOL = "My_Stone", "My_Stone_Prongs", "My_Stone_Cast", "My_Setting_Bool"
ORDER = (STONE, PRONGS, CAST, BOOL)
# номера пунктов не менять: на модификаторах хранится имя пункта, а gem_cut — номер (Round 0, Emerald 1)
CUTS = ["Round", "Emerald", "Oval", "Pear",
        # этап 2 — в порядке parametric_gems, только дописываются в конец
        "Cushion", "Marquise", "Princess", "Baguette", "Square", "Asscher", "Radiant", "Flanders", "Octagon",
        "Heart", "Trillion", "Trilliant", "Triangle",
        # своя огранка без шаблона parametric_gems: камень и контур строит taper_objects
        "Taper"]
# места крапанов по умолчанию для всех огранок (Outline <Cut>), в настоящих пропорциях камня
# base_width x base_length: diag — 4 точки предела к диагоналям габарита; corners — острые вершины;
# cuts — середины 4 кратчайших пролётов угол-угол; tips — 3 дальних острых вершины не ближе 60°;
# even — от дальнего острого угла поровну по длине контура; третий элемент — какие из шагов оставить
# (груша: остриё и два на головке, без боковых — так стоит в библиотеке Владимира)
RULES = {"ROUND": ("diag",), "OVAL": ("diag",), "CUSHION": ("diag",),
         "PEAR": ("even", 5, (0, 2, 3)), "MARQUISE": ("even", 6), "HEART": ("even", 5),
         "PRINCESS": ("corners",), "BAGUETTE": ("corners",), "SQUARE": ("corners",),
         "TRILLION": ("tips", 3), "TRIANGLE": ("tips", 3), "TRILLIANT": ("tips", 3),
         "EMERALD": ("cuts",), "ASSCHER": ("cuts",), "RADIANT": ("cuts",), "FLANDERS": ("cuts",), "OCTAGON": ("cuts",),
         "TAPER": ("corners",)}
# наборы мест по числу крапанов (вход Count у My_Stone_Prongs): число -> номера мест правила RULES. У контура
# с наборами места каждого набора — свои вершины с атрибутом site_n = число набора (повторы положений —
# в разных наборах); Count берёт набор с ближайшим числом, поровну — меньший. Огранка без наборов — крапан
# на каждом месте; Count действует только в Layout = By Count. Маркиз: 2 — острия, 4 — на дугах, 6 — все
SITE_SETS = {"MARQUISE": {2: (0, 3), 4: (1, 2, 4, 5), 6: (0, 1, 2, 3, 4, 5)}}
# Taper — трапеция ступенчатой огранки: основания вдоль Y (длинное на x = -W/2, короткое на x = +W/2),
# TAPER_RATIO — короткое основание / длинное; пропорции ширина : длина — TAPER_SIZE (как камень Taper Владимира)
TAPER_RATIO = 0.735
# Squareness кушона: контур рундиста встроенного кушона близок к суперэллипсу |x|^n + |y|^n = 0.5^n с n = CUSHION_N0
# (радиус предела петли на 45° — 0.555); Squareness 100 % — n = CUSHION_N1 (почти квадрат со скруглёнными углами).
# Овал — эллипс (замер предела петли: n = 2), 100 % — тот же CUSHION_N1
CUSHION_N0, CUSHION_N1 = 2.87, 8.0
OVAL_N0 = 2.0
# Corner — скос угла рундиста; ступенчатые огранки — сдвиг вдоль скоса, CORNER_FAN — веером из центра (у них вершины
# на осях и диагоналях); катет скоса не больше CORNER_MAX половины стороны. Radiant, Flanders — тоже веером, но с
# изгибом: их грани пересекают лучи веера, плоскими их не оставляет ни один сдвиг вершин. Замер (наибольший изгиб
# грани при скосе 0.2 / 0.5 / 1.5 / 2 исходного): Radiant 21 / 10 / 7 / 14°, Flanders 26 / 6.5 / 6 / 32°; сетка
# через концы скоса и сдвиг ступенчатых гнут сильнее
CORNER_CUTS = ("Emerald", "Asscher", "Octagon", "Radiant", "Flanders")
CORNER_FAN = ("Octagon", "Radiant", "Flanders")
CORNER_MAX = 0.95
TAPER_MIN = 0.4     # Taper Angle: короткое основание не меньше этой доли длинного (около 0.36 схлопывается киль)
TAPER_SIZE = (0.6, 1.0)
# доли ширины: рундист, корона, павильон; ступени (доля высоты, отступ внутрь в долях полуширины)
TAPER_GIRDLE, TAPER_CROWN, TAPER_PAVILION = 0.04, 0.20, 0.444
TAPER_TABLE = 0.38
TAPER_STEPS = ((0.41, 0.30), (0.77, 0.64))
# Trillion: вершины треугольника на радиусе TRI_R, стороны — дуги со стрелой TRI_S0 от хорды (замер встроенного
# камня; ширина 1, длина TRI_Q). Точки камня в секторе: ось u — на середину стороны, v — поперёк, z.
TRI_Q = 0.971745133
TRI_R, TRI_A = 3 ** -0.5, 3 ** -0.5 / 2
TRI_S0, TRI_S_MIN = 0.1057, 0.004
TRI_GMID = 0.0158                   # между верхом и низом рундиста
TRI_TABLE = (0.1849, 0.0, 0.120168)
TRI_CULET = (0.0, 0.0, -0.401195)
TRI_CROWN, TRI_PAV = (0.240989, 0.27024, 0.09625), (0.052385, 0.058305, -0.347906)   # внутренние вершины
TRI_CHAMFER_KX = 0.2                # срез вершин (Corner) длиной c уменьшает ширину на TRI_CHAMFER_KX * c (замер)
TRI_TOP = ((0.394395, 0.0, 0.03083), (0.350032, 0.306249, 0.029575), (0.288675, 0.5, 0.031659))   # рундист: середина
TRI_BOT = ((0.394395, 0.0, 0.0), (0.350032, 0.306249, 0.0), (0.288675, 0.5, 0.0))   # стороны, четверть, вершина
# Общие изменения формы (shape_stages): у каких огранок какой вход работает. Остальным он не нужен по форме, и
# вход гасится (cut_input): Blender прячет его из панели модификатора, пока выбрана такая огранка
SQUARE_CUTS = ("Cushion", "Oval")
BULGE_TIP = ("Pear", "Marquise", "Heart")               # бок между самым широким местом и остриём
BULGE_BOX = ("Emerald", "Cushion", "Princess", "Baguette", "Square", "Asscher", "Radiant", "Flanders", "Taper")
# стороны правильного N-угольника: N, угол нормали первой стороны, длина / ширина, апофема (ширина 1)
BULGE_FAN = {"Octagon": (8, 0.0, 1.0, 0.5), "Trilliant": (3, pi / 2, 0.9306, 0.3528),
             "Triangle": (3, pi / 2, 0.75 ** 0.5, 0.75 ** 0.5 / 3)}
BULGE_CUTS = BULGE_TIP + BULGE_BOX + tuple(BULGE_FAN) + ("Trillion",)
STRAIGHT_CUTS = tuple(c for c in BULGE_BOX if c != "Cushion") + tuple(BULGE_FAN)    # стороны без своих промежуточных точек
CHAMFER_CUTS = ("Pear", "Marquise", "Heart", "Princess", "Baguette", "Square", "Taper", "Trillion", "Triangle")
# Trilliant: угол — излом из двух отрезков. Конец стороны P, середина угла M в секторе стороны (u — по нормали, v — вдоль)
TRLT_P, TRLT_M = (0.3426, 0.396), (0.28875, 0.5)
TAPER_RINGS = ("Emerald", "Baguette", "Square", "Asscher")          # ступени: сторона ступени остаётся параллельной рундисту
TAPER_CUTS = TAPER_RINGS + ("Princess", "Radiant", "Flanders", "Octagon", "Cushion", "Taper")
# Side Bulge не больше BULGE_MAX (доля ширины): дальше контур перестаёт быть выпуклым — октагон уже круг, у маркиза, груши
# и сердца остриё исчезло. BULGE_FADE — степень спада сдвига от рундиста к площадке и калетте (BULGE_FAN)
BULGE_MAX = {"Octagon": 0.035, "Marquise": 0.06, "Pear": 0.07, "Heart": 0.07, "Princess": 0.06}
BULGE_FADE = 3.0
BULGE_LEVEL = 3      # Side Bulge прямых сторон: камень делится на 2 ** BULGE_LEVEL отрезков по стороне
BULGE_LOOP = 2       # ... контур — на 2 ** BULGE_LOOP
CHAMFER_LEG = (0.45, 0.8)    # срез острого угла (Corner) — не дальше этой доли отрезка контура до соседнего острого угла / до гладкой точки
NO_OUTLINE = ("ROUND", "EMERALD")   # свои ветки без контура (Outline пуст) — как были
SITE_STEPS = 64                     # точек предела на пролёт петли при выборе мест
EPS = 1e-4          # отбор вершин рундиста камня-единицы (|x| или |y| у края габарита)

# (имя, тип, default, min, max, панель, subtype); default меню — после сборки (пункты известны тогда)
STONE_SOCKETS = [
    ("Cut", "NodeSocketMenu", None, None, None, None, None),
    ("Diam", "NodeSocketObject", None, None, None, None, None),
    ("ShowStone", "NodeSocketBool", True, None, None, None, None),
    ("Outline", "NodeSocketObject", None, None, None, None, None),
    ("Width", "NodeSocketFloat", 2.0, 0.3, 30.0, "Stone", None),
    ("Length", "NodeSocketFloat", 3.0, 0.3, 30.0, "Stone", None),
    ("Height", "NodeSocketFloat", 0.0, 0.0, 60.0, "Stone", None),
    ("Squareness", "NodeSocketFloat", 0.0, 0.0, 100.0, "Stone", "PERCENTAGE"),
    ("Corner", "NodeSocketFloat", 0.0, 0.0, None, "Stone", None),
    ("Taper Angle", "NodeSocketFloat", 0.0, 0.0, 1.3963, "Stone", "ANGLE"),
    ("Side Bulge", "NodeSocketFloat", 0.0, -8.0, 15.0, "Stone", "PERCENTAGE"),
    ("Girdle", "NodeSocketFloat", 0.0, 0.0, 10.0, "Stone", None),
    ("Stone Material", "NodeSocketMaterial", None, None, None, "Stone", None),
    ("Tilt", "NodeSocketFloat", 0.0524, None, None, "Setting", "ANGLE"),
    ("Below Culet", "NodeSocketFloat", 0.4, 0.0, None, "Setting", None),
    ("Subdivision", "NodeSocketInt", 2, 0, 4, "Setting", None),
    ("Set", "NodeSocketBool", False, None, None, "Setting", None),
    ("Edge Round", "NodeSocketFloat", 0.08, 0.0, None, "Setting", None),
]
PRONGS_SOCKETS = [
    ("Tip", "NodeSocketMenu", None, None, None, None, None),
    ("Stones", "NodeSocketObject", None, None, None, None, None),
    ("Smooth", "NodeSocketBool", True, None, None, "Prongs", None),
    ("Layout", "NodeSocketMenu", None, None, None, "Prongs", None),
    ("Count", "NodeSocketInt", 4, 2, 20, "Prongs", None),
    ("° Z", "NodeSocketFloat", 0.7854, None, None, "Prongs", "ANGLE"),
    ("ø", "NodeSocketFloat", 0.5, 0.1, None, "Prongs", None),
    ("Intersection", "NodeSocketFloat", 25.0, 0.0, 100.0, "Prongs", "PERCENTAGE"),
    ("Above Table", "NodeSocketFloat", 0.0, None, None, "Prongs", None),
    ("Set Cover", "NodeSocketFloat", 40.0, 0.0, 100.0, "Prongs", "PERCENTAGE"),
    ("Set Height", "NodeSocketFloat", 80.0, 0.0, 200.0, "Prongs", "PERCENTAGE"),
    ("Claw Length", "NodeSocketFloat", 0.9, 0.2, 3.0, "Prongs", None),
    ("Claw Tip", "NodeSocketFloat", 15.0, 5.0, 60.0, "Prongs", "PERCENTAGE"),
    ("Claw Bow", "NodeSocketFloat", 0.0, 0.0, None, "Prongs", None),
    ("Claw Swell", "NodeSocketFloat", 0.0, 0.0, 100.0, "Prongs", "PERCENTAGE"),
    ("Tab Width", "NodeSocketFloat", 1.2, 0.2, None, "Prongs", None),
    ("V at Corners", "NodeSocketBool", False, None, None, "Prongs", None),
    ("V Length", "NodeSocketFloat", 1.0, 0.2, None, "Prongs", None),
    ("V Thickness", "NodeSocketFloat", 0.5, 0.2, None, "Prongs", None),
    ("Aim Center", "NodeSocketFloat", 0.0, 0.0, 100.0, "Prongs", "PERCENTAGE"),
    ("Foot Offset", "NodeSocketFloat", 0.0, None, None, "Prongs", None),
    ("Material", "NodeSocketMaterial", None, None, None, "Prongs", None),
]
TIPS = ["Round", "Claw", "Tab"]
LAYOUTS = ["By Cut", "By Count"]
SITE_SNAP = 0.03     # By Count: место ближе этой доли ширины к острому углу контура садится на угол
EDGE_HOLD = 1.5     # опорные петли у рёбер новых деталей — на EDGE_HOLD * Edge Round от ребра (мм, не от размера)
HOLD_MAX = 0.4      # опорная точка каста — не дальше этой доли стороны от её конца
CORNER_SOFT = 0.5   # вертикальное ребро каста скругляется, если cos поворота пути в вершине больше (поворот < 60°)
CAST_KEEP = 0.1     # сторона пути каста при отступе внутрь не короче этой доли своей длины (срез угла не выворачивается)
CAST_LOCAL = 0.1    # ... если сжимается раньше соседней стороны хотя бы на эту долю своего отступа схлопывания
CLAW_KNEE = 0.45    # колено когтя — на этой доле высоты ноги ниже рундиста (у прежних крапанов Владимира)
CLAW_SHOULDER = 0.1 # плечо когтя — кольцо на оси на CLAW_SHOULDER * ø над плоскостью рундиста, вертикальное
CLAW_BACK = 0.15    # спинка кончика-клина — на CLAW_BACK * ø внутрь от оси
# предел SubD угловой вершины клетки (спинка, остриё): W_OWN своя + W_SIDE вершина той же грани кончика +
# W_SIDE ближняя вершина плеча + W_FAR дальняя вершина плеча; подобрано замером захода и верха крюка
CLAW_W_OWN, CLAW_W_SIDE, CLAW_W_FAR = 0.60, 0.19, 0.02
CLAW_TOP = 0.965    # верх сглаженного крюка выше предела вершины спинки: предел ставится на CLAW_TOP высоты (замер)
CLAW_TIP_SINK = 0.02   # остриё когтя утоплено в корону на CLAW_TIP_SINK * ø: глубже — рез камнем укорачивает заход
CLAW_NECK = 0.6     # шейка заготовки — на CLAW_NECK * ø ниже плеча
CLAW_NECK_SIZE = (6.0 - 1.0 - 0.9) / 4.0   # полуразмер шейки / hb: предел (hb + 4 шейка + 0.9 hb) / 6 = hb
CLAW_SINK = 0.05    # кольца когтя на короне утоплены по -N на CLAW_SINK * ø (контакт даёт рез камнем)
CAST_SOCKETS = [
    ("Type", "NodeSocketMenu", None, None, None, None, None),
    ("Stones", "NodeSocketObject", None, None, None, None, None),
    ("Smooth", "NodeSocketBool", True, None, None, "Cast", None),
    ("Z Offset", "NodeSocketFloat", -0.15, None, None, "Cast", None),
    ("XY Offset", "NodeSocketFloat", -0.05, None, None, "Cast", None),
    ("Cast Thickness", "NodeSocketFloat", 0.4, 0.0, None, "Cast", None),
    ("CastBool", "NodeSocketBool", True, None, None, "Cast", None),
    ("HeightBool", "NodeSocketFloat", 0.4, None, None, "Cast", None),
    ("OffsetBool", "NodeSocketFloat", 0.0, None, None, "Cast", None),
    ("Material", "NodeSocketMaterial", None, None, None, "Cast", None),
    ("Wall", "NodeSocketFloat", 0.45, 0.0, None, "Bezel", None),
    ("Seat", "NodeSocketFloat", 0.3, 0.0, None, "Bezel", None),
    ("Height", "NodeSocketFloat", 60.0, 0.0, 200.0, "Bezel", "PERCENTAGE"),
    ("Bezel Cover", "NodeSocketFloat", 15.0, 0.0, 100.0, "Bezel", "PERCENTAGE"),
    ("ShowCutter", "NodeSocketBool", False, None, None, "Bezel", None),
    ("Bezel Cutter", "NodeSocketObject", None, None, None, "Bezel", None),
    ("Rail", "NodeSocketFloat", 0.5, 0.2, 3.0, "Basket", None),
    ("Rail Shape", "NodeSocketMenu", None, None, None, "Basket", None),
    ("Upper Rail", "NodeSocketBool", True, None, None, "Basket", None),
    ("Crown Depth", "NodeSocketFloat", 1.0, 0.0, None, "Crown", None),
]
CAST_TYPES = ["Wall", "Bezel", "Basket", "Crown"]
CROWN_SOFT = 0.3    # мм: скругление дна V короны между крапанами (по длине контура)
CROWN_REFINE = 2    # линейное измельчение стенки короны перед сдвигом верха (уровни Subdivide Mesh)
CROWN_POW = 1.3     # профиль выреза: глубина * tri ** CROWN_POW (у крапана полого, к середине — V, как макет)
RAIL_SHAPES = ["Round", "Flat"]
RAIL_EDGE = 12.0 / 11.0   # круглый рант: предел SubD 4-точечного сечения — 11/12 полуразмера (середина стороны)
BEZEL_BEVEL = 20.0 * pi / 180.0   # верх глухого каста — плоскость через (0, zt), наружу вниз на 20°
BEZEL_CLEAR = 0.01                # clr = 0.01 Width: край расточки авто-катера (CUTTER_GROW 1.02)
BOOL_SOCKETS = [
    ("Smooth", "NodeSocketBool", True, None, None, None, None),
    ("Realize All", "NodeSocketBool", False, None, None, None, None),
    ("ShowCutter", "NodeSocketBool", False, None, None, "Bool", None),
    ("Cutter", "NodeSocketObject", None, None, None, "Bool", None),
    ("BoolCutter", "NodeSocketBool", True, None, None, "Bool", None),
    ("BoolObject", "NodeSocketObject", None, None, None, "Bool", None),
    ("BoolCollection", "NodeSocketCollection", None, None, None, "Bool", None),
]
CUTTER = "My_Stone_Cutter"
SEAT_IN = 0.002     # мм: при конусе под рундистом (Hole Top > 0) копия камня в посадке уже трубы на столько
# катер на отдельном объекте (вход Stones — объект со стеком My_Stone, Stones Collection — коллекция таких
# объектов: катеры всех камней сразу), все размеры в мм
CUTTER_SOCKETS = [
    ("Stones", "NodeSocketObject", None, None, None, None, None),
    ("Stones Collection", "NodeSocketCollection", None, None, None, None, None),
    ("Girdle Offset", "NodeSocketFloat", 0.02, None, None, "Girdle", None),
    ("Girdle Top", "NodeSocketFloat", 0.3, 0.0, None, "Girdle", None),
    ("Girdle Bottom", "NodeSocketFloat", 0.0, 0.0, None, "Girdle", None),
    ("Handle", "NodeSocketBool", True, None, None, "Handle", None),
    ("Handle Top", "NodeSocketFloat", 1.0, 0.0, None, "Handle", None),
    ("Handle Offset", "NodeSocketFloat", 0.0, None, None, "Handle", None),
    ("Handle Bottom", "NodeSocketFloat", 0.0, 0.0, None, "Handle", None),
    ("Seat Depth", "NodeSocketFloat", 0.0, 0.0, None, "Seat", None),
    ("Hole", "NodeSocketBool", True, None, None, "Hole", None),
    ("Hole Size", "NodeSocketFloat", 50.0, 1.0, 100.0, "Hole", "PERCENTAGE"),
    ("Hole Top", "NodeSocketFloat", 0.0, 0.0, None, "Hole", None),
    ("Hole Bottom", "NodeSocketFloat", 1.0, 0.0, None, "Hole", None),
]
SOCKETS = {STONE: STONE_SOCKETS, PRONGS: PRONGS_SOCKETS, CAST: CAST_SOCKETS, BOOL: BOOL_SOCKETS,
           CUTTER: CUTTER_SOCKETS}

# атрибуты инстанса камня: (имя, тип)
ATTRS = [("gem_r", "FLOAT"), ("gem_size", "FLOAT"), ("gem_length", "FLOAT"), ("gem_cut", "INT"),
         ("gem_table", "FLOAT"), ("gem_culet", "FLOAT"), ("gem_crown", "FLOAT"), ("gem_cx", "FLOAT"),
         ("gem_cy", "FLOAT"), ("set_tilt", "FLOAT"), ("set_below", "FLOAT"), ("set_subdiv", "INT"),
         ("set_on", "BOOLEAN"), ("set_round", "FLOAT"), ("gem_sz", "FLOAT"), ("gem_lift", "FLOAT")]

TOOLTIPS = {
    STONE: {
        ("Stone", "Length"): "Round: length is always equal to Width",
        ("Stone", "Height"): "Full height, table to culet, mm. 0 = proportion of the cut",
        ("Stone", "Squareness"): "Cushion, Oval: 0 = as cut, 100 = almost square",
        ("Stone", "Corner"): "Length of the cut corner on the girdle, mm. 0 = as cut. Sharp corners and tips get a straight cut",
        ("Stone", "Taper Angle"): "Angle of the long sides to the stone axis. 0 = as cut",
        ("Stone", "Side Bulge"): "Extra bulge of the sides, % of width. 0 = as cut, minus = flatter or concave. Capped where the outline would stop being convex",
        ("Stone", "Girdle"): "Girdle thickness, mm. 0 = as cut. With Height set the full height stays the same",
        ("Setting", "Set"): "Stone is set: prong tips and bezel lip are bent over the crown",
        ("Setting", "Edge Round"): "Rounding of the edges of cast, tab and V prongs, mm. Round and claw prongs have no edges",
    },
    PRONGS: {
        ("Prongs", "Layout"): "By Cut: places typical for the cut (Count works for Round and Marquise). "
                              "By Count: Count prongs evenly along the girdle of any cut, turned by \u00b0 Z",
        ("Prongs", "Count"): "By Count: any cut. By Cut: Round, and Marquise 2 / 4 / 6",
        ("Prongs", "\u00b0 Z"): "Turns the row of prongs along the girdle: 0 = +X, 90 = +Y. By Count: any cut. By Cut: Round",
        ("Prongs", "Above Table"): "Prong height above the table before setting (Set off)",
        ("Prongs", "Set Cover"): "Set on: how far the tip reaches over the crown",
        ("Prongs", "Set Height"): "Set on: height of the bent tip, % of the crown height",
        ("Prongs", "Claw Length"): "Claw before setting (Set off)",
        ("Prongs", "Claw Bow"): "Claw with Set on",
        ("Prongs", "Claw Swell"): "Claw with Set on",
        ("Prongs", "V at Corners"): "V prong where a prong stands on a sharp corner of the stone",
        ("Prongs", "Aim Center"): "Turns prongs from the girdle normal to the stone center. "
                                  "No change where both directions are the same (Round, Square)",
    },
}
_MODS = {}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def mods():
    """B (gn_prongs_build), клетка крапана и ensure_interface (gn_round_cast_build), камень-единица
    (gn_gem_cast_build)."""
    if not _MODS:
        _MODS["pr"] = load_module("gn_prongs_ref", PRONGS_PATH)
        _MODS["rc"] = load_module("gn_round_cast_ref", ROUND_PATH)
        _MODS["gc"] = load_module("gn_gem_cast_ref", GEM_PATH)
    return _MODS["pr"], _MODS["rc"], _MODS["gc"]


# --- помощники сборки (поверх B) ---------------------------------------------------------------

def combine(b, vx, vy, vz, x, y):
    n = b.node("ShaderNodeCombineXYZ", x, y)
    for sock, v in zip(n.inputs, (vx, vy, vz)):
        b._set(sock, v)
    return n.outputs[0]


def sep(b, v, x, y):
    n = b.node("ShaderNodeSeparateXYZ", x, y)
    b.link(v, n.inputs[0])
    return n.outputs


def madd(b, a, m, c, x, y):
    """a * m + c"""
    n = b.node("ShaderNodeMath", x, y, operation="MULTIPLY_ADD")
    for sock, v in zip(n.inputs, (a, m, c)):
        b._set(sock, v)
    return n.outputs[0]


def vma(b, a, m, c, x, y):
    """a * m + c (вектора)"""
    n = b.node("ShaderNodeVectorMath", x, y, operation="MULTIPLY_ADD")
    for sock, v in zip(n.inputs, (a, m, c)):
        b._set(sock, v)
    return n.outputs["Vector"]


def icmp(b, op, a, v, x, y):
    n = b.node("FunctionNodeCompare", x, y, data_type="INT", operation=op)
    ab = [s for s in n.inputs if s.enabled]
    b._set(ab[0], a)
    b._set(ab[1], v)
    return n.outputs["Result"]


def transform(b, geo, x, y, translation=None, rotation=None, scale=None):
    n = b.node("GeometryNodeTransform", x, y)
    b.link(geo, n.inputs["Geometry"])
    for sock, v in (("Translation", translation), ("Rotation", rotation), ("Scale", scale)):
        if v is not None:
            b._set(n.inputs[sock], v)
    return n.outputs["Geometry"]


def axis_angle(b, axis, angle, x, y):
    n = b.node("FunctionNodeAxisAngleToRotation", x, y)
    n.inputs["Axis"].default_value = axis
    b.link(angle, n.inputs["Angle"])
    return n.outputs["Rotation"]


def store(b, geo, name, dtype, domain, value, x, y):
    n = b.node("GeometryNodeStoreNamedAttribute", x, y, data_type=dtype, domain=domain)
    n.inputs["Name"].default_value = name
    b.link(geo, n.inputs["Geometry"])
    b._set(n.inputs["Value"], value)
    return n.outputs["Geometry"]


def attr(b, name, dtype, x, y):
    return b.named(name, dtype, x, y).outputs["Attribute"]


def join(b, geos, x, y):
    n = b.node("GeometryNodeJoinGeometry", x, y)
    for g in reversed(geos):
        b.link(g, n.inputs["Geometry"])
    return n.outputs["Geometry"]


def boolean(b, op, a, cutters, x, y):
    _pr, rc, _gc = mods()
    n = b.node("GeometryNodeMeshBoolean", x, y, operation=op, solver=rc.SOLVER)
    if a is not None:
        b.link(a, n.inputs["Mesh 1"])
    for c in cutters:
        b.link(c, n.inputs["Mesh 2"])
    return n.outputs["Mesh"]


def gate(b, cond, geo, x, y):
    """выключено — пустая геометрия"""
    n = b.node("GeometryNodeSwitch", x, y, input_type="GEOMETRY")
    b.link(cond, n.inputs["Switch"])
    b.link(geo, n.inputs["True"])
    return n.outputs["Output"]


def object_info(b, sock, space, x, y, instance=True):
    n = b.node("GeometryNodeObjectInfo", x, y, transform_space=space)
    n.inputs["As Instance"].default_value = instance
    b.link(sock, n.inputs["Object"])
    return n


def has_instances(b, geo, x, y):
    n = b.node("GeometryNodeAttributeDomainSize", x, y, component="INSTANCES")
    b.link(geo, n.inputs["Geometry"])
    return icmp(b, "GREATER_THAN", n.outputs["Instance Count"], 0, x + 200, y)


def stat(b, geo, value, selection, domain, out, x, y):
    n = b.node("GeometryNodeAttributeStatistic", x, y, data_type="FLOAT", domain=domain)
    b.link(geo, n.inputs["Geometry"])
    if selection is not None:
        b.link(selection, n.inputs["Selection"])
    b.link(value, b.enabled(n, "Attribute"))
    return b.enabled_out(n, out)


def index_switch(b, dtype, index, values, x, y):
    n = b.node("GeometryNodeIndexSwitch", x, y, data_type=dtype)
    while len(n.index_switch_items) < len(values):
        n.index_switch_items.new()
    b._set(n.inputs["Index"], index)
    for i, v in enumerate(values):
        b._set(n.inputs[i + 1], v)
    return n.outputs[0]


def lattice(b, nx, ny, nz, x, y):
    """Решётка-куб nx x ny x nz вершин (грани наружу). -> геометрия, номера вершины по X, Y, Z (поля)."""
    cube = b.node("GeometryNodeMeshCube", x, y)
    cube.inputs["Size"].default_value = (nx - 1.0, ny - 1.0, nz - 1.0)
    for sock, n in (("Vertices X", nx), ("Vertices Y", ny), ("Vertices Z", nz)):
        cube.inputs[sock].default_value = n
    p = sep(b, b.node("GeometryNodeInputPosition", x, y - 200).outputs[0], x + 200, y - 200)
    ids = [b.math("ROUND", b.math("ADD", p[a], (n - 1) / 2.0, x + 400, y - 200 - 150 * k), None, x + 600,
                  y - 200 - 150 * k) for k, (a, n) in enumerate((("X", nx), ("Y", ny), ("Z", nz)))]
    return cube.outputs["Mesh"], ids


def hold_crease(b, geo, er, x, y):
    """crease_edge решётки: Edge Round 0 — 1 на всех рёбрах (точный многогранник), иначе 0 (опорные петли)."""
    return store(b, geo, "crease_edge", "FLOAT", "EDGE", b.cmp("LESS_EQUAL", er, 0.0, x, y - 200), x, y)


def hold_corners(b, curve, hh, pos, lerp, x, y, sharp=None, clear=(), ends_of=None):
    """Замкнутая ломаная -> у каждой вершины (sharp задан — только у вершин с sharp > 0.5) две опорные точки
    на её сторонах: на hh от вершины, но не дальше HOLD_MAX стороны. Subdivide Curve с двумя разрезами даёт
    порядок «вершина, две новые, вершина…», новые ставятся в долю t стороны. pos — поле настоящего положения
    вершины; None — Position, тогда точки и передвигаются. lerp — [(имя, тип)] атрибутов точки: у опорной —
    между значениями концов стороны в той же доле t (читаются с вершин, а они не меняются). clear — имена
    FLOAT-атрибутов, которые у опорных точек обнуляются (Subdivide Curve их интерполирует). ends_of — имя
    FLOAT-атрибута вершины: у каждой точки пишутся <имя>a, <имя>b — его значения у концов её стороны (у вершины —
    она сама и следующая) и _sc_t — доля стороны."""
    sub = b.node("GeometryNodeSubdivideCurve", x, y)
    b.link(curve, sub.inputs["Curve"])
    sub.inputs["Cuts"].default_value = 2
    r = b.math("FLOORED_MODULO", b.node("GeometryNodeInputIndex", x, y - 200).outputs[0], 3.0, x + 200, y - 200)
    ends = []
    for k, off in enumerate((b.math("MULTIPLY", r, -1.0, x + 400, y - 200), b.math("SUBTRACT", 3.0, r, x + 400, y - 360))):
        n = b.node("GeometryNodeOffsetPointInCurve", x + 600, y - 200 - 160 * k)
        b.link(off, n.inputs["Offset"])
        ends.append(n.outputs["Point Index"])
    place = pos is None
    if place:
        pos = b.node("GeometryNodeInputPosition", x, y - 500).outputs[0]
    pa = b.at_index(pos, ends[0], "FLOAT_VECTOR", x + 800, y - 200)
    pb = b.at_index(pos, ends[1], "FLOAT_VECTOR", x + 800, y - 360)
    ln = b.math("MAXIMUM", b.vmath("DISTANCE", pa, pb, x + 1000, y - 200), 1e-6, x + 1200, y - 200)
    f = b.math("MINIMUM", b.math("DIVIDE", hh, ln, x + 1400, y - 200), HOLD_MAX, x + 1600, y - 200)
    t = index_switch(b, "FLOAT", r, [0.0, f, b.math("SUBTRACT", 1.0, f, x + 1600, y - 360)], x + 1800, y - 200)
    tv = combine(b, t, t, t, x + 2000, y - 200)
    geo = sub.outputs["Curve"]
    if place:
        sp = b.node("GeometryNodeSetPosition", x + 2400, y)
        b.link(geo, sp.inputs["Geometry"])
        b.link(vma(b, b.vmath("SUBTRACT", pb, pa, x + 2000, y - 400), tv, pa, x + 2200, y - 300), sp.inputs["Position"])
        geo = sp.outputs["Geometry"]
    for i, (name, dtype) in enumerate(lerp):
        yy = y - 700 - 300 * i
        va = b.at_index(attr(b, name, dtype, x + 600, yy), ends[0], dtype, x + 800, yy)
        vb = b.at_index(attr(b, name, dtype, x + 600, yy - 140), ends[1], dtype, x + 800, yy - 140)
        geo = store(b, geo, name, dtype, "POINT", vma(b, b.vmath("SUBTRACT", vb, va, x + 1000, yy), tv, va, x + 1200, yy),
                    x + 2600 + 200 * i, y)
    for i, name in enumerate(clear):
        geo = store(b, geo, name, "FLOAT", "POINT",
                    index_switch(b, "FLOAT", r, [attr(b, name, "FLOAT", x + 2600, y - 300 - 200 * i), 0.0, 0.0],
                                 x + 2800, y - 300 - 200 * i), x + 3200 + 200 * i, y)
    if ends_of is not None:
        v0 = attr(b, ends_of, "FLOAT", x + 600, y - 2200)
        for i, (sfx, end) in enumerate((("a", ends[0]), ("b", ends[1]))):
            geo = store(b, geo, ends_of + sfx, "FLOAT", "POINT", b.at_index(v0, end, "FLOAT", x + 800, y - 2200 - 160 * i),
                        x + 3400 + 200 * i, y)
        geo = store(b, geo, "_sc_t", "FLOAT", "POINT", t, x + 3800, y)
    if sharp is not None:
        keep = index_switch(b, "FLOAT", r, [1.0, b.at_index(sharp, ends[0], "FLOAT", x + 800, y - 1800),
                                            b.at_index(sharp, ends[1], "FLOAT", x + 800, y - 1960)], x + 1000, y - 1800)
        cut = b.node("GeometryNodeDeleteGeometry", x + 4000, y, domain="POINT")
        b.link(geo, cut.inputs["Geometry"])
        b.link(b.cmp("LESS_THAN", keep, 0.5, x + 1200, y - 1800), cut.inputs["Selection"])
        geo = cut.outputs["Geometry"]
    return geo


def subd(b, geo, level, x, y):
    n = b.node("GeometryNodeSubdivisionSurface", x, y)
    b.link(geo, n.inputs["Mesh"])
    b.link(level, n.inputs["Level"])
    b.link(attr(b, "crease_edge", "FLOAT", x - 200, y - 200), n.inputs["Edge Crease"])
    n.inputs["Limit Surface"].default_value = True
    return n.outputs["Mesh"]


def smooth(b, geo, flag, x, y):
    """Smooth by Angle 30°, как у монолитов"""
    _pr, rc, _gc = mods()
    sm_f = b.node("GeometryNodeSetShadeSmooth", x, y - 300, domain="FACE")
    b.link(geo, sm_f.inputs["Mesh"])
    sm_e = b.node("GeometryNodeSetShadeSmooth", x + 200, y - 300, domain="EDGE")
    b.link(sm_f.outputs["Mesh"], sm_e.inputs["Mesh"])
    b.link(b.cmp("LESS_EQUAL", b.node("GeometryNodeInputMeshEdgeAngle", x, y - 500).outputs["Unsigned Angle"],
                 rc.SMOOTH_ANGLE, x + 200, y - 500), sm_e.inputs["Shade Smooth"])
    return b.switch("GEOMETRY", flag, geo, sm_e.outputs["Mesh"], x + 400, y)


def finish(b, ng, out, x):
    b.frame = None
    gout = b.node("NodeGroupOutput", x, 0)
    b.link(out, gout.inputs["Geometry"])
    print("Node group '%s' rebuilt: %d nodes" % (ng.name, len(ng.nodes)))
    return ng


def begin(name):
    """Интерфейс (сокеты только добавляются), узлы с нуля. -> ng, b, gi(панель, имя)"""
    pr, rc, _gc = mods()
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    rc.SOCKETS, rc.OBSOLETE = SOCKETS[name], []
    rc.ensure_interface(ng)
    ng.is_modifier = True
    for (panel, sock), text in TOOLTIPS.get(name, {}).items():
        rc.socket_items(ng)[(panel, sock)].description = text
    ng.nodes.clear()
    b = pr.B(ng, -400)
    keys = rc.socket_keys(ng)

    def gi(panel, sock):
        return next(s for s in b.gin.outputs if s.identifier == keys[(panel, sock)])
    return ng, b, gi


# --- чтение атрибутов камня ---------------------------------------------------------------------

def read_stone(b, geo, x, y, attrs=ATTRS):
    """Атрибуты первого инстанса с gem_r > 0 одним значением; 'found' — камень есть."""
    b.section("Stone Attributes")
    r = attr(b, "gem_r", "FLOAT", x, y - 200)
    idx = stat(b, geo, b.node("GeometryNodeInputIndex", x, y - 360).outputs[0],
               b.cmp("GREATER_THAN", r, 0.0, x + 200, y - 200), "INSTANCE", "Min", x + 400, y)
    out = {"found": b.cmp("GREATER_THAN", stat(b, geo, r, None, "INSTANCE", "Max", x + 400, y + 300), 0.0,
                          x + 600, y + 300)}
    for i, (name, dtype) in enumerate(attrs):
        yy = y - 200 * i
        n = b.node("GeometryNodeSampleIndex", x + 800, yy, data_type=dtype, domain="INSTANCE")
        b.link(geo, n.inputs["Geometry"])
        b.link(attr(b, name, dtype, x + 600, yy - 60), b.enabled(n, "Value"))
        b.link(idx, n.inputs["Index"])
        out[name] = b.enabled_out(n, "Value")
    return out


def stone_source(b, gi, x, y):
    """Камень с объекта Stones (если на нём есть камень) или из потока. -> геометрия, с объекта ли"""
    b.section("Stone Source")
    info = object_info(b, gi(None, "Stones"), "ORIGINAL", x, y, instance=False)
    geo = info.outputs["Geometry"]
    use_obj = b.cmp("GREATER_THAN", stat(b, geo, attr(b, "gem_r", "FLOAT", x, y - 200), None, "INSTANCE", "Max",
                                         x + 200, y), 0.0, x + 400, y)
    return b.switch("GEOMETRY", use_obj, b.g("Geometry"), geo, x + 600, y), use_obj


def to_self_space(b, gi, use_obj, geo, x, y):
    """Из координат объекта Stones в координаты своего объекта (Transform у Object Info Relative)."""
    rel = object_info(b, gi(None, "Stones"), "RELATIVE", x, y - 300)
    tf = b.node("GeometryNodeTransform", x + 200, y)
    tf.inputs["Mode"].default_value = "Matrix"
    b.link(geo, tf.inputs["Geometry"])
    b.link(rel.outputs["Transform"], tf.inputs["Transform"])
    return b.switch("GEOMETRY", use_obj, geo, tf.outputs["Geometry"], x + 400, y)


def finish_metal(b, gi, panel, v, use_obj, geo, x, stream=None):
    """Материал, сглаживание, нет камня — ничего, в свои координаты, + поток."""
    b.section("Output")
    mat = b.node("GeometryNodeSetMaterial", x, 0)
    b.link(geo, mat.inputs["Geometry"])
    b.link(gi(panel, "Material"), mat.inputs["Material"])
    geo = smooth(b, mat.outputs["Geometry"], gi(panel, "Smooth"), x + 200, 0)
    geo = gate(b, v["found"], geo, x + 600, 0)
    geo = to_self_space(b, gi, use_obj, geo, x + 800, 0)
    return join(b, [b.g("Geometry") if stream is None else stream, geo], x + 1400, 0)


def stone_sz(b, v, x, y):
    """Масштаб камня по Z: gem_sz (вход Height), а у камня без него (My_Stone до входа Height) — Width."""
    return b.switch("FLOAT", b.cmp("GREATER_THAN", v["gem_sz"], 0.0, x, y), v["gem_size"], v["gem_sz"], x + 200, y)


def stone_mesh(b, geo, w, ln, sz, x, y):
    """Меш камня из потока: копия первого инстанса с gem_r > 0, матрица — масштаб (W, L, sz), Realize.
    Удаление — только на копии, сам инстанс камня в потоке не трогается."""
    b.section("Stone Mesh")
    parts = b.node("GeometryNodeSeparateComponents", x - 200, y)
    b.link(geo, parts.inputs["Geometry"])
    insts = parts.outputs["Instances"]
    is_stone = b.cmp("GREATER_THAN", attr(b, "gem_r", "FLOAT", x, y - 200), 0.0, x + 200, y - 200)
    first = b.node("GeometryNodeDeleteGeometry", x + 400, y, domain="INSTANCE")
    b.link(insts, first.inputs["Geometry"])
    idx = stat(b, insts, b.node("GeometryNodeInputIndex", x, y - 400).outputs[0], is_stone,
               "INSTANCE", "Min", x + 200, y - 400)
    b.link(b.cmp("NOT_EQUAL", b.node("GeometryNodeInputIndex", x + 200, y - 600).outputs[0], idx, x + 400, y - 400),
           first.inputs["Selection"])
    reset = b.node("GeometryNodeSetInstanceTransform", x + 600, y)
    b.link(first.outputs["Geometry"], reset.inputs["Instances"])
    m = b.node("FunctionNodeCombineTransform", x + 600, y - 300)
    b.link(combine(b, w, ln, sz, x + 400, y - 600), m.inputs["Scale"])
    b.link(m.outputs["Transform"], reset.inputs["Transform"])
    real = b.node("GeometryNodeRealizeInstances", x + 800, y)
    b.link(reset.outputs["Instances"], real.inputs["Geometry"])
    return real.outputs["Geometry"]


def seat_operands(b, stone, w, ln, sz, culet, top, cutter_obj, set_on, enable, x, y):
    """Посадка камня: без Set — объект-катер * (W, L, sz) или авто-катер (оболочка камня * CUTTER_GROW
    по XY и его копии, поднятой калеттой на top); Set — оболочка камня * SET_GROW по XY и катер ниже
    z = -SET_CLIP * W отдельным операндом. enable выкл — посадки нет.
    -> [операнды], оболочка камня (операнд Set), условие оболочки."""
    _pr, rc, gc = mods()
    b.section("Seat")
    given = transform(b, object_info(b, cutter_obj, "ORIGINAL", x, y).outputs["Geometry"], x + 200, y,
                      scale=combine(b, w, ln, sz, x, y - 200))
    has_given = has_instances(b, given, x + 200, y + 200)
    grown = transform(b, stone, x, y - 400, scale=(gc.CUTTER_GROW, gc.CUTTER_GROW, 1.0))
    # копия целиком над металлом: калетта на top
    lifted = transform(b, grown, x + 200, y - 500,
                       translation=combine(b, 0.0, 0.0, b.math("SUBTRACT", top, culet, x, y - 700), x + 200, y - 700))
    auto = b.node("GeometryNodeConvexHull", x + 600, y - 400)
    b.link(join(b, [grown, lifted], x + 400, y - 400), auto.inputs["Geometry"])
    cutter = b.switch("GEOMETRY", has_given, auto.outputs["Convex Hull"], given, x + 800, y)
    hull = b.node("GeometryNodeConvexHull", x + 400, y - 900)
    b.link(transform(b, stone, x + 200, y - 900, scale=(rc.SET_GROW, rc.SET_GROW, 1.0)), hull.inputs["Geometry"])
    hull_on = b.boolean("AND", set_on, enable, x + 400, y - 1050)
    set_hull = gate(b, hull_on, hull.outputs["Convex Hull"], x + 600, y - 900)
    box = b.node("GeometryNodeMeshCube", x + 400, y - 1200)
    side = b.math("MULTIPLY", b.math("MAXIMUM", w, ln, x, y - 1200), 4.0, x + 200, y - 1200)
    b.link(combine(b, side, side, side, x + 200, y - 1360), box.inputs["Size"])
    drop = madd(b, side, -0.5, b.math("MULTIPLY", w, -rc.SET_CLIP, x + 200, y - 1520), x + 400, y - 1450)
    below = transform(b, box.outputs["Mesh"], x + 600, y - 1200, translation=combine(b, 0.0, 0.0, drop,
                                                                                       x + 600, y - 1450))
    # катер пуст — пересечение не делать: Intersect с пустым операндом возвращает сам ящик
    low = gate(b, has_given, boolean(b, "INTERSECT", None, [given, below], x + 800, y - 1200), x + 1000, y - 1200)
    seat = [gate(b, enable, b.switch("GEOMETRY", set_on, cutter, low, x + 1000, y), x + 1200, y), set_hull]
    return seat, set_hull, hull_on


# --- контур огранки из потока (Oval, Pear, ... или Outline у Round / Emerald) -------------------------

LIMIT_RES = 64           # точек предела на пролёт петли (как My_Gem_Cast)
MITER_LIMIT = 4.0        # предел выноса в острой вершине


def outline_mesh(b, geo, w, ln, x, y):
    """Меш контура из второго носителя (инстанс с gem_outline > 0): копия, матрица — масштаб (W, L, 1),
    Realize (прототип в мм, как base у My_Gem_Cast). -> меш, есть ли контур."""
    b.section("Outline Mesh")
    parts = b.node("GeometryNodeSeparateComponents", x - 200, y)
    b.link(geo, parts.inputs["Geometry"])
    insts = parts.outputs["Instances"]
    tag = attr(b, "gem_outline", "FLOAT", x, y - 200)
    is_o = b.cmp("GREATER_THAN", tag, 0.0, x + 200, y - 200)
    found = b.cmp("GREATER_THAN", stat(b, insts, tag, None, "INSTANCE", "Max", x + 200, y + 200), 0.0, x + 400, y + 200)
    idx = stat(b, insts, b.node("GeometryNodeInputIndex", x, y - 400).outputs[0], is_o, "INSTANCE", "Min",
               x + 200, y - 400)
    first = b.node("GeometryNodeDeleteGeometry", x + 400, y, domain="INSTANCE")
    b.link(insts, first.inputs["Geometry"])
    b.link(b.cmp("NOT_EQUAL", b.node("GeometryNodeInputIndex", x + 200, y - 600).outputs[0], idx, x + 400, y - 400),
           first.inputs["Selection"])
    reset = b.node("GeometryNodeSetInstanceTransform", x + 600, y)
    b.link(first.outputs["Geometry"], reset.inputs["Instances"])
    m = b.node("FunctionNodeCombineTransform", x + 600, y - 300)
    b.link(combine(b, w, ln, 1.0, x + 400, y - 600), m.inputs["Scale"])
    b.link(m.outputs["Transform"], reset.inputs["Transform"])
    real = b.node("GeometryNodeRealizeInstances", x + 800, y)
    b.link(reset.outputs["Instances"], real.inputs["Geometry"])
    return real.outputs["Geometry"], found


def site_pick(b, mesh, count, x, y):
    """Выбор мест крапанов контура (поле на вершинах mesh): вершины без рёбер; у контура с наборами мест
    (атрибут site_n, см. SITE_SETS) — набор с числом, ближайшим к count (поровну — меньший); без атрибута
    (site_n = 0 у всех) — все места."""
    lone = icmp(b, "EQUAL", b.node("GeometryNodeInputMeshVertexNeighbors", x, y).outputs["Vertex Count"], 0, x + 200, y)
    cost = b.math("ABSOLUTE", b.math("SUBTRACT", attr(b, "site_n", "FLOAT", x, y - 200),
                                     b.math("SUBTRACT", count, 0.25, x, y - 350), x + 200, y - 200),
                  None, x + 400, y - 200)
    best = stat(b, mesh, cost, lone, "POINT", "Min", x + 600, y - 200)
    return b.boolean("AND", lone, b.cmp("LESS_EQUAL", cost, b.math("ADD", best, 0.01, x + 800, y - 200),
                                        x + 1000, y - 200), x + 1200, y)


def count_sites(b, dense, count, rot, w, ox, oy):
    """Места By Count: count точек поровну по длине контура. dense — точки контура (мм, облако, по ходу против
    часовой). rot (° Z) — сдвиг ряда: 0 — точка контура на +X, 90° — на +Y, как у Round; отсчёт — от +Y (у груши, сердца,
    треугольника это ось симметрии), rot / 360° — доля длины. Место ближе SITE_SNAP * w к острому углу садится на угол."""
    b.section("Count Sites")
    cnt = [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 10), oy - 150 * (cnt[0] % 10)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    def sampled(geo, value, dtype, index):
        n = b.node("GeometryNodeSampleIndex", *at(), data_type=dtype, domain="POINT")
        b.link(geo, n.inputs["Geometry"])
        b.link(value, b.enabled(n, "Value"))
        b._set(n.inputs["Index"], index)
        return b.enabled_out(n, "Value")
    pos = b.node("GeometryNodeInputPosition", *at()).outputs[0]
    idx = b.node("GeometryNodeInputIndex", *at()).outputs[0]
    size = b.node("GeometryNodeAttributeDomainSize", *at(), component="POINTCLOUD")
    b.link(dense, size.inputs["Geometry"])
    n_d = size.outputs["Point Count"]

    def near_pos(step):
        return b.at_index(pos, m("FLOORED_MODULO", m("ADD", idx, float(step)), n_d), "FLOAT_VECTOR", *at())
    ahead, behind = near_pos(1), near_pos(-1)
    run = b.node("GeometryNodeAccumulateField", *at(), data_type="FLOAT", domain="POINT")
    b.link(b.vmath("DISTANCE", pos, ahead, *at()), run.inputs["Value"])
    marked = store(b, dense, "_cs_l", "FLOAT", "POINT", run.outputs["Trailing"], *at())
    total = sampled(dense, run.outputs["Total"], "FLOAT", 0)
    # отсчёт: точка контура на +Y — там, где |угол к +Y| наименьший
    p = sep(b, pos, *at())
    ang = m("ABSOLUTE", m("ARCTAN2", p["X"], p["Y"]))
    top = b.cmp("LESS_EQUAL", ang, m("ADD", stat(b, dense, ang, None, "POINT", "Min", *at()), 1e-6), *at())
    start = stat(b, marked, attr(b, "_cs_l", "FLOAT", *at()), top, "POINT", "Min", *at())
    pts = b.node("GeometryNodePoints", *at())
    b.link(count, pts.inputs["Count"])
    part = m("ADD", m("DIVIDE", idx, count), m("SUBTRACT", m("DIVIDE", rot, 2.0 * pi), 0.25))
    want = m("FLOORED_MODULO", m("ADD", m("MULTIPLY", part, total), start), total)
    line = b.node("GeometryNodePointsToCurves", *at())
    b.link(dense, line.inputs["Points"])
    ring = b.node("GeometryNodeSetSplineCyclic", *at())
    b.link(line.outputs["Curves"], ring.inputs["Curve"])
    ring.inputs["Cyclic"].default_value = True
    on = b.node("GeometryNodeSampleCurve", *at(), mode="LENGTH")
    b.link(ring.outputs["Curve"], on.inputs["Curves"])
    b.link(want, on.inputs["Length"])
    # острый угол: направление контура меняется больше чем на 15°
    d1 = b.vmath("NORMALIZE", b.vmath("SUBTRACT", pos, behind, *at()), None, *at())
    d2 = b.vmath("NORMALIZE", b.vmath("SUBTRACT", ahead, pos, *at()), None, *at())
    sharp = b.cmp("LESS_THAN", b.vmath("DOT_PRODUCT", d1, d2, *at()), 0.966, *at())
    corners = b.node("GeometryNodeDeleteGeometry", *at(), domain="POINT")
    b.link(dense, corners.inputs["Geometry"])
    b.link(b.boolean("NOT", sharp, None, *at()), corners.inputs["Selection"])
    corners = corners.outputs["Geometry"]
    has = b.node("GeometryNodeAttributeDomainSize", *at(), component="POINTCLOUD")
    b.link(corners, has.inputs["Geometry"])
    near = b.node("GeometryNodeSampleNearest", *at(), domain="POINT")
    b.link(corners, near.inputs["Geometry"])
    b.link(on.outputs["Position"], near.inputs["Sample Position"])
    c_pos = sampled(corners, pos, "FLOAT_VECTOR", near.outputs["Index"])
    snap = b.boolean("AND", icmp(b, "GREATER_THAN", has.outputs["Point Count"], 0, *at()),
                     b.cmp("LESS_THAN", b.vmath("DISTANCE", c_pos, on.outputs["Position"], *at()),
                           m("MULTIPLY", w, SITE_SNAP), *at()), *at())
    put = b.node("GeometryNodeSetPosition", *at())
    b.link(pts.outputs["Points"], put.inputs["Geometry"])
    b.link(b.switch("VECTOR", snap, on.outputs["Position"], c_pos, *at()), put.inputs["Position"])
    b.frame = None
    return put.outputs["Geometry"]


def outline_loop(b, base, x0, y0):
    """Петля, предел и вынос — рамки Loop / Limit Curve / Loop Offset из My_Gem_Cast (gn_gem_cast_build.py,
    там же из gem_setting.py), перенесены как есть. -> {loop: кривая против часовой, pos, sharp (поле
    острой вершины), limit: точки предела (выходы Points, Tangent), offset: вынос на единицу отступа}."""
    up = (0.0, 0.0, 1.0)
    # --- петля: рёбра прототипа, против часовой ---
    b.section("Loop")
    loop = b.node("GeometryNodeMeshToCurve", x0, y0)
    b.link(base, loop.inputs["Mesh"])
    pos = b.node("GeometryNodeInputPosition", x0, y0 - 300).outputs[0]
    nxt = b.node("GeometryNodeOffsetPointInCurve", x0, y0 - 450)
    nxt.inputs["Offset"].default_value = 1
    prv = b.node("GeometryNodeOffsetPointInCurve", x0, y0 - 650)
    prv.inputs["Offset"].default_value = -1
    p_next = b.at_index(pos, nxt.outputs["Point Index"], "FLOAT_VECTOR", x0 + 200, y0 - 450)
    p_prev = b.at_index(pos, prv.outputs["Point Index"], "FLOAT_VECTOR", x0 + 200, y0 - 650)
    # удвоенная площадь каждой петли: сумма P x P+ по точкам её кривой
    cross = sep(b, b.vmath("CROSS_PRODUCT", pos, p_next, x0 + 400, y0 - 200), x0 + 600, y0 - 200)["Z"]
    of_curve = b.node("GeometryNodeCurveOfPoint", x0 + 400, y0 - 400)
    area = b.node("GeometryNodeAccumulateField", x0 + 800, y0 - 200, data_type="FLOAT", domain="POINT")
    b.link(cross, area.inputs["Value"])
    b.link(of_curve.outputs["Curve Index"], area.inputs["Group ID"])
    ccw = b.node("GeometryNodeReverseCurve", x0 + 1000, y0)
    b.link(loop.outputs["Curve"], ccw.inputs["Curve"])
    b.link(b.cmp("LESS_THAN", area.outputs["Total"], 0.0, x0 + 1000, y0 - 200), ccw.inputs["Selection"])
    loop = ccw.outputs["Curve"]
    sharp = b.cmp("GREATER_THAN", attr(b, "corner", "FLOAT", x0 + 400, y0 - 800), 0.5, x0 + 600, y0 - 800)

    # --- предел петли сплайном Безье: точки с касательной ---
    b.section("Limit Curve")
    x0 += 1300
    hl = b.vmath("SCALE", vma(b, pos, (2.0, 2.0, 2.0), p_prev, x0, y0 - 400), 1.0 / 3.0, x0 + 180, y0 - 400)
    hr = b.vmath("SCALE", vma(b, pos, (2.0, 2.0, 2.0), p_next, x0, y0 - 560), 1.0 / 3.0, x0 + 180, y0 - 560)
    handles = b.capture(loop, {"Left": ("VECTOR", hl), "Right": ("VECTOR", hr)}, x0 + 380, y0)
    bez = b.node("GeometryNodeCurveSplineType", x0 + 580, y0, spline_type="BEZIER")
    b.link(handles.outputs["Geometry"], bez.inputs["Curve"])
    free = b.node("GeometryNodeCurveSetHandles", x0 + 780, y0, handle_type="FREE", mode={"LEFT", "RIGHT"})
    b.link(bez.outputs["Curve"], free.inputs["Curve"])
    smooth_k = b.vmath("SCALE", vma(b, pos, (4.0, 4.0, 4.0), b.vmath("ADD", p_prev, p_next, x0, y0 - 720),
                                    x0 + 180, y0 - 720), 1.0 / 6.0, x0 + 360, y0 - 720)
    knot = b.node("GeometryNodeSetPosition", x0 + 980, y0)
    b.link(free.outputs["Curve"], knot.inputs["Geometry"])
    b.link(b.switch("VECTOR", sharp, smooth_k, pos, x0 + 780, y0 - 720), knot.inputs["Position"])
    left = b.node("GeometryNodeSetCurveHandlePositions", x0 + 1180, y0, mode="LEFT")
    b.link(knot.outputs["Geometry"], left.inputs["Curve"])
    b.link(handles.outputs["Left"], left.inputs["Position"])
    right = b.node("GeometryNodeSetCurveHandlePositions", x0 + 1380, y0, mode="RIGHT")
    b.link(left.outputs["Curve"], right.inputs["Curve"])
    b.link(handles.outputs["Right"], right.inputs["Position"])
    res = b.node("GeometryNodeSetSplineResolution", x0 + 1580, y0)
    b.link(right.outputs["Curve"], res.inputs["Curve"])
    res.inputs["Resolution"].default_value = LIMIT_RES
    limit = b.node("GeometryNodeCurveToPoints", x0 + 1780, y0, mode="EVALUATED")
    b.link(res.outputs["Curve"], limit.inputs["Curve"])

    # --- вынос петли по биссектрисе с компенсацией сглаживания ---
    b.section("Loop Offset")
    x0, y0 = x0 - 1300, y0 - 1100
    d_in = b.vmath("NORMALIZE", b.vmath("SUBTRACT", pos, p_prev, x0, y0 - 200), None, x0 + 180, y0 - 200)
    d_out = b.vmath("NORMALIZE", b.vmath("SUBTRACT", p_next, pos, x0, y0 - 360), None, x0 + 180, y0 - 360)
    turn = b.vmath("ADD", d_in, d_out, x0 + 360, y0 - 280)
    bis = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", turn, up, x0 + 540, y0 - 240), None, x0 + 720, y0 - 240)
    # острая вершина: s = 1 / cos(половины поворота) = 2 / |d_in + d_out|, не больше MITER_LIMIT
    miter = b.math("MINIMUM", b.math("DIVIDE", 2.0, b.vmath("LENGTH", turn, None, x0 + 540, y0 - 400),
                                     x0 + 720, y0 - 400), MITER_LIMIT, x0 + 900, y0 - 400)
    # гладкая: (s- b- + 4 s b + s+ b+) / 6 . N = 1, N — поперёк P+ - P-
    chord = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", b.vmath("SUBTRACT", p_next, p_prev, x0, y0 - 600),
                                         up, x0 + 180, y0 - 600), None, x0 + 360, y0 - 600)
    bn_prev = b.vmath("DOT_PRODUCT", b.at_index(bis, prv.outputs["Point Index"], "FLOAT_VECTOR", x0 + 360, y0 - 760),
                      chord, x0 + 540, y0 - 760)
    bn_next = b.vmath("DOT_PRODUCT", b.at_index(bis, nxt.outputs["Point Index"], "FLOAT_VECTOR", x0 + 360, y0 - 920),
                      chord, x0 + 540, y0 - 920)
    s0 = b.switch("FLOAT", sharp, b.math("DIVIDE", 6.0, b.math("ADD", b.math("ADD", bn_prev, bn_next, x0 + 720,
                                                                               y0 - 760), 4.0, x0 + 900, y0 - 760),
                                         x0 + 1080, y0 - 760), miter, x0 + 1260, y0 - 760)
    # шаг Якоби с настоящими s соседей
    pull = madd(b, b.at_index(s0, nxt.outputs["Point Index"], "FLOAT", x0 + 1260, y0 - 1080), bn_next,
                b.math("MULTIPLY", b.at_index(s0, prv.outputs["Point Index"], "FLOAT", x0 + 1260, y0 - 920),
                       bn_prev, x0 + 1440, y0 - 920), x0 + 1620, y0 - 1000)
    s1 = b.math("DIVIDE", b.math("SUBTRACT", 6.0, pull, x0 + 1800, y0 - 1000),
                b.math("MULTIPLY", b.vmath("DOT_PRODUCT", bis, chord, x0 + 1620, y0 - 1160), 4.0, x0 + 1800, y0 - 1160),
                x0 + 1980, y0 - 1000)
    offset = b.vmath("SCALE", bis, b.switch("FLOAT", sharp, s1, miter, x0 + 2160, y0 - 1000), x0 + 2340, y0 - 280)
    return {"loop": loop, "pos": pos, "sharp": sharp, "limit": limit, "offset": offset, "curve": res.outputs["Curve"]}


# --- значения меню на модификаторах -------------------------------------------------------------

def menu_values(ng, name):
    """[(модификатор, значение)] входа-меню name — до пересборки; есть ли такой вход."""
    if ng is None:
        return [], False
    ident = next((it.identifier for it in ng.interface.items_tree
                  if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == name), None)
    if ident is None:
        return [], False
    return [(md, getattr(md.properties.inputs, ident).value) for obj in bpy.data.objects for md in obj.modifiers
            if md.type == "NODES" and md.node_group == ng], True


def restore_menu(ng, name, items, kept, had):
    """После сборки: default меню (пункты известны только теперь), прежние значения на модификаторах —
    по имени пункта; вход только что добавлен — первый пункт на всех модификаторах."""
    ng.interface_update(bpy.context)
    item = next(it for it in ng.interface.items_tree
                if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == name)
    item.default_value = items[0]
    for md, value in kept:
        if value in items:
            getattr(md.properties.inputs, item.identifier).value = value
    if not had:
        for obj in bpy.data.objects:
            for md in obj.modifiers:
                if md.type == "NODES" and md.node_group == ng:
                    getattr(md.properties.inputs, item.identifier).value = items[0]


def move_after(ng, name, after):
    """Вход name — сразу после входа after (оба на верхнем уровне)."""
    items = list(ng.interface.items_tree)
    pos = next(i for i, it in enumerate(items)
               if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == after)
    item = next(it for it in items if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == name)
    if items.index(item) != pos + 1:
        ng.interface.move(item, pos + 1 if items.index(item) > pos else pos)


def move_in_panel(ng, name, after):
    """Вход name — сразу после входа after в той же панели."""
    items = list(ng.interface.items_tree)
    item = next(it for it in items if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == name)
    ref = next(it for it in items if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == after)
    kids = [it for it in items if it.parent == ref.parent]
    if kids.index(item) != kids.index(ref) + 1:
        ng.interface.move(item, kids.index(ref) + 1 if kids.index(item) > kids.index(ref) else kids.index(ref))


def move_first(ng, name):
    """Вход name — первым (сразу после Geometry)."""
    items = list(ng.interface.items_tree)
    geo_in = next(i for i, it in enumerate(items)
                  if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name == "Geometry")
    ng.interface.move(next(it for it in items if it.item_type == "SOCKET" and it.name == name), geo_in + 1)


def menu_switch(b, sock, items, x, y):
    """Menu Switch (INT): номер пункта."""
    menu = b.node("GeometryNodeMenuSwitch", x, y, data_type="INT")
    menu.enum_items.clear()
    for c in items:
        menu.enum_items.new(c)
    b.link(sock, menu.inputs["Menu"])
    for i, c in enumerate(items):
        menu.inputs[c].default_value = i
    return menu.outputs[0]


# --- My_Stone ----------------------------------------------------------------------------------

def taper_ring(ratio, d):
    """Трапеция TAPER_SIZE, сдвинутая внутрь на d (параллельно каждой стороне): 4 угла против часовой."""
    w, ln = TAPER_SIZE
    a, c = ln / 2.0, ln * ratio / 2.0
    pts = [(w / 2, -c), (w / 2, c), (-w / 2, a), (-w / 2, -a)]
    lines = []
    for i in range(4):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % 4]
        dx, dy = x1 - x0, y1 - y0
        k = (dx * dx + dy * dy) ** 0.5
        nx, ny = -dy / k, dx / k                    # внутрь (обход против часовой)
        lines.append((nx, ny, nx * x0 + ny * y0 + d))
    out = []
    for i in range(4):                              # угол i — пересечение сторон i - 1 и i
        (a1, b1, c1), (a2, b2, c2) = lines[i - 1], lines[i]
        det = a1 * b2 - a2 * b1
        out.append(((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det))
    return out


def taper_geometry(ratio):
    """Камень-единица Taper: вершины (габарит XY 1 x 1, z в долях ширины, низ рундиста на z = 0) и грани.
    Все грани плоские: каждая — между двумя параллельными отрезками соседних ступеней."""
    w, ln = TAPER_SIZE
    half = w / 2.0
    levels = [(TAPER_GIRDLE + TAPER_CROWN, TAPER_TABLE * half), (TAPER_GIRDLE, 0.0), (0.0, 0.0)]
    levels += [(-t * TAPER_PAVILION, s * half) for t, s in TAPER_STEPS]
    verts = [(x / w, y / ln, z) for z, d in levels for x, y in taper_ring(ratio, d)]
    keel = taper_ring(ratio, half)
    k = len(verts)
    verts += [(0.0, keel[0][1] / ln, -TAPER_PAVILION), (0.0, keel[1][1] / ln, -TAPER_PAVILION)]
    faces = [(0, 1, 2, 3)]
    n = len(levels)
    for r in range(n - 1):
        for i in range(4):
            j = (i + 1) % 4
            faces.append((4 * r + i, 4 * (r + 1) + i, 4 * (r + 1) + j, 4 * r + j))
    b = 4 * (n - 1)                                  # нижняя ступень -> киль (k — у y < 0, k + 1 — у y > 0)
    faces += [(b + 0, k, k + 1, b + 1), (b + 1, k + 1, b + 2), (b + 2, k + 1, k, b + 3), (b + 3, k, b + 0)]
    return verts, faces


def taper_objects(ratio=None):
    """Камень-единица и контур Taper: 'Unit Taper' / 'Outline Taper' с TAPER_RATIO; ratio задан — пара
    'Unit Taper 60' / 'Outline Taper 60' (проценты) для входов Diam и Outline. Уже есть — не трогать.
    Метка gem — BAGUETTE: огранки Taper у JewelCraft нет."""
    gc = mods()[2]
    tag = "Taper" if ratio is None else "Taper %d" % round(ratio * 100)
    ratio = TAPER_RATIO if ratio is None else ratio
    stone = bpy.data.objects.get("Unit " + tag)
    if stone is None:
        verts, faces = taper_geometry(ratio)
        mesh = bpy.data.meshes.new("Unit " + tag)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        stone = bpy.data.objects.new("Unit " + tag, mesh)
        stone["gem"] = {"cut": "BAGUETTE", "stone": "DIAMOND"}
        gc.utils_collection().objects.link(stone)
    outline = bpy.data.objects.get("Outline " + tag)
    if outline is None:
        w, ln = TAPER_SIZE
        loop = [(x / w, y / ln, 0.0) for x, y in taper_ring(ratio, 0.0)]
        mesh = bpy.data.meshes.new("Outline " + tag)
        mesh.from_pydata(loop + loop, [(i, (i + 1) % 4) for i in range(4)], [])     # петля + места в углах
        corner = mesh.attributes.new("corner", "FLOAT", "POINT")
        corner.data.foreach_set("value", [1.0] * 4 + [0.0] * 4)
        mesh.update()
        outline = bpy.data.objects.new("Outline " + tag, mesh)
        gc.utils_collection().objects.link(outline)
    return stone, outline


def builtin_stone(cut):
    """Встроенный камень-единица огранки. Round — RWPRound, если он есть в файле, иначе unit_stone."""
    gc = mods()[2]
    if cut == "TAPER":
        return taper_objects()[0]
    return (bpy.data.objects.get("RWPRound") if cut == "ROUND" else None) or gc.unit_stone(cut)


def site_points(cut, loop):
    """Места крапанов по RULES: [(x, y)] в единичных координатах, на пределе петли. Правила считаются в
    настоящих пропорциях огранки (base_width x base_length), не в квадрате 1 x 1."""
    from math import atan2, hypot
    gc = mods()[2]
    go = load_module("gem_outline_ref", OUTLINE_PATH)
    spec = gc.load_module("gem_cast_gems", gc.GEMS_PATH)._CUT_SPECS[cut]
    k = 1.0 / max(spec.base_width, spec.base_length)
    w, ln = spec.base_width * k, spec.base_length * k
    dense = [(x * w, y * ln) for x, y, _tx, _ty in go.limit_curve(loop, SITE_STEPS)]
    n = len(dense)
    corners = [i * SITE_STEPS for i, p in enumerate(loop) if p[2]]
    rule = RULES[cut]
    if rule[0] == "corners":
        pick = corners
    elif rule[0] == "diag":
        pick = []
        for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            a = atan2(sy * ln, sx * w)
            pick.append(min(range(n), key=lambda i: abs((atan2(dense[i][1], dense[i][0]) - a + pi) % (2 * pi) - pi)))
    elif rule[0] == "cuts":
        spans = sorted(((hypot(dense[b % n][0] - dense[a][0], dense[b % n][1] - dense[a][1]), a, b)
                        for a, b in zip(corners, corners[1:] + [corners[0] + n])))[:4]
        pick = [(a + b) // 2 for _d, a, b in spans]
    elif rule[0] == "tips":
        pick = []
        for i in sorted(corners, key=lambda i: -hypot(*dense[i])):
            ang = atan2(dense[i][1], dense[i][0])
            if all(abs((ang - atan2(dense[j][1], dense[j][0]) + pi) % (2 * pi) - pi) > pi / 3 for j in pick):
                pick.append(i)
            if len(pick) == rule[1]:
                break
    else:
        # even: от острия (дальний острый угол), поровну по длине контура
        start = max(corners, key=lambda i: hypot(*dense[i]))
        acc, total = [0.0], 0.0
        for j in range(n):
            a, b = dense[(start + j) % n], dense[(start + j + 1) % n]
            total += hypot(b[0] - a[0], b[1] - a[1])
            acc.append(total)
        pick = [start + min(range(n), key=lambda i: abs(acc[i] - total * j / rule[1])) for j in range(rule[1])]
        if len(rule) > 2:
            pick = [pick[j] for j in rule[2]]      # часть шагов: груша — остриё и два на головке
    return [(dense[i % n][0] / w, dense[i % n][1] / ln) for i in pick]


def site_sets(obj, cut):
    """Наборы мест SITE_SETS в контуре огранки. Контур без атрибута site_n (места правила RULES по одному)
    дополняется на месте: положения мест сохраняются (могли быть поправлены руками), места меньших наборов —
    новые вершины в тех же точках. Число мест не как у правила — контур не трогается."""
    sets = SITE_SETS.get(cut)
    me = obj.data
    if not sets or "site_n" in me.attributes:
        return obj
    linked = {i for e in me.edges for i in e.vertices}
    lone = [v.index for v in me.vertices if v.index not in linked]
    full = max(sets)
    if len(lone) != len(sets[full]):
        print("Outline '%s': %d sites, rule gives %d - site sets not added" % (obj.name, len(lone), len(sets[full])))
        return obj
    co = [me.vertices[i].co.copy() for i in lone]
    extra = [(n, co[k]) for n in sorted(sets) if n != full for k in sets[n]]
    start = len(me.vertices)
    me.vertices.add(len(extra))
    for i, (_n, c) in enumerate(extra):
        me.vertices[start + i].co = c
    values = [0] * len(me.vertices)
    for i in lone:
        values[i] = full
    for i, (n, _c) in enumerate(extra):
        values[start + i] = n
    me.attributes.new("site_n", "INT", "POINT").data.foreach_set("value", values)
    me.update()
    print("Outline '%s': site sets %s" % (obj.name, ", ".join(str(n) for n in sorted(sets))))
    return obj


def builtin_outline(cut, force=False):
    """Встроенный контур огранки 'Outline <Cut>' (формат outline_proto монолита My_Gem_Cast: петля рундиста
    рёбрами + атрибут corner, места крапанов — вершины без рёбер, единичные координаты). Уже есть — не
    трогать (мог быть поправлен руками). Round и Emerald — без контура (None), с force — тоже по RULES
    (нужен, когда места крапанов заданы своим мешем объекта)."""
    if cut in NO_OUTLINE and not force:
        return None
    if cut == "TAPER":
        return taper_objects()[1]
    gc = mods()[2]
    name = "Outline %s" % cut.title()
    obj = bpy.data.objects.get(name)
    if obj is not None:
        return site_sets(obj, cut)
    go = load_module("gem_outline_ref", OUTLINE_PATH)
    loop = go.gem_loop(builtin_stone(cut))
    sites = site_points(cut, loop)
    n = len(loop)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x, y, 0.0) for x, y, _c in loop] + [(x, y, 0.0) for x, y in sites],
                     [(i, (i + 1) % n) for i in range(n)], [])
    corner = mesh.attributes.new("corner", "FLOAT", "POINT")
    corner.data.foreach_set("value", [1.0 if c else 0.0 for *_xy, c in loop] + [0.0] * len(sites))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    gc.utils_collection().objects.link(obj)
    return site_sets(obj, cut)


def by_cut(b, cut, objs, x, y):
    """Объект по номеру огранки (Index Switch по gem_cut)."""
    n = b.node("GeometryNodeIndexSwitch", x, y, data_type="OBJECT")
    while len(n.index_switch_items) < len(objs):
        n.index_switch_items.new()
    b.link(cut, n.inputs["Index"])
    for i, o in enumerate(objs):
        n.inputs[i + 1].default_value = o
    return n.outputs[0]


def trillion_shape(b, cut, unit, bulge):
    """Side Bulge огранки Trillion. Считается в правильном треугольнике (x, y * TRI_Q), угол a — от середины
    ближайшей стороны (0) до вершины (60°). Рундист — по радиусу: дуга со стрелой s вместо TRI_S0. Внутренние вершины
    короны и павильона — вдоль касательной у вершины треугольника, вслед за серединой стороны: z и плоскость грани у
    вершины прежние, грань у середины стороны остаётся плоской. z рундиста — на плоскостях соседних граней (фестоны).
    В конце габарит — 1 x 1. -> камень-единица, «изменён», функция положения точки контура"""
    b.section("Trillion")
    ox, oy, cnt = -6000, 12000, [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    def ma(a, k, c):
        return madd(b, a, k, c, *at())

    def both(p, q):
        return b.boolean("AND", p, q, *at())

    is_tri = icmp(b, "EQUAL", cut, CUTS.index("Trillion"), *at())
    bulge_on = both(is_tri, b.cmp("GREATER_THAN", m("ABSOLUTE", bulge), 1e-5, *at()))
    s = m("MAXIMUM", m("ADD", bulge, TRI_S0), TRI_S_MIN)
    ds = m("SUBTRACT", s, TRI_S0)
    rad = m("DIVIDE", ma(s, s, 0.25), m("MULTIPLY", s, 2.0))
    off = m("SUBTRACT", m("ADD", s, TRI_A), rad)
    rad0 = (0.25 + TRI_S0 ** 2) / (2 * TRI_S0)
    off0 = TRI_A + TRI_S0 - rad0

    def arc_k(c, s_):
        """радиус новой дуги / исходной на угле a (cos, sin)"""
        def r_of(o, r2):
            os_ = m("MULTIPLY", o, s_)
            return ma(o, c, m("SQRT", m("SUBTRACT", r2, m("MULTIPLY", os_, os_))))
        return m("DIVIDE", r_of(off, m("MULTIPLY", rad, rad)), r_of(off0, rad0 ** 2))

    def sector(p):
        """настоящие x, y -> знак стороны сектора, a, cos a, sin a"""
        n = b.node("ShaderNodeMath", *at(), operation="WRAP")
        b.link(m("SUBTRACT", m("ARCTAN2", p[1], p[0]), pi / 2), n.inputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = pi / 3, -pi / 3
        a = m("ABSOLUTE", n.outputs[0])
        return m("SIGN", n.outputs[0]), a, m("COSINE", a), m("SINE", a)

    # вершины сектора после выпуклости: рундист — по радиусу, внутренние — вдоль касательной
    def girdle_point(v):
        r = (v[0] ** 2 + v[1] ** 2) ** 0.5
        return b.vmath("MULTIPLY", v, combine(b, *([arc_k(v[0] / r, v[1] / r)] * 2), 1.0, *at()), *at())

    def inner_point(v, start):
        du = m("MULTIPLY", ds, (v[0] - start[0]) / (TRI_TOP[0][0] - start[0]))
        return combine(b, m("ADD", du, v[0]), ma(du, -TRI_R, v[1]), v[2], *at())

    pos = b.node("GeometryNodeInputPosition", *at()).outputs[0]
    p = sep(b, pos, *at())
    py = m("MULTIPLY", p["Y"], TRI_Q)
    sign, a, ca, sa = sector((p["X"], py))
    r = b.vmath("LENGTH", combine(b, p["X"], py, 0.0, *at()), None, *at())
    top = b.cmp("GREATER_THAN", p["Z"], TRI_GMID, *at())
    on_girdle = both(b.cmp("GREATER_THAN", p["Z"], -0.02, *at()), b.cmp("LESS_THAN", p["Z"], 0.05, *at()))
    on_table = b.cmp("GREATER_THAN", p["Z"], 0.5 * (TRI_CROWN[2] + TRI_TABLE[2]), *at())
    fixed = b.boolean("OR", on_table, b.cmp("LESS_THAN", p["Z"], 0.5 * (TRI_PAV[2] + TRI_CULET[2]), *at()), *at())
    kg = arc_k(ca, sa)
    ug, vg = m("MULTIPLY", m("MULTIPLY", r, ca), kg), m("MULTIPLY", m("MULTIPLY", r, sa), kg)
    near = b.cmp("LESS_THAN", a, atan2(TRI_TOP[1][1], TRI_TOP[1][0]), *at())    # грань у середины стороны или у вершины

    def plane_z(p0, p1, p2):
        n = b.vmath("CROSS_PRODUCT", b.vmath("SUBTRACT", p1, p0, *at()), b.vmath("SUBTRACT", p2, p0, *at()), *at())
        n = b.vmath("SCALE", n, m("DIVIDE", 1.0, sep(b, n, *at())["Z"]), *at())
        return b.vmath("DOT_PRODUCT", n, b.vmath("SUBTRACT", p0, combine(b, ug, vg, 0.0, *at()), *at()), *at())

    def girdle_z(inner, points):
        g = [girdle_point(v) for v in points]
        return b.switch("FLOAT", near, plane_z(inner, g[1], g[2]), plane_z(inner, g[0], g[1]), *at())
    crown, pav = inner_point(TRI_CROWN, TRI_TABLE), inner_point(TRI_PAV, TRI_CULET)
    zg = b.switch("FLOAT", top, girdle_z(pav, TRI_BOT), girdle_z(crown, TRI_TOP), *at())
    inn = sep(b, b.switch("VECTOR", top, pav, crown, *at()), *at())
    uu, vv = b.switch("FLOAT", on_girdle, inn["X"], ug, *at()), b.switch("FLOAT", on_girdle, inn["Y"], vg, *at())
    # назад из сектора: поворот на изменение угла, радиус
    turn = b.node("ShaderNodeVectorRotate", *at(), rotation_type="Z_AXIS")
    b.link(combine(b, p["X"], py, 0.0, *at()), turn.inputs["Vector"])
    b.link(m("MULTIPLY", sign, m("SUBTRACT", m("ARCTAN2", vv, uu), a)), turn.inputs["Angle"])
    q = sep(b, b.vmath("SCALE", turn.outputs[0], m("DIVIDE", b.vmath("LENGTH", combine(b, uu, vv, 0.0, *at()), None, *at()),
                                                    m("MAXIMUM", r, 1e-6)), *at()), *at())
    moved = combine(b, q["X"], m("DIVIDE", q["Y"], TRI_Q), b.switch("FLOAT", on_girdle, p["Z"], zg, *at()), *at())

    def set_pos(geo, position):
        n = b.node("GeometryNodeSetPosition", *at())
        b.link(geo, n.inputs["Geometry"])
        b.link(position, n.inputs["Position"])
        return n.outputs["Geometry"]
    bulged = set_pos(unit, b.switch("VECTOR", fixed, moved, pos, *at()))
    box = b.node("GeometryNodeBoundBox", *at())
    b.link(bulged, box.inputs["Geometry"])
    size = sep(b, b.vmath("SUBTRACT", box.outputs["Max"], box.outputs["Min"], *at()), *at())
    fit = combine(b, m("DIVIDE", 1.0, size["X"]), m("DIVIDE", 1.0, size["Y"]), 1.0, *at())
    out = b.switch("GEOMETRY", bulge_on, unit, transform(b, bulged, *at(), scale=fit), *at())

    def warp(point, x, y):
        """точка контура (единицы): по радиусу на новую дугу и в габарит 1 x 1"""
        c = sep(b, point, x, y)
        _sign, _a, c_, s_ = sector((c["X"], b.math("MULTIPLY", c["Y"], TRI_Q, x + 200, y)))
        return b.vmath("MULTIPLY", b.vmath("SCALE", point, arc_k(c_, s_), x + 1200, y), fit, x + 1400, y)
    b.frame = None
    return out, bulge_on, warp


def cut_input(b, sock, cut, cuts, x, y):
    """Вход, который работает только у огранок cuts: у остальных 0. Switch стоит сразу у входа и зависит только от Cut —
    по нему Blender сам прячет вход из панели модификатора."""
    on = None
    for i, name in enumerate(cuts):
        e = icmp(b, "EQUAL", cut, CUTS.index(name), x, y - 40 * i)
        on = e if on is None else b.boolean("OR", on, e, x + 200, y - 40 * i)
    return b.switch("FLOAT", on, 0.0, sock, x + 400, y)


def girdle_shape(b, unit, girdle, height, w, unit0, reshaped):
    """Girdle: толщина рундиста, мм (0 — как у камня), у любого камня с рундистом из вертикальных граней. Всё, что выше
    рундиста, вместе с его верхом поднимается целиком — грани короны не меняются. Верх — вершины, у которых
    невертикальные грани смотрят вверх (по z верх и низ не различить: фестоны). Толщина — средняя длина вертикальных
    рёбер рундиста. С Height полная высота остаётся Height. reshaped (Side Bulge у Trillion сдвинул фестоны) — толщина
    возвращается к толщине исходного камня unit0. -> камень-единица, «изменён», подъём (доли единицы)"""
    b.section("Girdle")
    ox, oy, cnt = -6000, 16000, [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())
    nz = sep(b, b.node("GeometryNodeInputNormal", *at()).outputs["Normal"], *at())["Z"]
    side = b.switch("FLOAT", b.cmp("LESS_THAN", m("ABSOLUTE", nz), 0.05, *at()), m("SIGN", nz), 0.0, *at())
    on_face = b.node("GeometryNodeStoreNamedAttribute", *at(), data_type="FLOAT", domain="FACE")
    on_face.inputs["Name"].default_value = "_g_side"
    b.link(unit, on_face.inputs["Geometry"])
    b.link(side, b.enabled(on_face, "Value"))
    marked = on_face.outputs["Geometry"]
    up = b.cmp("GREATER_THAN", attr(b, "_g_side", "FLOAT", *at()), 0.0, *at())       # у вершины — среднее по граням
    ev = b.node("GeometryNodeInputMeshEdgeVertices", *at())
    edge = b.vmath("SUBTRACT", ev.outputs["Position 1"], ev.outputs["Position 2"], *at())
    flat = b.vmath("LENGTH", b.vmath("MULTIPLY", edge, (1.0, 1.0, 0.0), *at()), None, *at())
    vert = b.cmp("LESS_THAN", flat, 1e-4, *at())
    length = m("ABSOLUTE", sep(b, edge, *at())["Z"])
    now = stat(b, marked, length, vert, "EDGE", "Mean", *at())
    thin = stat(b, marked, length, vert, "EDGE", "Min", *at())
    given = b.cmp("GREATER_THAN", girdle, 0.0, *at())
    on = b.boolean("AND", b.boolean("OR", given, reshaped, *at()), b.cmp("GREATER_THAN", now, 0.0, *at()), *at())
    # мм -> доли камня-единицы: масштаб по Z — W, а с Height — (Height - Girdle) / (корона + павильон)
    box = b.node("GeometryNodeBoundBox", *at())
    b.link(unit, box.inputs["Geometry"])
    size = sep(b, b.vmath("SUBTRACT", box.outputs["Max"], box.outputs["Min"], *at()), *at())["Z"]
    body = m("DIVIDE", m("MAXIMUM", m("SUBTRACT", height, girdle), m("MULTIPLY", height, 0.1)), m("SUBTRACT", size, now))
    want = m("DIVIDE", girdle, b.switch("FLOAT", b.cmp("GREATER_THAN", height, 0.0, *at()), w, body, *at()))
    want = b.switch("FLOAT", given, stat(b, unit0, length, vert, "EDGE", "Mean", *at()), want, *at())
    # не тоньше, чем позволяют фестоны: самое короткое вертикальное ребро не короче 0.001
    lift = m("MAXIMUM", m("SUBTRACT", want, now), m("SUBTRACT", 0.001, thin))
    sp = b.node("GeometryNodeSetPosition", *at())
    b.link(marked, sp.inputs["Geometry"])
    b.link(up, sp.inputs["Selection"])
    b.link(combine(b, 0.0, 0.0, lift, *at()), sp.inputs["Offset"])
    rm = b.node("GeometryNodeRemoveAttribute", *at())
    rm.inputs["Name"].default_value = "_g_side"
    b.link(sp.outputs["Geometry"], rm.inputs["Geometry"])
    out = b.switch("GEOMETRY", on, unit, rm.outputs["Geometry"], *at())
    return out, on, b.switch("FLOAT", on, 0.0, lift, *at())


def tip_shapes():
    """Контуры BULGE_TIP: {огранка: (sy, угол самого широкого места от направления на остриё, множитель)}; sy — остриё в
    сторону +Y (1), -Y (-1) или оба (0). Множитель — чтобы наибольший сдвиг бока был равен Side Bulge."""
    from math import hypot
    go = load_module("gem_outline_ref", OUTLINE_PATH)
    out = {}
    for cut in BULGE_TIP:
        me = builtin_outline(cut.upper()).data
        n = len(me.edges)
        loop = [(me.vertices[i].co.x, me.vertices[i].co.y, me.attributes["corner"].data[i].value > 0.5) for i in range(n)]
        pts = [(p[0], p[1]) for p in go.limit_curve(loop, SITE_STEPS)]
        tips = [p for p in loop if p[2] and abs(p[1]) > 0.4]
        sy = 0 if len(tips) > 1 else (1 if tips[0][1] > 0 else -1)
        wide = max(pts, key=lambda p: abs(p[0]))
        polar = [(atan2(abs(x), (abs(y) if sy == 0 else sy * y)), hypot(x, y)) for x, y in pts]
        phi = pi / 2 if sy == 0 else atan2(abs(wide[0]), sy * wide[1])
        out[cut] = (sy, phi, 1.0 / max(r * tip_weight(1.0 - a / phi) for a, r in polar))
    return out


def tip_weight(t):
    """0 у острия (t = 1) и у самого широкого места (t = 0, там же нулевой наклон), 1 на двух третях к острию"""
    t = max(t, 0.0)
    return 6.75 * t * t * (1.0 - t)


def shape_stages(b, cut, unit, outline, w, ln, bulge, corner, alpha, bend_loop):
    """Side Bulge (кроме Trillion), Corner острых углов и Trilliant, Taper Angle (кроме Taper) — одни и те же сдвиги у
    камня-единицы и контура (плоскость XY, z не меняется), поэтому крапана и каст идут за камнем. Делятся на до и после
    Corner ступенчатых огранок. В конце габарит — снова Width x Length.
        Side Bulge, доли ширины: BULGE_TIP — бок между самым широким местом и остриём полнее, радиально; BULGE_FAN — каждая
            сторона дугой вокруг центра; BULGE_BOX — стороны параболами. У прямых сторон промежуточных точек нет: камень
            и контур сначала делятся, прежние рёбра камня остаются острыми, грани вдоль стороны — цилиндрические.
        Corner, мм: Trilliant — излом угла растягивается (t раз), CHAMFER_CUTS — угол срезан вертикальной плоскостью поперёк
            биссектрисы, длина среза на рундисте — Corner.
        Taper Angle: сторона под углом alpha; у ступенчатых (TAPER_RINGS) стороны ступеней остаются параллельными рундисту
            и грани плоские, у остальных — пропорционально отступу от оси (грани чуть гнутся).
    -> функция первой части (камень, контур), функция второй части, «изменён», «изменён до ступенчатого Corner»"""
    b.section("Shape Stages")
    ox, oy, cnt = -14000, 6000, [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    def ma(a, k, c):
        return madd(b, a, k, c, *at())

    def is_cut(names):
        out = None
        for nm in names:
            e = icmp(b, "EQUAL", cut, CUTS.index(nm), *at())
            out = e if out is None else b.boolean("OR", out, e, *at())
        return out

    def by(values, default):
        """константа по огранке: {огранка: число}"""
        return index_switch(b, "FLOAT", cut, [float(values.get(c, default)) for c in CUTS], *at())

    def both(p, q):
        return b.boolean("AND", p, q, *at())

    def set_pos(geo, position):
        n = b.node("GeometryNodeSetPosition", *at())
        b.link(geo, n.inputs["Geometry"])
        b.link(position, n.inputs["Position"])
        return n.outputs["Geometry"]
    bulge = m("MINIMUM", bulge, by(BULGE_MAX, 1.0))
    bulge_on = both(is_cut([c for c in BULGE_CUTS if c != "Trillion"]), b.cmp("GREATER_THAN", m("ABSOLUTE", bulge), 1e-5, *at()))
    corner_on = b.cmp("GREATER_THAN", corner, 0.0, *at())
    trlt_on = both(corner_on, is_cut(("Trilliant",)))
    chamfer_on = both(corner_on, is_cut(CHAMFER_CUTS))
    radial_on = both(bulge_on, is_cut(BULGE_TIP + tuple(BULGE_FAN)))
    box_on = both(bulge_on, is_cut(BULGE_BOX))
    taper_on = both(is_cut([c for c in TAPER_CUTS if c != "Taper"]), b.cmp("GREATER_THAN", alpha, 0.0, *at()))
    first_on = b.boolean("OR", radial_on, trlt_on, *at())
    second_on = b.boolean("OR", box_on, taper_on, *at())
    any_on = b.boolean("OR", b.boolean("OR", first_on, second_on, *at()), chamfer_on, *at())

    # --- первая часть: радиально, от центра ---
    tips, fans = tip_shapes(), BULGE_FAN
    sy = by({c: v[0] for c, v in tips.items()}, 0)
    phi_w, tip_k = by({c: v[1] for c, v in tips.items()}, 1.0), by({c: v[2] for c, v in tips.items()}, 1.0)
    fan_n, fan_a0 = by({c: v[0] for c, v in fans.items()}, 3), by({c: v[1] for c, v in fans.items()}, 0)
    fan_q, fan_a = by({c: v[2] for c, v in fans.items()}, 1), by({c: v[3] for c, v in fans.items()}, 1)
    half_sector = m("DIVIDE", pi, fan_n)
    kf = m("DIVIDE", bulge, fan_a)
    kt = m("MULTIPLY", bulge, tip_k)
    # Trilliant: V — вершина треугольника на продолжении стороны, P' = V + t (P - V), M' так же. Габарит растёт в f(t)
    # раз и возвращается к 1: t с поправкой, чтобы длина среза осталась Corner
    (pu, pv), (mu, mv), au = TRLT_P, TRLT_M, BULGE_FAN["Trilliant"][3]
    kv = 3 ** 0.5
    slope = (pu - au) / pv
    vu = au / (1.0 - slope * kv)
    vv = vu * kv
    c0 = 2.0 * (pu * pu + pv * pv) ** 0.5 * sin(pi / 3 - atan2(pv, pu))
    grow = 2.0 * (vv - mv)
    cr = m("DIVIDE", corner, w)
    t = m("MINIMUM", m("DIVIDE", m("MULTIPLY", cr, 1.0 + grow), ma(cr, grow, c0)), CORNER_MAX * vv / (vv - pv))
    pu2, pv2 = ma(t, pu - vu, vu), ma(t, pv - vv, vv)
    mu2, mv2 = ma(t, mu - vu, vu), ma(t, mv - vv, vv)

    def first(point):
        p = sep(b, point, *at())
        # к остриям
        y_abs = m("ABSOLUTE", p["Y"])
        y_tip = b.switch("FLOAT", b.cmp("LESS_THAN", m("ABSOLUTE", sy), 0.5, *at()), m("MULTIPLY", p["Y"], sy), y_abs, *at())
        phi = m("ARCTAN2", m("ABSOLUTE", p["X"]), y_tip)
        tt = m("MAXIMUM", m("SUBTRACT", 1.0, m("DIVIDE", phi, phi_w)), 0.0)
        k_tip = ma(kt, m("MULTIPLY", m("MULTIPLY", tt, tt), m("MULTIPLY", m("SUBTRACT", 1.0, tt), 6.75)), 1.0)
        # стороны N-угольника: угол от нормали ближайшей стороны
        yq = m("MULTIPLY", p["Y"], fan_q)
        ang = b.node("ShaderNodeMath", *at(), operation="WRAP")
        b.link(m("SUBTRACT", m("ARCTAN2", yq, p["X"]), fan_a0), ang.inputs[0])
        b.link(half_sector, ang.inputs[1])
        b.link(m("MULTIPLY", half_sector, -1.0), ang.inputs[2])
        ang = ang.outputs[0]
        r = m("DIVIDE", m("TANGENT", ang), m("TANGENT", half_sector))
        # у рундиста (s = 1) — полный сдвиг, к площадке и калетте спадает: иначе площадка идёт лепестками
        rad = b.vmath("LENGTH", combine(b, p["X"], yq, 0.0, *at()), None, *at())
        s = m("MINIMUM", m("DIVIDE", m("MULTIPLY", rad, m("COSINE", ang)), fan_a), 1.0)
        k_fan = ma(kf, m("MULTIPLY", m("SUBTRACT", 1.0, m("MULTIPLY", r, r)), m("POWER", s, BULGE_FADE)), 1.0)
        k = b.switch("FLOAT", is_cut(BULGE_TIP), k_fan, k_tip, *at())
        k = b.switch("FLOAT", radial_on, 1.0, k, *at())
        kk = combine(b, k, k, 1.0, *at())
        # Trilliant Corner: в секторе (u, |v|) два треугольника O-A-P и O-P-M, каждый — линейно на O-A-P', O-P'-M'
        u, v = m("MULTIPLY", rad, m("COSINE", ang)), m("MULTIPLY", rad, m("ABSOLUTE", m("SINE", ang)))
        b1 = m("DIVIDE", v, pv)                                          # p = a1 A + b1 P
        a1 = m("DIVIDE", ma(b1, -pu, u), au)
        det = pu * mv - pv * mu                                          # p = a2 P + b2 M
        a2 = m("DIVIDE", ma(u, mv, m("MULTIPLY", v, -mu)), det)
        b2 = m("DIVIDE", ma(v, pu, m("MULTIPLY", u, -pv)), det)
        low = b.cmp("LESS_EQUAL", m("SUBTRACT", m("MULTIPLY", v, pu), m("MULTIPLY", u, pv)), 0.0, *at())
        un = b.switch("FLOAT", low, ma(a2, pu2, m("MULTIPLY", b2, mu2)), ma(a1, au, m("MULTIPLY", b1, pu2)), *at())
        vn = b.switch("FLOAT", low, ma(a2, pv2, m("MULTIPLY", b2, mv2)), m("MULTIPLY", b1, pv2), *at())
        turn = b.node("ShaderNodeVectorRotate", *at(), rotation_type="Z_AXIS")
        b.link(combine(b, un, m("MULTIPLY", vn, m("SIGN", ang)), 0.0, *at()), turn.inputs["Vector"])
        b.link(m("SUBTRACT", m("ARCTAN2", yq, p["X"]), ang), turn.inputs["Angle"])
        c = sep(b, turn.outputs[0], *at())
        cornered = b.switch("VECTOR", trlt_on, point, combine(b, c["X"], m("DIVIDE", c["Y"], fan_q), p["Z"], *at()), *at())
        return b.vmath("MULTIPLY", cornered, kk, *at())

    def subdivided(geo, level):
        n = b.node("GeometryNodeSubdivideMesh", *at())
        b.link(geo, n.inputs["Mesh"])
        n.inputs["Level"].default_value = level
        return n.outputs["Mesh"]

    def bulge_points(stone, loop, on):
        """Точки под дугу у прямых сторон (on). Камень: прежние рёбра — острые, внутри граней — гладко; у новых точек
        контура corner = 0 (прежние вершины после деления — первые)"""
        fine = subdivided(stone, BULGE_LEVEL)
        sharp = b.cmp("GREATER_THAN", b.node("GeometryNodeInputMeshEdgeAngle", *at()).outputs["Unsigned Angle"], 0.005, *at())
        for domain, value in (("FACE", True), ("EDGE", b.boolean("NOT", sharp, None, *at()))):
            n = b.node("GeometryNodeSetShadeSmooth", *at(), domain=domain)
            b.link(fine, n.inputs["Mesh"])
            b._set(n.inputs["Shade Smooth"], value)
            fine = n.outputs["Mesh"]
        return b.switch("GEOMETRY", on, stone, fine, *at()), b.switch("GEOMETRY", on, loop, finer(loop, BULGE_LOOP, False), *at())

    def finer(loop, level, curved):
        """Контур с точками посередине отрезков. curved — предел петли прежний: гладкая вершина встаёт на
        (P- + 6 P + P+) / 8 (узел кубического сплайна), острая остаётся"""
        n0 = b.node("GeometryNodeAttributeDomainSize", *at(), component="MESH")
        b.link(loop, n0.inputs["Geometry"])
        old = icmp(b, "LESS_THAN", b.node("GeometryNodeInputIndex", *at()).outputs[0], n0.outputs["Point Count"], *at())
        out = store(b, subdivided(loop, level), "corner", "FLOAT", "POINT",
                    b.switch("FLOAT", old, 0.0, attr(b, "corner", "FLOAT", *at()), *at()), *at())
        if not curved:
            return out
        soft = both(old, b.cmp("LESS_THAN", attr(b, "corner", "FLOAT", *at()), 0.5, *at()))
        blur = b.node("GeometryNodeBlurAttribute", *at(), data_type="FLOAT_VECTOR")
        b.link(b.node("GeometryNodeInputPosition", *at()).outputs[0], b.enabled(blur, "Value"))
        blur.inputs["Iterations"].default_value = 1
        b.link(b.switch("FLOAT", soft, 0.0, 0.5, *at()), blur.inputs["Weight"])
        return set_pos(out, b.enabled_out(blur, "Value"))

    def first_part(stone, loop):
        stone, loop = bulge_points(stone, loop, both(bulge_on, is_cut(tuple(BULGE_FAN))))
        loop = b.switch("GEOMETRY", both(bulge_on, is_cut(BULGE_TIP)), loop, finer(finer(loop, 1, True), 1, True), *at())
        stone = b.switch("GEOMETRY", first_on, stone, set_pos(stone, first(b.node("GeometryNodeInputPosition", *at()).outputs[0])),
                         *at())
        return stone, bend_loop(loop, lambda p, _x, _y: first(p), first_on, -14000, 12000)

    # --- вторая часть ---
    r1 = m("MINIMUM", m("MAXIMUM", ma(m("DIVIDE", m("MULTIPLY", w, m("TANGENT", alpha)), ln), -2.0, 1.0), TAPER_MIN), 1.0)
    drop = b.switch("FLOAT", taper_on, 0.0, m("MULTIPLY", m("SUBTRACT", 1.0, r1), 0.5), *at())     # половины короткой стороны
    bx = b.switch("FLOAT", box_on, 0.0, m("MULTIPLY", bulge, 2.0), *at())
    by_ = m("DIVIDE", m("MULTIPLY", bx, w), ln)

    def second(point, half):
        """half — полудлина ступени на высоте точки (рундист — 0.5)"""
        p = sep(b, point, *at())
        fx = ma(bx, ma(m("MULTIPLY", p["Y"], p["Y"]), -4.0, 1.0), 1.0)
        fy = ma(by_, ma(m("MULTIPLY", p["X"], p["X"]), -4.0, 1.0), 1.0)
        far = m("ADD", p["X"], 0.5)
        ft = m("MAXIMUM", m("SUBTRACT", 1.0, m("DIVIDE", m("MULTIPLY", drop, far), half)), 0.05)
        return combine(b, m("MULTIPLY", p["X"], fx), m("MULTIPLY", m("MULTIPLY", p["Y"], fy), ft), p["Z"], *at())

    def second_part(stone, loop):
        stone, loop = bulge_points(stone, loop, both(bulge_on, is_cut([c for c in BULGE_BOX if c in STRAIGHT_CUTS])))
        pos = b.node("GeometryNodeInputPosition", *at()).outputs[0]
        p = sep(b, pos, *at())
        ring = b.node("GeometryNodeFieldMinAndMax", *at(), data_type="FLOAT", domain="POINT")
        b.link(m("ABSOLUTE", p["Y"]), b.enabled(ring, "Value"))
        b.link(m("ROUND", m("MULTIPLY", p["Z"], 2000.0)), ring.inputs["Group ID"])
        # у самой калетты ступень уже сдвига: там — пропорционально, как у остальных
        half = m("MAXIMUM", b.enabled_out(ring, "Max"), m("MULTIPLY", drop, 1.25))
        half = b.switch("FLOAT", is_cut(TAPER_RINGS), 0.5, half, *at())
        stone = b.switch("GEOMETRY", second_on, stone, set_pos(stone, second(pos, half)), *at())
        loop = bend_loop(loop, lambda q, _x, _y: second(q, 0.5), second_on, -14000, 15000)
        stone, loop = chamfer(stone, loop)
        # габарит — 1 x 1 (масштаб от центра координат, как у камня-единицы)
        box = b.node("GeometryNodeBoundBox", *at())
        b.link(stone, box.inputs["Geometry"])
        size = sep(b, b.vmath("SUBTRACT", box.outputs["Max"], box.outputs["Min"], *at()), *at())
        fit = combine(b, m("DIVIDE", 1.0, m("MAXIMUM", size["X"], 1e-6)), m("DIVIDE", 1.0, m("MAXIMUM", size["Y"], 1e-6)), 1.0,
                      *at())
        return (b.switch("GEOMETRY", any_on, stone, transform(b, stone, *at(), scale=fit), *at()),
                b.switch("GEOMETRY", any_on, loop, transform(b, loop, *at(), scale=fit), *at()))

    def chamfer(stone, loop):
        """Срез острых углов контура (в мм): у камня — Boolean ящиком у каждого угла, у контура — Fillet Curve в две точки."""
        # Triangle, Trillion: срез углов уменьшает габарит по ширине на kx * Corner, потом он возвращается к Width
        kx = by({"Triangle": 1.0, "Trillion": TRI_CHAMFER_KX}, 0.0)
        c = m("DIVIDE", m("MULTIPLY", corner, w), ma(kx, corner, w))
        mm = combine(b, w, ln, w, *at())
        back = combine(b, m("DIVIDE", 1.0, w), m("DIVIDE", 1.0, ln), m("DIVIDE", 1.0, w), *at())
        big = transform(b, loop, *at(), scale=mm)
        line = b.node("GeometryNodeMeshToCurve", *at())
        b.link(big, line.inputs["Mesh"])
        pos = b.node("GeometryNodeInputPosition", *at()).outputs[0]
        side, dist = [], []
        for off in (-1, 1):
            n = b.node("GeometryNodeOffsetPointInCurve", *at())
            n.inputs["Offset"].default_value = off
            d = b.vmath("SUBTRACT", b.at_index(pos, n.outputs["Point Index"], "FLOAT_VECTOR", *at()), pos, *at())
            side.append(b.vmath("NORMALIZE", d, None, *at()))
            part = b.switch("FLOAT", b.cmp("GREATER_THAN", b.at_index(attr(b, "corner", "FLOAT", *at()), n.outputs["Point Index"],
                                                                      "FLOAT", *at()), 0.5, *at()),
                            CHAMFER_LEG[1], CHAMFER_LEG[0], *at())
            dist.append(m("MULTIPLY", b.vmath("LENGTH", d, None, *at()), part))
        bis = b.vmath("NORMALIZE", b.vmath("ADD", side[0], side[1], *at()), None, *at())
        dot = b.vmath("DOT_PRODUCT", side[0], side[1], *at())
        sin_h = m("SQRT", m("MAXIMUM", m("MULTIPLY", m("SUBTRACT", 1.0, dot), 0.5), 1e-6))
        cos_h = m("SQRT", m("MAXIMUM", m("MULTIPLY", m("ADD", 1.0, dot), 0.5), 0.0))
        leg = m("MINIMUM", m("DIVIDE", m("MULTIPLY", c, 0.5), sin_h), m("MINIMUM", dist[0], dist[1]))
        # выпуклый острый угол (вырез сердца — нет)
        pick = both(b.cmp("GREATER_THAN", attr(b, "corner", "FLOAT", *at()), 0.5, *at()),
                    b.cmp("LESS_THAN", b.vmath("DOT_PRODUCT", bis, pos, *at()), 0.0, *at()))
        cap = b.capture(line.outputs["Curve"], {"Leg": ("FLOAT", leg), "Sin": ("FLOAT", sin_h), "Cos": ("FLOAT", cos_h),
                                                "Bis": ("VECTOR", bis), "Pick": ("BOOLEAN", pick)}, *at())
        o = cap.outputs
        pts = b.node("GeometryNodeCurveToPoints", *at(), mode="EVALUATED")
        b.link(o["Geometry"], pts.inputs["Curve"])
        box = b.node("GeometryNodeMeshCube", *at())
        deep, wide = m("MULTIPLY", m("MULTIPLY", o["Leg"], o["Cos"]), 1.5), m("MULTIPLY", m("MULTIPLY", o["Leg"], o["Sin"]), 3.0)
        iop = b.node("GeometryNodeInstanceOnPoints", *at())
        b.link(pts.outputs["Points"], iop.inputs["Points"])
        b.link(o["Pick"], iop.inputs["Selection"])
        b.link(box.outputs["Mesh"], iop.inputs["Instance"])
        b.link(combine(b, deep, wide, 100.0, *at()), iop.inputs["Scale"])
        turn = b.node("FunctionNodeAlignRotationToVector", *at(), axis="X", pivot_axis="Z")
        b.link(o["Bis"], turn.inputs["Vector"])
        b.link(turn.outputs["Rotation"], iop.inputs["Rotation"])
        # внутренняя грань ящика — на leg cos(половины угла) от вершины внутрь
        shift = m("SUBTRACT", m("MULTIPLY", o["Leg"], o["Cos"]), m("MULTIPLY", deep, 0.5))
        place = b.node("GeometryNodeTranslateInstances", *at())
        b.link(iop.outputs["Instances"], place.inputs["Instances"])
        b.link(b.vmath("SCALE", o["Bis"], shift, *at()), place.inputs["Translation"])
        place.inputs["Local Space"].default_value = False
        boxes = b.node("GeometryNodeRealizeInstances", *at())
        b.link(place.outputs["Instances"], boxes.inputs["Geometry"])
        body = boolean(b, "DIFFERENCE", transform(b, stone, *at(), scale=mm), [boxes.outputs["Geometry"]], *at())
        stone = b.switch("GEOMETRY", chamfer_on, stone, transform(b, body, *at(), scale=back), *at())
        # контур: петля со срезами + места крапанов как были
        fil = b.node("GeometryNodeFilletCurve", *at())
        b.link(o["Geometry"], fil.inputs["Curve"])
        fil.inputs["Mode"].default_value = "Poly"
        fil.inputs["Count"].default_value = 1
        b.link(b.switch("FLOAT", o["Pick"], 0.0, m("MULTIPLY", o["Leg"], m("DIVIDE", o["Sin"], o["Cos"])), *at()),
               fil.inputs["Radius"])
        wire = b.node("GeometryNodeCurveToMesh", *at())
        b.link(fil.outputs["Curve"], wire.inputs["Curve"])
        lone = b.node("GeometryNodeDeleteGeometry", *at(), domain="POINT")
        b.link(big, lone.inputs["Geometry"])
        b.link(icmp(b, "GREATER_THAN", b.node("GeometryNodeInputMeshVertexNeighbors", *at()).outputs["Vertex Count"], 0, *at()),
               lone.inputs["Selection"])
        cut_loop = transform(b, join(b, [wire.outputs["Mesh"], lone.outputs["Geometry"]], *at()), *at(), scale=back)
        return stone, b.switch("GEOMETRY", chamfer_on, loop, cut_loop, *at())
    return first_part, second_part, any_on


def build_stone():
    kept, had_cut = menu_values(bpy.data.node_groups.get(STONE), "Cut")
    ng, b, gi = begin(STONE)
    move_after(ng, "Outline", "Diam")
    move_in_panel(ng, "Height", "Length")
    move_in_panel(ng, "Squareness", "Height")
    move_in_panel(ng, "Corner", "Squareness")
    move_in_panel(ng, "Taper Angle", "Corner")
    move_in_panel(ng, "Side Bulge", "Taper Angle")
    move_in_panel(ng, "Girdle", "Side Bulge")
    w = gi("Stone", "Width")

    # --- огранка: номер пункта Cut; Round — L = W. Входы формы, которых у огранки нет, гасятся (cut_input) ---
    b.section("Cut")
    cut = menu_switch(b, gi(None, "Cut"), CUTS, 0, 800)
    is_em = icmp(b, "EQUAL", cut, 1, 200, 800)
    ln = b.switch("FLOAT", icmp(b, "EQUAL", cut, 0, 200, 650), gi("Stone", "Length"), w, 400, 800)

    bulge = b.math("DIVIDE", cut_input(b, gi("Stone", "Side Bulge"), cut, BULGE_CUTS, 0, 9000), 100.0, 600, 9000)
    corner = cut_input(b, gi("Stone", "Corner"), cut, CORNER_CUTS + CHAMFER_CUTS + ("Trilliant",), 0, 9800)
    alpha = cut_input(b, gi("Stone", "Taper Angle"), cut, TAPER_CUTS, 0, 10600)
    girdle, height = gi("Stone", "Girdle"), gi("Stone", "Height")

    # --- Squareness (Cushion, Oval): точка камня-единицы и контура — по радиусу в k раз,
    # k(θ) = f(n) / f(n0), f(n) = (|cos θ|^n + |sin θ|^n)^(-1/n) — радиус суперэллипса; n = n0 + Squareness (n1 - n0),
    # n0 — степень контура огранки (кушон CUSHION_N0, овал OVAL_N0).
    # 0 % — k = 1 (камень остаётся инстансом объекта, JewelCraft его видит); > 0 — камень — копия меша ---
    b.section("Squareness")
    sq = b.math("DIVIDE", cut_input(b, gi("Stone", "Squareness"), cut, SQUARE_CUTS, -800, 3200), 100.0, 0, 3200)
    is_oval = icmp(b, "EQUAL", cut, CUTS.index("Oval"), 0, 3550)
    sq_on = b.boolean("AND", b.boolean("OR", icmp(b, "EQUAL", cut, CUTS.index("Cushion"), 0, 3400), is_oval, 200, 3450),
                      b.cmp("GREATER_THAN", sq, 0.0, 200, 3200), 400, 3300)
    n0 = b.switch("FLOAT", is_oval, CUSHION_N0, OVAL_N0, 200, 2850)
    n_sq = madd(b, sq, b.math("SUBTRACT", CUSHION_N1, n0, 0, 2900), n0, 200, 3000)

    def squared_pos(x, y):
        """Положение точки камня-единицы при Squareness: (k x, k y, z)"""
        pos = b.node("GeometryNodeInputPosition", x, y).outputs[0]
        p = sep(b, pos, x + 200, y)
        k = k_of(pos, x, y - 300)
        return combine(b, b.math("MULTIPLY", p["X"], k, x + 1600, y), b.math("MULTIPLY", p["Y"], k, x + 1600, y - 150),
                       p["Z"], x + 1800, y)

    def k_of(pos, x, y):
        """k(θ) для поля положения"""
        p = sep(b, pos, x, y)
        th = b.math("ARCTAN2", p["Y"], p["X"], x + 200, y)
        c = b.math("ABSOLUTE", b.math("COSINE", th, None, x + 400, y), None, x + 600, y)
        s_ = b.math("ABSOLUTE", b.math("SINE", th, None, x + 400, y - 150), None, x + 600, y - 150)

        def f(n, yy):
            return b.math("POWER", b.math("ADD", b.math("POWER", c, n, x + 800, yy), b.math("POWER", s_, n, x + 800, yy - 150),
                                          x + 1000, yy),
                          b.math("DIVIDE", -1.0, n, x + 1000, yy - 150), x + 1200, yy)
        return b.math("DIVIDE", f(n_sq, y - 300), f(n0, y - 600), x + 1400, y - 300)

    def squared(p, x, y):
        return b.vmath("SCALE", p, k_of(p, x, y), x + 1600, y + 400)

    def warped_outline(src, warp, on, x, y, steps=3):
        """Контур: предел петли должен пройти через изменённые точки предела. Узел петли (не острый) — точка предела
        L = (P- + 4 P + P+) / 6, цель T = warp(L) (Squareness — k(L) L); управляющие точки — steps шагов Якоби P = (6 T - P- - P+) / 4 (острая
        вершина и место крапана — просто warp(P)). Соседи по петле — через рёбра вершины."""
        pos = b.node("GeometryNodeInputPosition", x, y - 300).outputs[0]
        nbr = []
        for i in (0, 1):
            ev = b.node("GeometryNodeEdgesOfVertex", x, y - 500 - 200 * i)
            ev.inputs["Sort Index"].default_value = i
            verts = b.node("GeometryNodeInputMeshEdgeVertices", x, y - 900)
            both = b.math("ADD", verts.outputs["Vertex Index 1"], verts.outputs["Vertex Index 2"], x + 200, y - 900)
            fa = b.node("GeometryNodeFieldAtIndex", x + 600, y - 500 - 200 * i, data_type="INT", domain="EDGE")
            b.link(both, b.enabled(fa, "Value"))
            b.link(ev.outputs["Edge Index"], fa.inputs["Index"])
            # номер самой вершины вычитается снаружи: внутри узла поле считается на рёбрах, там Index — номер ребра
            nbr.append(b.math("SUBTRACT", b.enabled_out(fa, "Value"), b.node("GeometryNodeInputIndex", x, y - 1050).outputs[0],
                              x + 700, y - 500 - 200 * i))
        loop_v = icmp(b, "EQUAL", b.node("GeometryNodeInputMeshVertexNeighbors", x, y - 1200).outputs["Vertex Count"], 2,
                      x + 200, y - 1200)
        smooth = b.boolean("AND", loop_v, b.cmp("LESS_EQUAL", attr(b, "corner", "FLOAT", x, y - 1350), 0.5, x + 200, y - 1350),
                           x + 400, y - 1300)
        lim = b.vmath("SCALE", vma(b, pos, (4.0, 4.0, 4.0), b.vmath("ADD", b.at_index(pos, nbr[0], "FLOAT_VECTOR", x + 800, y - 500),
                                                                     b.at_index(pos, nbr[1], "FLOAT_VECTOR", x + 800, y - 700),
                                                                     x + 1000, y - 600), x + 1200, y - 500),
                      1.0 / 6.0, x + 1400, y - 500)
        lim = b.switch("VECTOR", smooth, pos, lim, x + 1600, y - 500)
        target = warp(lim, x + 1600, y - 900)
        geo = store(b, src, "_sq_t", "FLOAT_VECTOR", "POINT", target, x + 3400, y)
        geo = store(b, geo, "_sq_p", "FLOAT_VECTOR", "POINT", warp(pos, x + 1600, y - 1700), x + 3600, y)
        for it in range(steps):
            xx = x + 3800 + 600 * it
            pp = attr(b, "_sq_p", "FLOAT_VECTOR", xx, y - 300)
            tt = attr(b, "_sq_t", "FLOAT_VECTOR", xx, y - 450)
            jac = b.vmath("SCALE", b.vmath("SUBTRACT", b.vmath("SCALE", tt, 6.0, xx + 200, y - 450),
                                           b.vmath("ADD", b.at_index(pp, nbr[0], "FLOAT_VECTOR", xx + 200, y - 600),
                                                   b.at_index(pp, nbr[1], "FLOAT_VECTOR", xx + 200, y - 750), xx + 400, y - 600),
                                           xx + 400, y - 450), 0.25, xx + 500, y - 450)
            geo = store(b, geo, "_sq_p", "FLOAT_VECTOR", "POINT", b.switch("VECTOR", smooth, pp, jac, xx + 550, y - 300),
                        xx + 600, y)
        sp = b.node("GeometryNodeSetPosition", x + 4000 + 600 * steps, y)
        b.link(geo, sp.inputs["Geometry"])
        b.link(attr(b, "_sq_p", "FLOAT_VECTOR", x + 5600, y - 300), sp.inputs["Position"])
        rm = b.node("GeometryNodeRemoveAttribute", x + 6000, y)
        rm.inputs["Pattern Mode"].default_value = "Wildcard"
        rm.inputs["Name"].default_value = "_sq_*"
        b.link(sp.outputs["Geometry"], rm.inputs["Geometry"])
        return b.switch("GEOMETRY", on, src, rm.outputs["Geometry"], x + 6200, y)
    b.frame = None

    # --- объект камня: Diam, а пуст (нет вершин) — встроенный камень-единица огранки ---
    b.section("Diam")
    given = b.node("GeometryNodeAttributeDomainSize", 800, 1200, component="MESH")
    b.link(object_info(b, gi(None, "Diam"), "ORIGINAL", 600, 1200, instance=False).outputs["Geometry"],
           given.inputs["Geometry"])
    pick = b.node("GeometryNodeSwitch", 1200, 1200, input_type="OBJECT")
    b.link(icmp(b, "GREATER_THAN", given.outputs["Point Count"], 0, 1000, 1200), pick.inputs["Switch"])
    b.link(by_cut(b, cut, [builtin_stone(c.upper()) for c in CUTS], 1000, 1000), pick.inputs["False"])
    b.link(gi(None, "Diam"), pick.inputs["True"])
    diam = pick.outputs["Output"]

    unit0 = object_info(b, diam, "ORIGINAL", 0, 400, instance=False).outputs["Geometry"]
    unit, tri_on, tri_warp = trillion_shape(b, cut, unit0, bulge)
    unit, girdle_on, lift = girdle_shape(b, unit, girdle, height, w, unit0, tri_on)

    # --- свои места крапанов: вершины без рёбер собственного меша объекта (мм, z не важен) ---
    # из проходящей геометрии они убираются (на выход не попадают), остальной меш — как был
    b.section("Own Sites")
    parts = b.node("GeometryNodeSeparateComponents", 0, 2400)
    b.link(b.g("Geometry"), parts.inputs["Geometry"])
    own_mesh = parts.outputs["Mesh"]
    own_loose = icmp(b, "EQUAL", b.node("GeometryNodeInputMeshVertexNeighbors", 0, 2200).outputs["Vertex Count"], 0,
                     200, 2200)
    own_pts = b.node("GeometryNodeMeshToPoints", 400, 2400, mode="VERTICES")
    b.link(own_mesh, own_pts.inputs["Mesh"])
    b.link(own_loose, own_pts.inputs["Selection"])
    own_n = b.node("GeometryNodeAttributeDomainSize", 600, 2600, component="POINTCLOUD")
    b.link(own_pts.outputs["Points"], own_n.inputs["Geometry"])
    has_own = icmp(b, "GREATER_THAN", own_n.outputs["Point Count"], 0, 800, 2600)
    # в единичные координаты контура: (x / W, y / L, 0)
    own_unit = b.node("GeometryNodeSetPosition", 800, 2400)
    b.link(own_pts.outputs["Points"], own_unit.inputs["Geometry"])
    b.link(b.vmath("MULTIPLY", b.node("GeometryNodeInputPosition", 600, 2200).outputs[0],
                   combine(b, b.math("DIVIDE", 1.0, w, 400, 2000), b.math("DIVIDE", 1.0, ln, 400, 1850), 0.0, 600, 2000),
                   800, 2200), own_unit.inputs["Position"])
    own_verts = b.node("GeometryNodePointsToVertices", 1000, 2400)
    b.link(own_unit.outputs["Geometry"], own_verts.inputs["Points"])
    kept_mesh = b.node("GeometryNodeDeleteGeometry", 400, 2800, domain="POINT")
    b.link(own_mesh, kept_mesh.inputs["Geometry"])
    b.link(own_loose, kept_mesh.inputs["Selection"])
    passing = join(b, [kept_mesh.outputs["Geometry"]] + [o for o in parts.outputs if o.name != "Mesh"], 600, 2800)

    # --- контур: Outline, а пуст — встроенный контур огранки (у Round и Emerald его нет, но есть свои места —
    # встроенный по RULES) ---
    b.section("Outline")
    o_given = b.node("GeometryNodeAttributeDomainSize", 800, 1700, component="MESH")
    b.link(object_info(b, gi(None, "Outline"), "ORIGINAL", 600, 1700, instance=False).outputs["Geometry"],
           o_given.inputs["Geometry"])
    o_pick = b.node("GeometryNodeSwitch", 1200, 1700, input_type="OBJECT")
    b.link(icmp(b, "GREATER_THAN", o_given.outputs["Point Count"], 0, 1000, 1700), o_pick.inputs["Switch"])
    # у Emerald с Side Bulge или Taper Angle своей ветки мало — тоже встроенный контур
    em_shape = b.boolean("AND", is_em, b.boolean("OR", b.cmp("GREATER_THAN", b.math("ABSOLUTE", bulge, None, 0, 1900), 1e-5,
                                                           200, 1900), b.cmp("GREATER_THAN", alpha, 0.0, 200, 1750), 400, 1900),
                         600, 1900)
    b.link(b.switch("OBJECT", b.boolean("OR", has_own, em_shape, 800, 1900), by_cut(b, cut, [builtin_outline(c.upper()) for c in CUTS], 800, 1500),
                    by_cut(b, cut, [builtin_outline(c.upper(), force=True) for c in CUTS], 800, 1300), 1000, 1500),
           o_pick.inputs["False"])
    b.link(gi(None, "Outline"), o_pick.inputs["True"])
    outline = object_info(b, o_pick.outputs["Output"], "ORIGINAL", 1400, 1700, instance=False).outputs["Geometry"]
    outline = warped_outline(outline, squared, sq_on, 1400, 4400)
    outline = warped_outline(outline, tri_warp, tri_on, 1400, 7400, steps=8)
    b.section("Outline")
    o_size = b.node("GeometryNodeAttributeDomainSize", 1600, 1500, component="MESH")
    b.link(outline, o_size.inputs["Geometry"])
    has_outline = icmp(b, "GREATER_THAN", o_size.outputs["Point Count"], 0, 1800, 1500)

    # --- замеры камня-единицы: высоты, край площадки, срезы углов ---
    b.section("Unit Stone")
    bb = b.node("GeometryNodeBoundBox", 200, 400)
    b.link(unit, bb.inputs["Geometry"])
    zmax, zmin = sep(b, bb.outputs["Max"], 400, 450)["Z"], sep(b, bb.outputs["Min"], 400, 300)["Z"]
    p = sep(b, b.node("GeometryNodeInputPosition", 200, 100).outputs[0], 400, 100)
    on_table = b.cmp("GREATER_THAN", p["Z"], b.math("MULTIPLY", zmax, 0.999, 600, 250), 800, 250)
    r_xy = b.vmath("LENGTH", combine(b, p["X"], p["Y"], 0.0, 600, 100), None, 800, 100)
    ax = b.math("ABSOLUTE", p["X"], None, 600, -50)
    ay = b.math("ABSOLUTE", p["Y"], None, 600, -200)
    # край площадки: Round — max length(xy), Emerald и огранки по контуру — max |x| (как My_Gem_Cast)
    edge = stat(b, unit, b.switch("FLOAT", b.boolean("OR", is_em, has_outline, 800, -350), r_xy, ax, 1000, 100),
                on_table, "POINT", "Max", 1200, 250)
    crown = b.math("MULTIPLY", w, b.math("SUBTRACT", 0.5, edge, 1400, 250), 1600, 250)
    # срез угла рундиста: у края габарита по Y max |x| = 0.5 - cx_u, у края по X max |y| = 0.5 - cy_u (катеты, единицы)
    mx = stat(b, unit0, ax, b.cmp("GREATER_EQUAL", ay, 0.5 - EPS, 1000, -50), "POINT", "Max", 1200, -50)
    my = stat(b, unit0, ay, b.cmp("GREATER_EQUAL", ax, 0.5 - EPS, 1000, -250), "POINT", "Max", 1200, -250)
    cx_u = b.math("SUBTRACT", 0.5, mx, 1400, -50)
    cy_u = b.math("SUBTRACT", 0.5, my, 1400, -250)
    # Taper: короткое основание / длинное — 2 max |y| у края x = +0.5 (длинное основание камня-единицы — 1)
    r0 = b.math("MULTIPLY", stat(b, unit, ay, b.cmp("GREATER_EQUAL", p["X"], 0.5 - EPS, 1000, -450), "POINT", "Max",
                                 1200, -450), 2.0, 1400, -450)

    # --- Corner (CORNER_CUTS): скос угла рундиста длиной Corner мм (0 — как у камня), катеты cx_u, cy_u — в t раз
    # (t не больше CORNER_MAX * 0.5 / max катета). Ступенчатые — сдвиг вдоль скоса: E = (|x| - 0.5) / cx_u -
    # (|y| - 0.5) / cy_u, вершина стороны X (E > 0) — |y| -= (t - 1) E cy_u, стороны Y — |x| += (t - 1) E cx_u: кольца
    # ступеней — восьмиугольники с равным отступом, линии скосов остаются параллельными, грани плоские, киль (E = 0)
    # на месте. CORNER_FAN — веер из центра: четверть — треугольники O-A-P, O-P-Q, O-Q-B (P, Q — концы скоса), у
    # каждого своё линейное отображение с P -> P', Q -> Q'; грани Octagon лучей OP, OQ не пересекают. Контур — веером
    # у всех (концы скосов те же, места крапанов на серединах скосов остаются серединами) ---
    b.section("Corner")
    ox, oy, cnt = -6000, 6000, [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    def ma(a, k, c):
        return madd(b, a, k, c, *at())

    def any_cut(names):
        out = None
        for nm in names:
            e_ = icmp(b, "EQUAL", cut, CUTS.index(nm), *at())
            out = e_ if out is None else b.boolean("OR", out, e_, *at())
        return out

    first_part, second_part, stages_on = shape_stages(b, cut, unit, outline, w, ln, bulge, corner, alpha, warped_outline)
    stage_stone, outline = first_part(unit, outline)
    b.section("Corner")
    c0 = b.vmath("LENGTH", combine(b, m("MULTIPLY", w, cx_u), m("MULTIPLY", ln, cy_u), 0.0, *at()), None, *at())
    t = m("MINIMUM", m("DIVIDE", corner, m("MAXIMUM", c0, 1e-6)),
          m("DIVIDE", 0.5 * CORNER_MAX, m("MAXIMUM", m("MAXIMUM", cx_u, cy_u), 1e-6)))
    corner_on = b.boolean("AND", any_cut(CORNER_CUTS),
                          b.boolean("AND", b.cmp("GREATER_THAN", corner, 0.0, *at()),
                                    b.cmp("GREATER_THAN", m("MINIMUM", cx_u, cy_u), EPS, *at()), *at()), *at())
    tm1 = m("SUBTRACT", t, 1.0)
    pos = b.node("GeometryNodeInputPosition", *at()).outputs[0]
    p_ = sep(b, pos, *at())
    ax_, ay_ = m("ABSOLUTE", p_["X"]), m("ABSOLUTE", p_["Y"])
    sx_, sy_ = m("SIGN", p_["X"]), m("SIGN", p_["Y"])
    # ступенчатые: вдоль скоса
    e = m("SUBTRACT", m("DIVIDE", m("SUBTRACT", ax_, 0.5), cx_u), m("DIVIDE", m("SUBTRACT", ay_, 0.5), cy_u))
    f_step = combine(b, m("MULTIPLY", sx_, ma(m("MULTIPLY", tm1, m("MINIMUM", e, 0.0)), cx_u, ax_)),
                     m("MULTIPLY", sy_, ma(m("MULTIPLY", tm1, m("MAXIMUM", e, 0.0)), m("MULTIPLY", cy_u, -1.0), ay_)),
                     p_["Z"], *at())
    # веер: P = (0.5, py), Q = (qx, 0.5) -> P' = (0.5, py2), Q' = (qx2, 0.5); p = a P + b Q
    py, qx = m("SUBTRACT", 0.5, cy_u), m("SUBTRACT", 0.5, cx_u)
    py2, qx2 = ma(t, m("MULTIPLY", cy_u, -1.0), 0.5), ma(t, m("MULTIPLY", cx_u, -1.0), 0.5)
    cr_p = m("SUBTRACT", m("MULTIPLY", ay_, 0.5), m("MULTIPLY", ax_, py))     # P x p: <= 0 — не выше луча OP
    cr_q = m("SUBTRACT", m("MULTIPLY", ay_, qx), m("MULTIPLY", ax_, 0.5))     # Q x p: >= 0 — не ниже луча OQ
    d = m("SUBTRACT", 0.25, m("MULTIPLY", py, qx))                            # P x Q
    a_, b_ = m("DIVIDE", m("MULTIPLY", cr_q, -1.0), d), m("DIVIDE", cr_p, d)
    low = b.cmp("LESS_EQUAL", cr_p, 0.0, *at())
    high = b.cmp("GREATER_EQUAL", cr_q, 0.0, *at())
    fx = b.switch("FLOAT", low, b.switch("FLOAT", high, ma(a_, 0.5, m("MULTIPLY", b_, qx2)),
                                         m("MULTIPLY", ax_, m("DIVIDE", qx2, qx)), *at()), ax_, *at())
    fy = b.switch("FLOAT", low, b.switch("FLOAT", high, ma(b_, 0.5, m("MULTIPLY", a_, py2)), ay_, *at()),
                  m("MULTIPLY", ay_, m("DIVIDE", py2, py)), *at())
    f_fan = combine(b, m("MULTIPLY", sx_, fx), m("MULTIPLY", sy_, fy), p_["Z"], *at())

    # --- Taper Angle (Taper): боковая сторона под углом α к оси камня (поперёк оснований), в мм:
    # короткое основание / длинное r1 = 1 - 2 W tan α / L (не меньше TAPER_MIN). В мм шаблона TAPER_SIZE (tw x tl)
    # кольцо с отступом d: |Y| = tl / 2 - (tw / 2 + X) s - d q, s = tl (1 - r) / (2 tw), q = sqrt(1 + s^2),
    # d = tw / 2 - |X| — сдвиг |Y| на (tw / 2 + X)(s0 - s1) + (tw / 2 - |X|)(q0 - q1): грани плоские, длинное
    # основание на месте ---
    b.section("Taper")
    tw, tl = TAPER_SIZE
    r1 = m("MINIMUM", m("MAXIMUM", ma(m("DIVIDE", m("MULTIPLY", w, m("TANGENT", alpha)), ln), -2.0, 1.0), TAPER_MIN), 1.0)
    taper_on = b.boolean("AND", icmp(b, "EQUAL", cut, CUTS.index("Taper"), *at()),
                         b.cmp("GREATER_THAN", alpha, 0.0, *at()), *at())

    def slope(r):
        s = ma(r, -0.5 * tl / tw, 0.5 * tl / tw)
        return s, m("SQRT", ma(s, s, 1.0))
    s0, q0 = slope(r0)
    s1, q1 = slope(r1)
    tx = m("MULTIPLY", p_["X"], tw)
    dy = m("ADD", m("MULTIPLY", m("ADD", tx, tw / 2), m("SUBTRACT", s0, s1)),
           m("MULTIPLY", m("SUBTRACT", tw / 2, m("ABSOLUTE", tx)), m("SUBTRACT", q0, q1)))
    f_taper = combine(b, p_["X"], ma(sy_, m("DIVIDE", dy, tl), p_["Y"]), p_["Z"], *at())

    # --- изменённый камень-единица и контур (после Squareness). Сдвиги — у разных огранок, вместе не бывают ---
    b.section("Shape")
    deform_on = b.boolean("OR", b.boolean("OR", sq_on, tri_on, *at()), b.boolean("OR", corner_on, taper_on, *at()), *at())
    shape_on = b.boolean("OR", deform_on, girdle_on, *at())
    any_shape = b.boolean("OR", shape_on, stages_on, *at())
    plain = b.switch("VECTOR", taper_on, pos, f_taper, *at())
    st_pos = b.switch("VECTOR", sq_on, b.switch("VECTOR", corner_on, plain,
                                                b.switch("VECTOR", any_cut(CORNER_FAN), f_step, f_fan, *at()), *at()),
                      squared_pos(ox - 2200, oy), *at())
    sp = b.node("GeometryNodeSetPosition", *at())
    b.link(stage_stone, sp.inputs["Geometry"])
    b.link(st_pos, sp.inputs["Position"])
    unit_d = b.switch("GEOMETRY", deform_on, stage_stone, sp.outputs["Geometry"], *at())
    sp_o = b.node("GeometryNodeSetPosition", *at())
    b.link(outline, sp_o.inputs["Geometry"])
    b.link(b.switch("VECTOR", corner_on, plain, f_fan, *at()), sp_o.inputs["Position"])
    outline = b.switch("GEOMETRY", b.boolean("OR", corner_on, taper_on, *at()), outline, sp_o.outputs["Geometry"], *at())
    unit_d, outline = second_part(unit_d, outline)
    b.section("Shape")
    t_eff = b.switch("FLOAT", corner_on, 1.0, t, *at())
    cx = b.switch("FLOAT", is_em, 0.0, m("MULTIPLY", w, m("MULTIPLY", cx_u, t_eff)), *at())
    cy = b.switch("FLOAT", is_em, 0.0, m("MULTIPLY", ln, m("MULTIPLY", cy_u, t_eff)), *at())

    # --- материал камня: задан ли (пробная грань без материала) ---
    b.section("Stone Material")
    mat = gi("Stone", "Stone Material")
    probe = b.node("GeometryNodeMeshGrid", 0, -1300)
    probe.inputs["Vertices X"].default_value = probe.inputs["Vertices Y"].default_value = 2
    probed = b.node("GeometryNodeSetMaterial", 200, -1300)
    b.link(probe.outputs["Mesh"], probed.inputs["Geometry"])
    b.link(mat, probed.inputs["Material"])
    empty = b.node("GeometryNodeMaterialSelection", 200, -1500).outputs["Selection"]
    no_mat = b.cmp("GREATER_THAN", stat(b, probed.outputs["Geometry"], empty, None, "FACE", "Max", 400, -1300), 0.5,
                   600, -1300)

    # --- камень: инстанс Diam (W, L, sz) или невидимый носитель (масштаб 0). sz — масштаб по Z: Height > 0 —
    # полная высота камня Height (от калетты до площадки), иначе Width (пропорция камня-единицы) ---
    b.section("Stone")
    sz = b.switch("FLOAT", b.cmp("GREATER_THAN", height, 0.0, -400, -850), w,
                  b.math("DIVIDE", height, b.math("MAXIMUM", b.math("SUBTRACT", zmax, zmin, -600, -1000), 1e-6,
                                                  -400, -1000), -200, -1000), -200, -850)
    s_stone = combine(b, w, ln, sz, 0, -700)
    # Squareness / Corner / Taper Angle в работе — инстанс изменённой копии меша камня-единицы (атрибуты gem_* те же)
    sq_inst = b.node("GeometryNodeGeometryToInstance", 0, -2000)
    b.link(unit_d, sq_inst.inputs["Geometry"])
    shown = transform(b, b.switch("GEOMETRY", any_shape, object_info(b, diam, "ORIGINAL", 0, -500).outputs["Geometry"],
                                  sq_inst.outputs["Instances"], 100, -500), 200, -500, scale=s_stone)
    painted = b.node("GeometryNodeSetMaterial", 400, -700)
    b.link(shown, painted.inputs["Geometry"])
    b.link(mat, painted.inputs["Material"])
    shown = b.switch("GEOMETRY", no_mat, painted.outputs["Geometry"], shown, 400, -500)
    g2i = b.node("GeometryNodeGeometryToInstance", 200, -900)
    b.link(unit_d, g2i.inputs["Geometry"])
    carrier = transform(b, g2i.outputs["Instances"], 400, -900, scale=(0.0, 0.0, 0.0))
    stone = b.switch("GEOMETRY", gi(None, "ShowStone"), carrier, shown, 600, -500)
    # встроенного камня в файле нет — камня нет
    size = b.node("GeometryNodeAttributeDomainSize", 400, -1100, component="MESH")
    b.link(unit, size.inputs["Geometry"])
    stone = gate(b, icmp(b, "GREATER_THAN", size.outputs["Point Count"], 0, 600, -1100), stone, 800, -500)
    values = {"gem_r": b.math("MULTIPLY", w, 0.5, 800, -1300), "gem_size": w, "gem_length": ln, "gem_cut": cut,
              "gem_table": b.math("MULTIPLY", zmax, sz, 800, -1460), "gem_culet": b.math("MULTIPLY", zmin, sz, 800, -1620),
              "gem_sz": sz, "gem_lift": b.math("MULTIPLY", lift, sz, 800, -1780),
              "gem_crown": crown, "gem_cx": cx, "gem_cy": cy, "set_tilt": gi("Setting", "Tilt"),
              "set_below": gi("Setting", "Below Culet"), "set_subdiv": gi("Setting", "Subdivision"),
              "set_on": gi("Setting", "Set"), "set_round": gi("Setting", "Edge Round")}
    for i, (name, dtype) in enumerate(ATTRS):
        stone = store(b, stone, name, dtype, "INSTANCE", values[name], 1000 + 200 * i, -500)
    # второй невидимый носитель — контур: инстанс меша контура с масштабом 0 и gem_outline = 1 (gem_r = 0)
    b.section("Outline Carrier")
    # свои места вместо мест контура: вершины контура без рёбер убрать, свои добавить (приоритет:
    # свой меш > Outline > встроенный)
    o_loose = b.node("GeometryNodeDeleteGeometry", 1200, 2300, domain="POINT")
    b.link(outline, o_loose.inputs["Geometry"])
    b.link(icmp(b, "EQUAL", b.node("GeometryNodeInputMeshVertexNeighbors", 1000, 2500).outputs["Vertex Count"], 0,
                1200, 2500), o_loose.inputs["Selection"])
    carried = b.switch("GEOMETRY", has_own, outline, join(b, [o_loose.outputs["Geometry"], own_verts.outputs["Mesh"]],
                                                          1400, 2300), 1600, 2300)
    o_inst = b.node("GeometryNodeGeometryToInstance", 1400, 2000)
    b.link(carried, o_inst.inputs["Geometry"])
    o_carrier = store(b, transform(b, o_inst.outputs["Instances"], 1600, 2000, scale=(0.0, 0.0, 0.0)), "gem_outline",
                      "FLOAT", "INSTANCE", 1.0, 1800, 2000)
    o_carrier = gate(b, has_outline, o_carrier, 2000, 2000)
    out = join(b, [passing, stone, o_carrier], 1000 + 200 * len(ATTRS), 0)
    finish(b, ng, out, 1200 + 200 * len(ATTRS))
    restore_menu(ng, "Cut", CUTS, kept, had_cut)
    return ng


# --- My_Stone_Prongs ---------------------------------------------------------------------------

def build_claw_cage(b, d, bottom_z, dome_z, tilt, inter, table_z, crown, set_on, cover, height, claw_len, claw_tip,
                    bow, swell, ox, oy, crown_z0=0.0):
    """Клетка крапана-когтя: ящик из 4 колец по 4 вершины, основание на z = 0, ось +Z, ось X — наружу
    (как build_prong_cage, кладётся тем же сдвигом и наклоном). Кольцо — центр (cx, cz), направление
    пути n в плоскости XZ, полутолщина поперёк пути (в плоскости XZ), полуширина по Y у наружных и у
    внутренних вершин.
    Не Set — кольца на оси ствола, поперёк неё: основание, шейка (z_sh - CLAW_NECK ø, держит ствол
    прямым), плечо 0.9 hb на z_sh = площадка + Above Table, кончик Claw Tip % hb на Claw Length ø выше.
    Set — коготь дугой, по прежним крапанам Владимира (4 кольца, изгиб растянут на всю ногу): пятка; колено
    на оси на CLAW_KNEE высоты ноги, вынесено наружу на Claw Bow (клетка — на 1.5 Bow: предел (A + 4 B + C) / 6),
    толще поперёк на Claw Swell %; плечо — на оси над рундистом, вертикальное; кончик — клин: наружные вершины
    — спинка над плечом, внутренние — остриё на короне (ширина Claw Tip % hb). Спинка и остриё клетки — из
    предела SubD их угловых вершин (CLAW_W_*): верх крюка на Set Height % высоты площадки, остриё — на
    Set Cover % пути по короне, утоплено по -N на CLAW_TIP_SINK ø (точный контакт даёт рез оболочкой камня).
    Плоскость крапана (мир): x — наружу от оси крапана на рундисте, z — от плоскости рундиста; место на
    рундисте — x = -rk; корона (0, z0) — (c, h) от места внутрь. crown_z0 — высота начала короны у места."""
    _pr, rc, _gc = mods()
    b.section("Claw Cage")
    cnt = [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    def ma(a, k, c):
        return madd(b, a, k, c, *at())

    cos_t, sin_t = m("COSINE", tilt), m("SINE", tilt)
    hb = m("MULTIPLY", d, rc.H_BOT)
    tip_h = m("MULTIPLY", hb, m("DIVIDE", claw_tip, 100.0))
    rk = m("MULTIPLY", d, m("SUBTRACT", 0.5, m("DIVIDE", inter, 100.0)))   # ось крапана от рундиста
    boff = m("DIVIDE", bottom_z, cos_t)
    low = m("MULTIPLY", d, rc.MIN_BREAK)

    def axis_z(zw):
        """высота в системе ствола точки оси на высоте zw над рундистом"""
        return m("SUBTRACT", m("DIVIDE", zw, cos_t), boff)

    def to_stem(xw, z):
        """точка плоскости крапана в мире (x наружу от оси на рундисте, z) -> система ствола (x, z)"""
        return (m("SUBTRACT", m("MULTIPLY", xw, cos_t), m("MULTIPLY", z, sin_t)),
                m("SUBTRACT", m("ADD", m("MULTIPLY", xw, sin_t), m("MULTIPLY", z, cos_t)), boff))

    # --- заготовка: кольца на оси, поперёк ствола: (cx, cz, nx, nz, полутолщина, полуширина x 2) ---
    z1 = m("MAXIMUM", axis_z(ma(d, -CLAW_NECK, dome_z)), low)
    z2 = m("MAXIMUM", axis_z(dome_z), ma(d, 0.05, z1))
    z3 = ma(claw_len, d, z2)
    sh, tp = m("MULTIPLY", hb, 0.9), tip_h
    # шейка: предел SubD ~ (основание + 4 шейка + плечо) / 6 — шейка чуть больше hb, чтобы ствол у неё был ø
    nk = m("MULTIPLY", hb, CLAW_NECK_SIZE)
    blank = [(0.0, 0.0, 0.0, 1.0, hb, hb, hb), (0.0, z1, 0.0, 1.0, nk, nk, nk), (0.0, z2, 0.0, 1.0, sh, sh, sh),
             (0.0, z3, 0.0, 1.0, tp, tp, tp)]

    # --- коготь Set ---
    c, h = crown, m("SUBTRACT", table_z, crown_z0)        # h — подъём короны от её начала
    ln = m("SQRT", m("ADD", m("MULTIPLY", c, c), m("MULTIPLY", h, h)))
    cov = m("MAXIMUM", m("DIVIDE", cover, 100.0), 0.05)
    sink = m("MULTIPLY", d, CLAW_TIP_SINK)
    # колено
    zk = m("MAXIMUM", axis_z(m("MULTIPLY", bottom_z, CLAW_KNEE)), low)
    ht_k = m("MULTIPLY", hb, ma(swell, 0.015, 1.0))        # клетка: 1 + 1.5 Swell
    # плечо: на оси, вертикально
    z_c = m("MULTIPLY", d, CLAW_SHOULDER)
    c_s = to_stem(0.0, z_c)
    ht_c = m("MULTIPLY", hb, 1.02)
    # предел острия: точка короны на cov пути, утоплена по -N = (h, -c) / L на sink (x наружу: внутрь = -x)
    x_l = m("SUBTRACT", m("MULTIPLY", m("ADD", rk, m("MULTIPLY", cov, c)), -1.0), m("MULTIPLY", sink, m("DIVIDE", h, ln)))
    z_l = m("SUBTRACT", ma(cov, h, crown_z0), m("MULTIPLY", sink, m("DIVIDE", c, ln)))
    # предел верха крюка: Set Height % высоты площадки, не ниже плеча + 0.3 ø (крюк не ниже своего плеча)
    z_t = m("MAXIMUM", m("MULTIPLY", m("MULTIPLY", table_z, m("DIVIDE", height, 100.0)), CLAW_TOP), ma(d, 0.3, z_c))
    x_b = m("MULTIPLY", d, -CLAW_BACK)
    wo, ws, wf = CLAW_W_OWN, CLAW_W_SIDE, CLAW_W_FAR
    # остриё: x_l = wo x_p + ws x_b + ws (-ht_c) + wf ht_c
    x_p = m("DIVIDE", ma(ht_c, ws - wf, ma(x_b, -ws, x_l)), wo)
    # высоты спинки и острия: z_t = wo z_b + ws z_p + (ws + wf) z_c, z_l = wo z_p + ws z_b + (ws + wf) z_c
    kz = m("MULTIPLY", z_c, ws + wf)
    rt, rl = m("SUBTRACT", z_t, kz), m("SUBTRACT", z_l, kz)
    det = wo * wo - ws * ws
    z_b = m("MAXIMUM", m("DIVIDE", m("SUBTRACT", m("MULTIPLY", rt, wo), m("MULTIPLY", rl, ws)), det), ma(d, 0.25, z_c))
    z_p = m("DIVIDE", m("SUBTRACT", m("MULTIPLY", rl, wo), m("MULTIPLY", rt, ws)), det)
    bs, ps = to_stem(x_b, z_b), to_stem(x_p, z_p)
    ex, ez = m("SUBTRACT", bs[0], ps[0]), m("SUBTRACT", bs[1], ps[1])
    el = m("MAXIMUM", m("SQRT", m("ADD", m("MULTIPLY", ex, ex), m("MULTIPLY", ez, ez))), 1e-4)
    claw = [(0.0, 0.0, 0.0, 1.0, hb, hb, hb),
            (m("MULTIPLY", bow, 1.5), zk, 0.0, 1.0, ht_k, hb, hb),
            (c_s[0], c_s[1], m("MULTIPLY", sin_t, -1.0), cos_t, ht_c, hb, hb),
            # кольцо-клин: e = (спинка - остриё) / длина = (nz, -nx)
            (m("MULTIPLY", m("ADD", bs[0], ps[0]), 0.5), m("MULTIPLY", m("ADD", bs[1], ps[1]), 0.5),
             m("MULTIPLY", m("DIVIDE", ez, el), -1.0), m("DIVIDE", ex, el), m("MULTIPLY", el, 0.5),
             m("MULTIPLY", hb, 1.05), tip_h)]

    # --- клетка: цилиндр 4 x 4 кольца, crease на кольце основания ---
    b.section("Claw Cage")
    segs = 3
    cyl = b.node("GeometryNodeMeshCylinder", ox - 800, oy, fill_type="NGON")
    cyl.inputs["Vertices"].default_value = 4
    cyl.inputs["Side Segments"].default_value = segs
    cyl.inputs["Radius"].default_value = 2.0 ** 0.5
    cyl.inputs["Depth"].default_value = 2.0
    # углы на диагоналях (+-1, +-1): сторона квадрата смотрит на камень
    rot = transform(b, cyl.outputs["Mesh"], ox - 600, oy, rotation=(0.0, 0.0, pi / 4))
    p = sep(b, b.node("GeometryNodeInputPosition", ox - 600, oy - 300).outputs[0], ox - 400, oy - 300)
    geo = store(b, rot, "crease_edge", "FLOAT", "EDGE", b.cmp("LESS_THAN", p["Z"], -0.8, ox - 400, oy - 450),
                ox - 400, oy)
    rings = [tuple(b.switch("FLOAT", set_on, x, y_, *at()) for x, y_ in zip(r0, r1)) for r0, r1 in zip(blank, claw)]
    # угол кольца: центр + x * полутолщина * e + y * полуширина, e = (nz, -nx) — поперёк пути
    ring = m("ROUND", m("MULTIPLY", m("ADD", p["Z"], 1.0), segs * 0.5))
    cx, cz, nx, nzr, ht, hw_out, hw_in = (index_switch(b, "FLOAT", ring, [r[k] for r in rings], *at()) for k in range(7))
    hw = b.switch("FLOAT", b.cmp("GREATER_THAN", p["X"], 0.0, *at()), hw_in, hw_out, *at())
    sp = b.node("GeometryNodeSetPosition", *at())
    b.link(geo, sp.inputs["Geometry"])
    b.link(combine(b, ma(p["X"], m("MULTIPLY", ht, nzr), cx), m("MULTIPLY", p["Y"], hw),
                   ma(p["X"], m("MULTIPLY", m("MULTIPLY", ht, nx), -1.0), cz), *at()), sp.inputs["Position"])
    return sp.outputs["Geometry"]


def lattice_rings(b, geo, ids, rings, width, hh, x, y):
    """Брусок по решётке: кольцо k — отрезок (внутренняя, наружная точка) в плоскости XZ; поперёк — 4 точки
    отрезка (концы и на hh от них), вбок по Y — ±width/2 и на hh внутрь."""
    i, j, k = ids
    p_in = index_switch(b, "VECTOR", k, [r[0] for r in rings], x, y)
    p_out = index_switch(b, "VECTOR", k, [r[1] for r in rings], x, y - 200)
    seg = b.vmath("SUBTRACT", p_out, p_in, x + 200, y - 100)
    f = b.math("DIVIDE", hh, b.vmath("LENGTH", seg, None, x + 200, y - 300), x + 400, y - 300)
    frac = index_switch(b, "FLOAT", i, [0.0, f, b.math("SUBTRACT", 1.0, f, x + 600, y - 400), 1.0], x + 800, y - 300)
    half = b.math("MULTIPLY", width, 0.5, x + 400, y - 500)
    yy = index_switch(b, "FLOAT", j, [b.math("MULTIPLY", half, -1.0, x + 600, y - 500),
                                      b.math("SUBTRACT", hh, half, x + 600, y - 650),
                                      b.math("SUBTRACT", half, hh, x + 600, y - 800), half], x + 800, y - 550)
    q = sep(b, vma(b, seg, combine(b, frac, frac, frac, x + 1000, y - 300), p_in, x + 1000, y - 100), x + 1200, y - 100)
    sp = b.node("GeometryNodeSetPosition", x + 1400, y)
    b.link(geo, sp.inputs["Geometry"])
    b.link(combine(b, q["X"], yy, q["Z"], x + 1200, y - 300), sp.inputs["Position"])
    return sp.outputs["Geometry"]


def build_tab(b, d, bottom_z, dome_z, tilt, reach, table_z, crown, crown_z0, set_on, cover, tab_w, er, ox, oy):
    """Крапан-лапка: прямоугольная пластина ø (по нормали) x Tab Width (по касательной), в системе места
    крапана (начало — ось крапана на рундисте, X наружу, Z вверх). Наклон Tilt — сдвиг наружу на z tan T
    (верх остаётся горизонтальным). Не Set — прямо до площадки + Above Table, плоский верх. Set — изгиб на
    рундисте: ствол до пересечения с бруском на короне, брусок по линии короны когтя ((0, z0) — (c, h),
    утоплен на CLAW_SINK ø), до Set Cover %, торец поперёк короны. Решётка 4 x 4 x (4 | 7) с опорными
    петлями на EDGE_HOLD * Edge Round от рёбер (не больше 0.4 ø и 0.4 Tab Width)."""
    b.section("Tab")
    cnt = [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    def ma(a, k, c):
        return madd(b, a, k, c, *at())

    def pt(x, z):
        return combine(b, x, 0.0, z, *at())

    hh = m("MINIMUM", m("MAXIMUM", m("MULTIPLY", er, EDGE_HOLD), 0.01), m("MULTIPLY", m("MINIMUM", d, tab_w), 0.4))
    tt = m("TANGENT", tilt)
    half = m("MULTIPLY", d, 0.5)
    neg_half = m("MULTIPLY", half, -1.0)

    def stem(x0, z):
        return pt(ma(z, tt, x0), z)

    def flat(z):
        return (stem(neg_half, z), stem(half, z))
    off = [flat(bottom_z), flat(m("ADD", bottom_z, hh)), flat(m("SUBTRACT", dome_z, hh)), flat(dome_z)]

    # Set: линия короны x = -reach - t c + s Nx, z = z0 + t h' + s Nz (x наружу), h' = h - z0
    c = crown
    hp = m("SUBTRACT", table_z, crown_z0)
    ln = m("SQRT", m("ADD", m("MULTIPLY", c, c), m("MULTIPLY", hp, hp)))
    nx, nz = m("DIVIDE", hp, ln), m("DIVIDE", c, ln)
    ux, uz = m("DIVIDE", m("MULTIPLY", c, -1.0), ln), m("DIVIDE", hp, ln)
    sink = m("MULTIPLY", d, CLAW_SINK)
    s_in, s_out = m("MULTIPLY", sink, -1.0), m("SUBTRACT", d, sink)

    def on_line(t, s_):
        return (m("ADD", m("SUBTRACT", m("MULTIPLY", reach, -1.0), m("MULTIPLY", t, c)), m("MULTIPLY", s_, nx)),
                m("ADD", m("ADD", crown_z0, m("MULTIPLY", t, hp)), m("MULTIPLY", s_, nz)))

    def corner(x0, s_):
        """пересечение грани ствола x = x0 + z tan T с линией бруска s_"""
        num = m("ADD", m("ADD", m("ADD", x0, reach), m("MULTIPLY", crown_z0, tt)),
                m("MULTIPLY", s_, m("SUBTRACT", m("MULTIPLY", nz, tt), nx)))
        return on_line(m("DIVIDE", m("MULTIPLY", num, -1.0), m("ADD", c, m("MULTIPLY", hp, tt))), s_)
    ci, co = corner(neg_half, s_in), corner(half, s_out)
    sl = m("SQRT", m("ADD", 1.0, m("MULTIPLY", tt, tt)))
    sx, sz = m("DIVIDE", tt, sl), m("DIVIDE", 1.0, sl)              # вдоль ствола

    def shift(p_, dx, dz, k):
        return pt(ma(dx, k, p_[0]), ma(dz, k, p_[1]))
    cov = m("DIVIDE", cover, 100.0)
    ei, eo = on_line(cov, s_in), on_line(cov, s_out)
    neg_hh = m("MULTIPLY", hh, -1.0)
    bent = [flat(bottom_z), flat(m("ADD", bottom_z, hh)),
            (shift(ci, sx, sz, neg_hh), shift(co, sx, sz, neg_hh)), (pt(*ci), pt(*co)),
            (shift(ci, ux, uz, hh), shift(co, ux, uz, hh)), (shift(ei, ux, uz, neg_hh), shift(eo, ux, uz, neg_hh)),
            (pt(*ei), pt(*eo))]
    g4, ids4 = lattice(b, 4, 4, 4, ox - 600, oy)
    g7, ids7 = lattice(b, 4, 4, 7, ox - 600, oy - 800)
    straight = lattice_rings(b, g4, ids4, off, tab_w, hh, ox + 2600, oy)
    folded = lattice_rings(b, g7, ids7, bent, tab_w, hh, ox + 2600, oy - 800)
    return hold_crease(b, b.switch("GEOMETRY", set_on, straight, folded, ox + 4200, oy), er, ox + 4400, oy)


def build_v(b, sites, loop, sharp, v_on, path, d_inter, vt, vl, bottom_z, dome_z, tilt, table_z, set_on, cover,
            height, er, foot, ox, oy):
    """V-крапан на острых вершинах петли (места, севшие на острую вершину; V at Corners). Два крыла вдоль
    сторон от угла (по касательным к соседним точкам петли), стенка V Thickness: Intersection % внутри
    рундиста, остальное снаружи, наружные грани параллельны сторонам, митра на острие; крыло кончается на
    V Length от угла вдоль стороны. Низ — у низа крапанов, верх плоский на площадке + Above Table; Tilt —
    сдвиг наружу по биссектрисе на z tan T. Set: выше рундиста наклон внутрь по биссектрисе так, что
    внутреннее ребро верха доходит до Set Cover % пути по короне от этого угла (свой путь места), верх на
    Set Height % площадки. Решётка 4 (поперёк) x 7 (вдоль) x (4 | 7) (по высоте) с опорными петлями на
    EDGE_HOLD * Edge Round. foot (Foot Offset, мм) — сдвиг ноги по биссектрисе: 0 на рундисте и выше, полный у
    стопы; при foot <> 0 без Set — тоже 7 уровней: петли у рундиста держат перегиб.
    -> (меш V, точки мест с атрибутами _v_*)."""
    b.section("V Prong")
    cnt = [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    def vm(op, a, c=None):
        return b.vmath(op, a, c, *at())

    def attr_(name, dtype="FLOAT_VECTOR"):
        return attr(b, name, dtype, *at())

    # острые вершины петли: касательные к соседним точкам
    pos = b.node("GeometryNodeInputPosition", *at()).outputs[0]
    nxt = b.node("GeometryNodeOffsetPointInCurve", *at())
    nxt.inputs["Offset"].default_value = 1
    prv = b.node("GeometryNodeOffsetPointInCurve", *at())
    prv.inputs["Offset"].default_value = -1
    t_out = vm("NORMALIZE", vm("SUBTRACT", b.at_index(pos, nxt.outputs["Point Index"], "FLOAT_VECTOR", *at()), pos))
    t_in = vm("NORMALIZE", vm("SUBTRACT", b.at_index(pos, prv.outputs["Point Index"], "FLOAT_VECTOR", *at()), pos))
    marked = store(b, store(b, loop, "_vt_in", "FLOAT_VECTOR", "POINT", t_in, *at()), "_vt_out", "FLOAT_VECTOR", "POINT",
                   t_out, *at())
    cpts = b.node("GeometryNodeCurveToPoints", *at(), mode="EVALUATED")
    b.link(marked, cpts.inputs["Curve"])
    corners = b.node("GeometryNodeDeleteGeometry", *at(), domain="POINT")
    b.link(cpts.outputs["Points"], corners.inputs["Geometry"])
    b.link(b.boolean("NOT", sharp, None, *at()), corners.inputs["Selection"])
    corners = corners.outputs["Geometry"]
    near = b.node("GeometryNodeSampleNearest", *at(), domain="POINT")
    b.link(corners, near.inputs["Geometry"])
    b.link(pos, near.inputs["Sample Position"])

    def from_corner(field):
        n = b.node("GeometryNodeSampleIndex", *at(), data_type="FLOAT_VECTOR", domain="POINT")
        b.link(corners, n.inputs["Geometry"])
        b.link(field, b.enabled(n, "Value"))
        b.link(near.outputs["Index"], n.inputs["Index"])
        return b.enabled_out(n, "Value")
    on_corner = b.cmp("LESS_THAN", vm("DISTANCE", from_corner(pos), pos), 1e-3, *at())
    is_v = b.boolean("AND", v_on, on_corner, *at())
    sites = store(b, sites, "_v_on", "BOOLEAN", "POINT", is_v, *at())
    sites = store(b, sites, "_v_c", "FLOAT_VECTOR", "POINT", pos, *at())
    sites = store(b, sites, "_v_t1", "FLOAT_VECTOR", "POINT", from_corner(attr_("_vt_in")), *at())
    sites = store(b, sites, "_v_t2", "FLOAT_VECTOR", "POINT", from_corner(attr_("_vt_out")), *at())
    sites = store(b, sites, "_v_path", "FLOAT", "POINT", path, *at())

    # решётки: прямой V — 4 уровня по высоте, Set или Foot Offset — 7 (опорные петли у изгиба на рундисте)
    bent = b.boolean("OR", set_on, b.cmp("GREATER_THAN", m("ABSOLUTE", foot), 1e-5, *at()), *at())
    hh = m("MINIMUM", m("MAXIMUM", m("MULTIPLY", er, EDGE_HOLD), 0.01), m("MULTIPLY", m("MINIMUM", vt, vl), 0.4))
    g4, ids4 = lattice(b, 4, 7, 4, *at())
    g7, ids7 = lattice(b, 4, 7, 7, *at())
    z_s = m("MULTIPLY", table_z, m("DIVIDE", height, 100.0))
    neg_hh = m("MULTIPLY", hh, -1.0)

    def place(geo, ids, levels):
        # номера решётки — до инстансов (после Realize положение уже сдвинуто в угол)
        for name, f in zip(("_vli", "_vlk", "_vlj"), ids):
            geo = store(b, geo, name, "FLOAT", "POINT", f, *at())
        i, k, j = (attr_(name, "FLOAT") for name in ("_vli", "_vlk", "_vlj"))
        iop = b.node("GeometryNodeInstanceOnPoints", *at())
        b.link(sites, iop.inputs["Points"])
        b.link(geo, iop.inputs["Instance"])
        b.link(attr(b, "_v_on", "BOOLEAN", *at()), iop.inputs["Selection"])
        real = b.node("GeometryNodeRealizeInstances", *at())
        b.link(iop.outputs["Instances"], real.inputs["Geometry"])
        c, t1, t2, pth = attr_("_v_c"), attr_("_v_t1"), attr_("_v_t2"), attr_("_v_path", "FLOAT")
        bis = vm("SCALE", vm("NORMALIZE", vm("ADD", t1, t2)), -1.0)
        dot = vm("DOT_PRODUCT", t1, t2)
        sinh = m("SQRT", m("MAXIMUM", m("MULTIPLY", m("SUBTRACT", 1.0, dot), 0.5), 1e-8))
        coth = m("DIVIDE", m("SQRT", m("MAXIMUM", m("MULTIPLY", m("ADD", 1.0, dot), 0.5), 0.0)), sinh)
        s1, s2 = sep(b, t1, *at()), sep(b, t2, *at())
        n1 = combine(b, m("MULTIPLY", s1["Y"], -1.0), s1["X"], 0.0, *at())      # наружу у стороны назад
        n2 = combine(b, s2["Y"], m("MULTIPLY", s2["X"], -1.0), 0.0, *at())      # наружу у стороны вперёд
        u_in = m("MULTIPLY", vt, m("MULTIPLY", d_inter, -1.0))
        u_out = m("ADD", vt, u_in)
        u = index_switch(b, "FLOAT", i, [u_in, m("ADD", u_in, hh), m("SUBTRACT", u_out, hh), u_out], *at())
        s_m = m("MULTIPLY", m("MULTIPLY", u, coth), -1.0)                      # станция митры у этой грани
        s_k = index_switch(b, "FLOAT", k, [vl, m("SUBTRACT", vl, hh), m("ADD", s_m, hh), 0.0, m("ADD", s_m, hh),
                                           m("SUBTRACT", vl, hh), vl], *at())
        t_k = index_switch(b, "VECTOR", k, [t1, t1, t1, t1, t2, t2, t2], *at())
        n_k = index_switch(b, "VECTOR", k, [n1, n1, n1, n1, n2, n2, n2], *at())
        wing = vm("ADD", vma(b, t_k, combine(b, s_k, s_k, s_k, *at()), c, *at()), vm("SCALE", n_k, u))
        mitre = vma(b, bis, combine(b, *([m("DIVIDE", u, sinh)] * 2), 0.0, *at()), c, *at())
        plan = b.switch("VECTOR", icmp(b, "EQUAL", k, 3, *at()), wing, mitre, *at())
        z = index_switch(b, "FLOAT", j, levels, *at())
        # сдвиг по биссектрисе: наружу z tan T, при Set выше рундиста — внутрь до cov пути у верха
        cov = m("DIVIDE", cover, 100.0)
        lam_top = m("MAXIMUM", m("ADD", m("SUBTRACT", m("MULTIPLY", cov, pth), m("DIVIDE", m("MULTIPLY", vt, d_inter),
                                                                                         sinh)),
                                     m("MULTIPLY", z_s, m("TANGENT", tilt))), 0.0)
        lam = b.switch("FLOAT", set_on, 0.0, m("MULTIPLY", m("DIVIDE", m("MAXIMUM", z, 0.0), z_s), lam_top), *at())
        share = b.node("ShaderNodeClamp", *at())                               # Foot Offset: 0 на рундисте, 1 у стопы
        b.link(m("DIVIDE", z, m("MINIMUM", bottom_z, -1e-4)), share.inputs["Value"])
        off = m("ADD", m("SUBTRACT", m("MULTIPLY", z, m("TANGENT", tilt)), lam),
                m("MULTIPLY", share.outputs["Result"], foot))
        p_ = vm("ADD", vma(b, bis, combine(b, off, off, 0.0, *at()), plan, *at()), combine(b, 0.0, 0.0, z, *at()))
        sp = b.node("GeometryNodeSetPosition", *at())
        b.link(real.outputs["Geometry"], sp.inputs["Geometry"])
        b.link(p_, sp.inputs["Position"])
        return sp.outputs["Geometry"]
    straight = place(g4, ids4, [bottom_z, m("ADD", bottom_z, hh), m("SUBTRACT", dome_z, hh), dome_z])
    top = b.switch("FLOAT", set_on, dome_z, z_s, *at())
    leaning = place(g7, ids7, [bottom_z, m("ADD", bottom_z, hh), neg_hh, 0.0, hh, m("SUBTRACT", top, hh), top])
    vmesh = hold_crease(b, b.switch("GEOMETRY", bent, straight, leaning, *at()), er, *at())
    return vmesh, sites


def build_prongs():
    _pr, rc, _gc = mods()
    kept, had_tip = menu_values(bpy.data.node_groups.get(PRONGS), "Tip")
    kept_lay, had_lay = menu_values(bpy.data.node_groups.get(PRONGS), "Layout")
    for cut in SITE_SETS:                       # контуры этого файла (и их копии .001) без наборов мест — дополнить
        for outline in [o for o in bpy.data.objects
                        if o.type == "MESH" and o.name.split(".")[0] == "Outline %s" % cut.title()]:
            site_sets(outline, cut)
    ng, b, gi = begin(PRONGS)
    move_first(ng, "Tip")
    src, use_obj = stone_source(b, gi, -200, 2400)
    v = read_stone(b, src, 200, 2400)
    is_em = icmp(b, "EQUAL", v["gem_cut"], 1, 1400, 2600)
    d = gi("Prongs", "ø")
    tilt = v["set_tilt"]

    # Layout: By Cut — места огранки; By Count — Count мест поровну по контуру у любой огранки (count_sites)
    by_count = icmp(b, "EQUAL", menu_switch(b, gi("Prongs", "Layout"), LAYOUTS, 1100, 3000), 1, 1300, 3000)

    # огранка по контуру: крапан на каждом месте контура (вершина без рёбер), ось на site + n * reach,
    # n — наружная нормаль предела петли в ближайшей точке (как My_Gem_Cast); Count выбирает набор мест
    # (site_pick: у контура с наборами, сейчас — маркиз 2 / 4 / 6), у остальных контуров не действует; ° Z — нет
    base, has_o = outline_mesh(b, src, v["gem_size"], v["gem_length"], 600, -3000)
    # изумруд без контура: By Count — по восьмиугольнику рундиста (дальше — как огранка с контуром)
    b.section("Emerald Loop")
    em_loop = b.boolean("AND", by_count, b.boolean("AND", is_em, b.boolean("NOT", has_o, None, 600, -5200), 800, -5200),
                        1000, -5200)
    ring8 = b.node("GeometryNodeMeshCircle", 600, -5400, fill_type="NONE")
    ring8.inputs["Vertices"].default_value = 8
    oct_ = b.node("GeometryNodeSetPosition", 1000, -5400)
    b.link(ring8.outputs["Mesh"], oct_.inputs["Geometry"])
    b.link(octagon_pos(b, v, 0, -5700), oct_.inputs["Position"])
    base = b.switch("GEOMETRY", em_loop, base, store(b, oct_.outputs["Geometry"], "corner", "FLOAT", "POINT", 1.0, 1200, -5400),
                    1400, -5200)
    has_o = b.boolean("OR", has_o, em_loop, 1400, -5000)
    fr = outline_loop(b, base, 1800, -3000)
    b.section("Outline Sites")
    x0, y0 = 5600, -3000
    pos = b.node("GeometryNodeInputPosition", x0, y0 - 800).outputs[0]
    lone = site_pick(b, base, gi("Prongs", "Count"), x0 - 1000, y0 + 800)
    sites = b.node("GeometryNodeMeshToPoints", x0 + 400, y0, mode="VERTICES")
    b.link(base, sites.inputs["Mesh"])
    b.link(lone, sites.inputs["Selection"])
    limit = fr["limit"]
    near = b.node("GeometryNodeSampleNearest", x0 + 400, y0 - 400, domain="POINT")
    b.link(limit.outputs["Points"], near.inputs["Geometry"])
    b.link(pos, near.inputs["Sample Position"])
    tangent = b.node("GeometryNodeSampleIndex", x0 + 600, y0 - 400, data_type="FLOAT_VECTOR", domain="POINT")
    b.link(limit.outputs["Points"], tangent.inputs["Geometry"])
    b.link(limit.outputs["Tangent"], b.enabled(tangent, "Value"))
    b.link(near.outputs["Index"], tangent.inputs["Index"])
    normal = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", b.enabled_out(tangent, "Value"), (0.0, 0.0, 1.0),
                                          x0 + 800, y0 - 400), None, x0 + 1000, y0 - 400)
    # место — его проекция: ближайшая точка предела петли (точка, поставленная примерно, садится на рундист)
    snap = b.node("GeometryNodeSampleIndex", x0 + 600, y0 - 600, data_type="FLOAT_VECTOR", domain="POINT")
    b.link(limit.outputs["Points"], snap.inputs["Geometry"])
    b.link(b.node("GeometryNodeInputPosition", x0 + 400, y0 - 700).outputs[0], b.enabled(snap, "Value"))
    b.link(near.outputs["Index"], snap.inputs["Index"])
    # Aim Center: направление крапана — от нормали контура (0 %) к направлению от центра камня (100 %);
    # у груши коготь на боку головки по нормали смотрит поперёк камня, а ювелир загибает его к центру
    aim = b.math("DIVIDE", gi("Prongs", "Aim Center"), 100.0, x0 + 600, y0 - 1000)
    radial = b.vmath("NORMALIZE", b.vmath("MULTIPLY", b.enabled_out(snap, "Value"), (1.0, 1.0, 0.0), x0 + 800, y0 - 800),
                     None, x0 + 1000, y0 - 800)
    normal = b.vmath("NORMALIZE", b.vmath("ADD", b.vmath("SCALE", normal, b.math("SUBTRACT", 1.0, aim, x0 + 800, y0 - 1000),
                                                        x0 + 1000, y0 - 1000),
                                          b.vmath("SCALE", radial, aim, x0 + 1000, y0 - 1150), x0 + 1200, y0 - 1000),
                     None, x0 + 1400, y0 - 1000)
    counted = count_sites(b, limit.outputs["Points"], gi("Prongs", "Count"), gi("Prongs", "° Z"), v["gem_size"], x0 - 3000, y0 - 6000)
    b.section("Outline Sites")
    o_cap = b.capture(b.switch("GEOMETRY", by_count, sites.outputs["Points"], counted, x0 + 1000, y0 + 200), {"N": ("VECTOR", normal)}, x0 + 1200, y0)
    on_limit = b.node("GeometryNodeSetPosition", x0 + 1400, y0 + 200)
    b.link(o_cap.outputs["Geometry"], on_limit.inputs["Geometry"])
    b.link(b.enabled_out(snap, "Value"), on_limit.inputs["Position"])
    o_sites = on_limit.outputs["Geometry"]
    # путь по короне на контуре: для каждого места — по горизонтали от места внутрь (-n) до края площадки
    # настоящего камня (луч по призме из вершин площадки), один на все крапана — минимум по местам.
    # gem_crown (W (0.5 - max |x| площадки)) у мест на диагоналях и углах неверен (Cushion: заход 0.09 при 0.40)
    b.section("Outline Crown")
    xc, yc = x0, y0 - 1400
    stone = stone_mesh(b, src, v["gem_size"], v["gem_length"], stone_sz(b, v, xc - 1800, yc - 600), xc - 1200, yc)
    sbb = b.node("GeometryNodeBoundBox", xc, yc)
    b.link(stone, sbb.inputs["Geometry"])
    on_table = b.cmp("GREATER_THAN", sep(b, b.node("GeometryNodeInputPosition", xc, yc - 300).outputs[0], xc + 200,
                                         yc - 300)["Z"],
                     b.math("MULTIPLY", sep(b, sbb.outputs["Max"], xc + 200, yc - 150)["Z"], 0.999, xc + 400, yc - 150),
                     xc + 600, yc - 300)
    table = b.node("GeometryNodeMeshToPoints", xc + 400, yc, mode="VERTICES")
    b.link(stone, table.inputs["Mesh"])
    b.link(on_table, table.inputs["Selection"])
    prism = b.node("GeometryNodeConvexHull", xc + 1000, yc)
    b.link(join(b, [transform(b, table.outputs["Points"], xc + 600, yc, translation=(0.0, 0.0, -50.0)),
                    transform(b, table.outputs["Points"], xc + 600, yc - 150, translation=(0.0, 0.0, 50.0))],
                xc + 800, yc), prism.inputs["Geometry"])
    ray = b.node("GeometryNodeRaycast", xc + 1200, yc - 300)
    b.link(prism.outputs["Convex Hull"], ray.inputs["Target Geometry"])
    b.link(pos, ray.inputs["Source Position"])
    b.link(b.vmath("SCALE", o_cap.outputs["N"], -1.0, xc + 1000, yc - 450), ray.inputs["Ray Direction"])
    crown_o = stat(b, o_sites, ray.outputs["Hit Distance"], ray.outputs["Is Hit"], "POINT", "Min", xc + 1400, yc - 300)
    # начало короны когтя — верх рундиста у места с кратчайшим путём: луч сверху чуть внутри от места
    # (у Cushion, Octagon, Flanders корона у рундиста на 0.2-0.5 мм выше хорды из плоскости рундиста —
    # коготь на хорде уходил в камень и срезался посадкой)
    down = b.node("GeometryNodeRaycast", xc + 1200, yc - 700)
    b.link(stone, down.inputs["Target Geometry"])
    b.link(vma(b, o_cap.outputs["N"], (-0.01, -0.01, 0.0), b.vmath("ADD", pos, (0.0, 0.0, 50.0), xc + 800, yc - 850),
               xc + 1000, yc - 700), down.inputs["Source Position"])
    down.inputs["Ray Direction"].default_value = (0.0, 0.0, -1.0)
    shortest = b.cmp("LESS_EQUAL", ray.outputs["Hit Distance"], b.math("ADD", crown_o, 1e-5, xc + 1200, yc - 1000),
                     xc + 1400, yc - 1000)
    z0_o = stat(b, o_sites, sep(b, down.outputs["Hit Position"], xc + 1400, yc - 850)["Z"], shortest, "POINT", "Max",
                xc + 1600, yc - 850)
    b.frame = None
    crown = b.switch("FLOAT", has_o, v["gem_crown"], crown_o, 1300, 1700)
    # без контура корона когтя начинается от плоскости рундиста, с Girdle — выше на прибавку толщины
    crown_z0 = b.switch("FLOAT", has_o, v["gem_lift"], z0_o, 1300, 1850)

    b.section("Heights")
    flat_z = b.math("SUBTRACT", v["gem_culet"], v["set_below"], 1400, 1400)
    # низ крапана плоский, вровень с низом каста (flat_z): клетка строится ниже на ø tan |T| (наклонённое
    # основание целиком под плоскостью), после Subdivision всё, что ниже flat_z, поднимается на неё
    bottom_z = b.math("SUBTRACT", flat_z, b.math("MULTIPLY", d, b.math("TANGENT", b.math("ABSOLUTE", tilt, None, 1000, 1550),
                                                                       None, 1200, 1550), 1400, 1550), 1600, 1400)
    dome_z = b.math("ADD", v["gem_table"], gi("Prongs", "Above Table"), 1400, 1250)
    cos_t = b.math("COSINE", tilt, None, 1400, 1100)
    cage = rc.build_prong_cage(b, d, bottom_z, dome_z, tilt, cos_t, gi("Prongs", "Intersection"), v["gem_table"],
                               crown, (v["set_on"], gi("Prongs", "Set Cover"), gi("Prongs", "Set Height")),
                               0, 3200)
    claw = build_claw_cage(b, d, bottom_z, dome_z, tilt, gi("Prongs", "Intersection"), v["gem_table"], crown,
                           v["set_on"], gi("Prongs", "Set Cover"), gi("Prongs", "Set Height"),
                           gi("Prongs", "Claw Length"), gi("Prongs", "Claw Tip"), gi("Prongs", "Claw Bow"),
                           gi("Prongs", "Claw Swell"), 600, 6400, crown_z0)
    b.frame = None
    tip = menu_switch(b, gi(None, "Tip"), TIPS, 1100, 700)
    is_claw = icmp(b, "EQUAL", tip, 1, 1300, 700)
    is_tab = icmp(b, "EQUAL", tip, 2, 1300, 850)
    cage = b.switch("GEOMETRY", is_claw, cage, claw, 1300, 400)
    # низ на bottom_z, наклон Tilt вокруг Y (ось через начало координат на z = 0)
    b.section("Prong Sites")
    pc = transform(b, cage, 1500, 400, translation=combine(b, 0.0, 0.0, b.math("DIVIDE", bottom_z, cos_t, 1500, 250),
                                                           1500, 100))
    pc = transform(b, pc, 1700, 400, rotation=axis_angle(b, (0.0, 1.0, 0.0), tilt, 1700, 100))
    keep = b.math("SUBTRACT", 0.5, b.math("DIVIDE", gi("Prongs", "Intersection"), 100.0, 1500, -200), 1700, -200)
    reach = b.math("MULTIPLY", d, keep, 1900, -200)
    tab = build_tab(b, d, bottom_z, dome_z, tilt, reach, v["gem_table"], crown, crown_z0, v["set_on"],
                    gi("Prongs", "Set Cover"), gi("Prongs", "Tab Width"), v["set_round"], 600, 9000)
    b.frame = None
    pc = b.switch("GEOMETRY", is_tab, pc, tab, 1900, 400)
    # Foot Offset: нога крапана к центру камня (-) / наружу (+) — сдвиг по оси X крапана, 0 на плоскости рундиста,
    # полный у стопы (z = низ крапана), между ними линейно; верх крапана не двигается (стопа сходится с кастом)
    b.section("Foot Offset")
    fp = sep(b, b.node("GeometryNodeInputPosition", 1900, -2200).outputs[0], 2100, -2200)
    share = b.node("ShaderNodeClamp", 2500, -2200)
    b.link(b.math("DIVIDE", fp["Z"], b.math("MINIMUM", bottom_z, -1e-4, 2100, -2400), 2300, -2350), share.inputs["Value"])
    foot = b.node("GeometryNodeSetPosition", 2900, -2000)
    b.link(pc, foot.inputs["Geometry"])
    b.link(combine(b, b.math("MULTIPLY", share.outputs["Result"], gi("Prongs", "Foot Offset"), 2700, -2200), 0.0, 0.0,
                   2700, -2400), foot.inputs["Offset"])
    pc = foot.outputs["Geometry"]
    b.frame = None
    # Round: Count точек на окружности W/2 + reach, поворот ° Z
    circle = b.node("GeometryNodeMeshCircle", 2100, 100, fill_type="NONE")
    b.link(gi("Prongs", "Count"), circle.inputs["Vertices"])
    b.link(b.math("ADD", v["gem_r"], reach, 2100, -100), circle.inputs["Radius"])
    round_pts = transform(b, circle.outputs["Mesh"], 2300, 100,
                          rotation=axis_angle(b, (0.0, 0.0, 1.0), gi("Prongs", "° Z"), 2300, -100))
    # Emerald: середины срезов углов + n * reach; n = S (cy, cx) / |(cx, cy)|, S — знаки четверти
    idx = b.node("GeometryNodeInputIndex", 2100, -400).outputs[0]
    quad = index_switch(b, "VECTOR", idx, [(1.0, 1.0, 0.0), (-1.0, 1.0, 0.0), (-1.0, -1.0, 0.0), (1.0, -1.0, 0.0)],
                        2300, -400)
    cx, cy = v["gem_cx"], v["gem_cy"]
    hyp = b.vmath("LENGTH", combine(b, cx, cy, 0.0, 2100, -700), None, 2300, -700)
    n_em = b.vmath("MULTIPLY", quad, combine(b, b.math("DIVIDE", cy, hyp, 2300, -850),
                                             b.math("DIVIDE", cx, hyp, 2300, -1000), 0.0, 2500, -850), 2700, -700)
    mid = b.vmath("MULTIPLY", quad, combine(b, madd(b, cx, -0.5, b.math("MULTIPLY", v["gem_size"], 0.5, 2300, -1150),
                                                    2500, -1150),
                                            madd(b, cy, -0.5, b.math("MULTIPLY", v["gem_length"], 0.5, 2300, -1300),
                                                 2500, -1300), 0.0, 2700, -1150), 2900, -1000)
    em = b.node("GeometryNodePoints", 3100, -400)
    em.inputs["Count"].default_value = 4
    b.link(vma(b, n_em, combine(b, reach, reach, 0.0, 2900, -1300), mid, 3100, -1000), em.inputs["Position"])
    pts = b.switch("GEOMETRY", is_em, round_pts, em.outputs["Points"], 3300, 100)
    # ось X крапана — наружу (поворот только вокруг Z)
    pos = b.node("GeometryNodeInputPosition", 3100, -1400).outputs[0]
    n = b.switch("VECTOR", is_em, b.vmath("NORMALIZE", pos, None, 3300, -1400), n_em, 3500, -1400)
    # размеры V — только при V at Corners (иначе Blender прячет их из панели)
    v_on = gi("Prongs", "V at Corners")
    v_thick = b.switch("FLOAT", v_on, 0.5, gi("Prongs", "V Thickness"), 3700, -5400)
    v_len = b.switch("FLOAT", v_on, 1.0, gi("Prongs", "V Length"), 3700, -5550)
    # рамка V Prong — по ней gn_prong_overrides.py отличает входы V-крапана от входов отдельных крапанов
    b.section("V Prong")
    v_height = b.switch("FLOAT", v_on, 80.0, gi("Prongs", "Set Height"), 3700, -5850)
    b.frame = None
    # луч от угла может пройти мимо площадки (багет: нормаль — по одной из сторон) — тогда кратчайший путь
    v_path = b.switch("FLOAT", ray.outputs["Is Hit"], crown_o, ray.outputs["Hit Distance"], 3700, -5700)
    vmesh, o_sites_v = build_v(b, o_sites, fr["loop"], fr["sharp"], v_on, v_path, b.math("DIVIDE", gi("Prongs", "Intersection"), 100.0,
                                                                   3800, -5200),
                               v_thick, v_len, bottom_z, dome_z, tilt,
                               v["gem_table"], v["set_on"], gi("Prongs", "Set Cover"),
                               v_height, v["set_round"], gi("Prongs", "Foot Offset"), 600, -12000)
    vmesh = gate(b, has_o, vmesh, 4100, -1800)
    b.section("Outline Sites")
    x0, y0 = 5600, -3000
    at_axis = b.node("GeometryNodeSetPosition", x0 + 1400, y0)
    b.link(o_sites_v, at_axis.inputs["Geometry"])
    b.link(vma(b, o_cap.outputs["N"], combine(b, reach, reach, 0.0, x0 + 1200, y0 - 600), pos, x0 + 1400, y0 - 400),
           at_axis.inputs["Position"])
    b.frame = None
    pts = b.switch("GEOMETRY", has_o, pts, at_axis.outputs["Geometry"], 3500, 100)
    n = b.switch("VECTOR", has_o, n, o_cap.outputs["N"], 3600, -1400)
    face_out = b.node("FunctionNodeAlignRotationToVector", 3700, -1400, axis="X", pivot_axis="Z")
    b.link(n, face_out.inputs["Vector"])
    iop = b.node("GeometryNodeInstanceOnPoints", 3700, 400)
    b.link(pts, iop.inputs["Points"])
    b.link(pc, iop.inputs["Instance"])
    b.link(face_out.outputs["Rotation"], iop.inputs["Rotation"])
    # места с V — без обычного крапана
    b.link(b.boolean("NOT", attr(b, "_v_on", "BOOLEAN", 3500, 600), None, 3700, 600), iop.inputs["Selection"])
    real = b.node("GeometryNodeRealizeInstances", 3900, 400)
    b.link(iop.outputs["Instances"], real.inputs["Geometry"])
    clean = b.node("GeometryNodeRemoveAttribute", 4000, 300)
    clean.inputs["Pattern Mode"].default_value = "Wildcard"
    clean.inputs["Name"].default_value = "_v*"
    b.link(join(b, [real.outputs["Geometry"], vmesh], 3950, 300), clean.inputs["Geometry"])
    prongs = clean.outputs["Geometry"]
    # места крапанов для My_Stone_Cast (корона): Count и ° Z — на инстансе камня в потоке (как set_seated;
    # Store на домене INSTANCE ссылку на объект камня не ломает); Emerald и контур — места по своим правилам
    marked = b.g("Geometry")
    is_gem = b.cmp("GREATER_THAN", attr(b, "gem_r", "FLOAT", 3900, 1100), 0.0, 4100, 1100)
    for k_, (name, dtype, value) in enumerate((("set_count", "INT", gi("Prongs", "Count")),
                                               ("set_rotz", "FLOAT", gi("Prongs", "° Z")),
                                               ("set_even", "BOOLEAN", by_count))):
        mk = b.node("GeometryNodeStoreNamedAttribute", 4100 + 200 * k_, 900, data_type=dtype, domain="INSTANCE")
        mk.inputs["Name"].default_value = name
        b.link(marked, mk.inputs["Geometry"])
        b.link(is_gem, mk.inputs["Selection"])
        b.link(value, mk.inputs["Value"])
        marked = mk.outputs["Geometry"]

    # --- Subdivision: 0 — голая клетка с crease_edge ---
    b.section("Subdivision")
    has_sd = icmp(b, "GREATER_THAN", v["set_subdiv"], 0, 4100, 700)
    prongs = b.switch("GEOMETRY", has_sd, prongs, subd(b, prongs, v["set_subdiv"], 4300, 400), 4500, 400)
    b.section("Flat Foot")
    foot = b.node("GeometryNodeSetPosition", 4700, 400)
    b.link(prongs, foot.inputs["Geometry"])
    fp = sep(b, b.node("GeometryNodeInputPosition", 4300, 100).outputs[0], 4500, 100)
    b.link(combine(b, fp["X"], fp["Y"], b.math("MAXIMUM", fp["Z"], flat_z, 4500, -100), 4700, 100),
           foot.inputs["Position"])
    prongs = foot.outputs["Geometry"]
    b.frame = None
    finish(b, ng, finish_metal(b, gi, "Prongs", v, use_obj, prongs, 4800, stream=marked), 6500)
    restore_menu(ng, "Tip", TIPS, kept, had_tip)
    restore_menu(ng, "Layout", LAYOUTS, kept_lay, had_lay)
    return ng


# --- My_Stone_Cast -----------------------------------------------------------------------------

# Emerald: вершина k восьмиугольника рундиста (против часовой) = K1 (W/2, L/2) - K2 (cx, cy)
OCT_K1 = [(1, 1), (1, 1), (-1, 1), (-1, 1), (-1, -1), (-1, -1), (1, -1), (1, -1)]
OCT_K2 = [(0, 1), (1, 0), (-1, 0), (0, 1), (0, -1), (-1, 0), (1, 0), (0, -1)]


def octagon_pos(b, v, x, y):
    """Вершины восьмиугольника рундиста изумруда, мм (поле по номеру точки)"""
    k = b.node("GeometryNodeInputIndex", x, y).outputs[0]
    k1 = index_switch(b, "VECTOR", k, [(a, c, 0.0) for a, c in OCT_K1], x + 200, y)
    k2 = index_switch(b, "VECTOR", k, [(a, c, 0.0) for a, c in OCT_K2], x + 200, y - 300)
    half = combine(b, b.math("MULTIPLY", v["gem_size"], 0.5, x + 200, y - 600),
                   b.math("MULTIPLY", v["gem_length"], 0.5, x + 200, y - 760), 0.0, x + 400, y - 600)
    return b.vmath("SUBTRACT", b.vmath("MULTIPLY", k1, half, x + 600, y),
                   b.vmath("MULTIPLY", k2, combine(b, v["gem_cx"], v["gem_cy"], 0.0, x + 400, y - 900), x + 600, y - 300),
                   x + 800, y)


def build_cast():
    _pr, rc, gc = mods()
    kept, had_type = menu_values(bpy.data.node_groups.get(CAST), "Type")
    kept_rail, had_rail = menu_values(bpy.data.node_groups.get(CAST), "Rail Shape")
    ng, b, gi = begin(CAST)
    move_first(ng, "Type")
    src, use_obj = stone_source(b, gi, -200, 2400)
    v = read_stone(b, src, 200, 2400, ATTRS + [("set_count", "INT"), ("set_rotz", "FLOAT"), ("set_even", "BOOLEAN")])
    is_em = icmp(b, "EQUAL", v["gem_cut"], 1, 1400, 2600)
    cast_type = menu_switch(b, gi(None, "Type"), CAST_TYPES, 1200, 2900)
    is_bezel = icmp(b, "EQUAL", cast_type, 1, 1400, 2900)
    is_basket = icmp(b, "EQUAL", cast_type, 2, 1400, 3050)
    is_crown = icmp(b, "EQUAL", cast_type, 3, 1400, 3350)
    rail_round = b.switch("BOOLEAN", is_basket, False, icmp(b, "EQUAL", menu_switch(b, gi("Basket", "Rail Shape"), RAIL_SHAPES,
                                                                                    1200, 3200), 0, 1400, 3200), 1600, 3200)
    up = (0.0, 0.0, 1.0)

    # --- профиль: (d — отступ от контура, z) четырёх углов ---
    b.section("Profile")
    x0, y0 = 0, 0
    bottom_z = b.math("SUBTRACT", v["gem_culet"], v["set_below"], x0, y0)
    tan_t = b.math("TANGENT", v["set_tilt"], None, x0, y0 - 160)
    z_top = gi("Cast", "Z Offset")
    th = gi("Cast", "Cast Thickness")
    h_cast = b.math("MAXIMUM", b.math("SUBTRACT", z_top, bottom_z, x0 + 200, y0), rc.MIN_CAST, x0 + 400, y0)
    z_bot = b.math("SUBTRACT", z_top, h_cast, x0 + 600, y0)
    d_ot = gi("Cast", "XY Offset")
    d_ob = b.math("SUBTRACT", d_ot, b.math("MULTIPLY", h_cast, tan_t, x0 + 400, y0 - 160), x0 + 600, y0 - 160)
    d_it = b.math("SUBTRACT", d_ot, th, x0 + 600, y0 - 320)
    d_ib = b.math("SUBTRACT", d_ob, th, x0 + 600, y0 - 480)
    quad = b.node("GeometryNodeCurvePrimitiveQuadrilateral", x0 + 1000, y0, mode="POINTS")
    for i, (dd, zz) in enumerate(((d_ot, z_top), (d_ob, z_bot), (d_ib, z_bot), (d_it, z_top))):
        b.link(combine(b, dd, zz, 0.0, x0 + 800, y0 - 160 * i), quad.inputs["Point %d" % (i + 1)])

    # --- глухой каст: профиль 7 точек (d, z) ---
    # d_out(z) = Wall + z tan T, d_in(z) = d_out(z) - (Wall + Seat); верх — плоскость через (0, zt),
    # наружу вниз на BEZEL_BEVEL. Set: губа загнута на cov внутрь, наружная стенка над рундистом
    # наклонена на столько же (+ clr). Порядок точек — как у стенки: наружу вниз, внутрь вверх
    # (иначе грани вывернуты): 3, 2, 1, 7, 6, 5, 4 по нумерации описания.
    b.section("Bezel Profile")
    x0, y0 = 0, 1400
    wb, seat = gi("Bezel", "Wall"), gi("Bezel", "Seat")
    zt = b.math("MULTIPLY", v["gem_table"], b.math("DIVIDE", gi("Bezel", "Height"), 100.0, x0, y0), x0 + 200, y0)
    cov = b.math("MULTIPLY", v["gem_crown"], b.math("DIVIDE", gi("Bezel", "Bezel Cover"), 100.0, x0, y0 - 160),
                 x0 + 200, y0 - 160)
    clr = b.math("MULTIPLY", v["gem_size"], BEZEL_CLEAR, x0 + 200, y0 - 320)
    ws = b.math("ADD", wb, seat, x0 + 200, y0 - 480)
    tb = tan(BEZEL_BEVEL)

    def d_out(z, yy):
        return madd(b, z, tan_t, wb, x0 + 400, yy)

    def d_in(z, yy):
        return b.math("SUBTRACT", d_out(z, yy), ws, x0 + 600, yy)

    def top(d, yy):
        """z верхней плоскости над отступом d"""
        return madd(b, d, -tb, zt, x0 + 800, yy)

    o_zt = d_out(zt, y0 - 640)
    i_zt = d_in(zt, y0 - 800)
    d3s = b.math("SUBTRACT", o_zt, b.math("ADD", cov, clr, x0 + 600, y0 - 960), x0 + 800, y0 - 960)
    neg_cov = b.math("MULTIPLY", cov, -1.0, x0 + 400, y0 - 1120)
    set_on = v["set_on"]
    p3 = b.switch("VECTOR", set_on, combine(b, o_zt, top(o_zt, y0 - 640), 0.0, x0 + 1000, y0 - 640),
                  combine(b, d3s, madd(b, b.math("ADD", d3s, cov, x0 + 800, y0 - 1120), -tb, zt, x0 + 1000, y0 - 1120),
                          0.0, x0 + 1200, y0 - 1120), x0 + 1400, y0 - 640)
    p2 = combine(b, wb, 0.0, 0.0, x0 + 1200, y0)
    p1 = combine(b, d_out(bottom_z, y0 - 1280), bottom_z, 0.0, x0 + 1200, y0 - 1280)
    p7 = combine(b, d_in(bottom_z, y0 - 1440), bottom_z, 0.0, x0 + 1200, y0 - 1440)
    p6 = combine(b, b.math("SUBTRACT", wb, ws, x0 + 800, y0 - 1600), 0.0, 0.0, x0 + 1200, y0 - 1600)
    half = b.math("MULTIPLY", zt, 0.5, x0 + 400, y0 - 1760)
    p5 = b.switch("VECTOR", set_on, combine(b, d_in(half, y0 - 1760), half, 0.0, x0 + 1200, y0 - 1760),
                  combine(b, neg_cov, 0.0, 0.0, x0 + 1200, y0 - 1920), x0 + 1400, y0 - 1760)
    p4 = b.switch("VECTOR", set_on, combine(b, i_zt, top(i_zt, y0 - 800), 0.0, x0 + 1200, y0 - 800),
                  combine(b, neg_cov, zt, 0.0, x0 + 1200, y0 - 2080), x0 + 1400, y0 - 800)
    ring7 = b.node("GeometryNodeCurvePrimitiveCircle", x0 + 1400, y0 + 200, mode="RADIUS")
    ring7.inputs["Resolution"].default_value = 7
    at7 = b.node("GeometryNodeSetPosition", x0 + 1800, y0 + 200)
    b.link(ring7.outputs["Curve"], at7.inputs["Geometry"])
    b.link(index_switch(b, "VECTOR", b.node("GeometryNodeInputIndex", x0 + 1400, y0 - 200).outputs[0],
                        [p3, p2, p1, p7, p6, p5, p4], x0 + 1600, y0 - 200), at7.inputs["Position"])
    # _sc_h — рёбра, острые при любом Edge Round: наружное на рундисте (p2, размер Wall от контура; без Set оно
    # на прямой) и внутренний угол губы (p5: скругление вогнутого угла добавило бы металл и заход вырос бы)
    bezel_prof = store(b, at7.outputs["Geometry"], "_sc_h", "FLOAT", "POINT",
                       index_switch(b, "FLOAT", b.node("GeometryNodeInputIndex", x0 + 1800, y0 - 200).outputs[0],
                                    [0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0], x0 + 2000, y0 - 200), x0 + 2200, y0 + 200)

    # --- корзинка: два ранта, сечение — прямоугольник t x Rail, наружная линия d_out(z) = XY Offset + z tan T
    # (как крапана). Верхний — верх на Z Offset, нижний — низ на zb (низ крапанов). Круглый рант: клетка
    # больше в RAIL_EDGE (предел 4-точечного сечения — 11/12 полуразмера), центр на d_out - t/2, наружная
    # точка предела на d_out. Порядок углов — как у стенки (наружу вниз, внутрь вверх) ---
    b.section("Basket Profile")
    x0, y0 = 2000, 1400
    rail = b.math("MINIMUM", gi("Basket", "Rail"), b.math("MAXIMUM", b.math("SUBTRACT", z_top, bottom_z, x0, y0),
                                                           rc.MIN_CAST, x0 + 200, y0), x0 + 400, y0)
    half_t = b.math("MULTIPLY", th, 0.5, x0, y0 - 160)
    grow = b.switch("FLOAT", rail_round, 1.0, RAIL_EDGE, x0 + 200, y0 - 160)
    a_ = b.math("MULTIPLY", half_t, grow, x0 + 400, y0 - 160)                     # полуразмер по d
    c_ = b.math("MULTIPLY", b.math("MULTIPLY", rail, 0.5, x0 + 200, y0 - 320), grow, x0 + 400, y0 - 320)   # по z
    rails = []
    for i, zc in enumerate((madd(b, rail, -0.5, z_top, x0 + 600, y0), madd(b, rail, 0.5, bottom_z, x0 + 600, y0 - 160))):
        yy = y0 - 600 - 900 * i
        zt_, zb_ = b.math("ADD", zc, c_, x0 + 800, yy), b.math("SUBTRACT", zc, c_, x0 + 800, yy - 160)

        def dd(z, sign, yy2):
            """d угла: центр сечения d_out(z) - t/2 (наклон по T) +- полуразмер"""
            return madd(b, a_, sign, b.math("SUBTRACT", madd(b, z, tan_t, gi("Cast", "XY Offset"), x0 + 1000, yy2),
                                            half_t, x0 + 1200, yy2), x0 + 1400, yy2)
        q = b.node("GeometryNodeCurvePrimitiveQuadrilateral", x0 + 1800, yy, mode="POINTS")
        for k, (z, sg) in enumerate(((zt_, 1.0), (zb_, 1.0), (zb_, -1.0), (zt_, -1.0))):
            b.link(combine(b, dd(z, sg, yy - 160 * k), z, 0.0, x0 + 1600, yy - 160 * k), q.inputs["Point %d" % (k + 1)])
        # Upper Rail выключен — остаётся один нижний рант (спинка под камнем)
        rails.append(gate(b, gi("Basket", "Upper Rail"), q.outputs["Curve"], x0 + 1900, yy + 200) if i == 0
                     else q.outputs["Curve"])
    basket_prof = join(b, rails, x0 + 2000, y0 - 600)
    b.frame = None
    profile = b.switch("GEOMETRY", is_bezel, quad.outputs["Curve"], bezel_prof, 1400, 0)
    profile = b.switch("GEOMETRY", is_basket, profile, basket_prof, 1500, 0)
    # Edge Round > 0: рёбра сечения скругляют опорные точки у его углов (вместо crease); круглый рант — без них
    b.section("Edge Round")
    er_on = b.cmp("GREATER_THAN", v["set_round"], 0.0, 1400, 700)
    hh = b.math("MULTIPLY", v["set_round"], EDGE_HOLD, 1400, 550)
    profile = b.switch("GEOMETRY", b.boolean("AND", er_on, b.boolean("NOT", rail_round, None, 1600, 700), 1800, 700),
                       profile, hold_corners(b, profile, hh, None, [], 1700, 400, clear=("_sc_h",)), 4400, 0)
    b.frame = None
    profile = store(b, profile, "_sc_dz", "FLOAT_VECTOR", "POINT",
                    b.node("GeometryNodeInputPosition", 4400, -300).outputs[0], 4600, 0)
    # номер вершины клетки (Curve to Mesh): блок на каждый сплайн сечения (у корзинки два ранта), в блоке — точка
    # пути * точек сплайна + точка в сплайне: номер = N * первая точка сплайна + k * точек сплайна + своя точка
    c_of_p = b.node("GeometryNodeCurveOfPoint", 4600, -500)
    p_of_c = b.node("GeometryNodePointsOfCurve", 4800, -500)
    b.link(c_of_p.outputs["Curve Index"], p_of_c.inputs["Curve Index"])
    for i, (name, value) in enumerate((("_sc_off", p_of_c.outputs["Point Index"]), ("_sc_np", p_of_c.outputs["Total"]),
                                       ("_sc_jl", c_of_p.outputs["Index in Curve"]))):
        profile = store(b, profile, name, "FLOAT", "POINT", value, 4800 + 200 * i, 0)

    # --- путь: 8 точек; P — точка контура, B — сдвиг на единицу отступа ---
    b.section("Path")
    x0, y0 = 0, -1000
    circle = b.node("GeometryNodeCurvePrimitiveCircle", x0, y0, mode="RADIUS")
    circle.inputs["Resolution"].default_value = 8
    k = b.node("GeometryNodeInputIndex", x0, y0 - 200).outputs[0]
    # Round: dir через 45°, P = dir W/2 / CAST_SHRINK, B = dir / CAST_SHRINK
    ang = b.math("MULTIPLY", k, pi / 4, x0 + 200, y0 - 200)
    dirv = combine(b, b.math("COSINE", ang, None, x0 + 400, y0 - 200), b.math("SINE", ang, None, x0 + 400, y0 - 360),
                   0.0, x0 + 600, y0 - 200)
    b_r = b.vmath("SCALE", dirv, 1.0 / rc.CAST_SHRINK, x0 + 800, y0 - 360)
    p_r = b.vmath("SCALE", b_r, v["gem_r"], x0 + 1000, y0 - 200)
    # Emerald: восьмиугольник, B — митра по нормалям соседних сторон
    k1 = index_switch(b, "VECTOR", k, [(a, c, 0.0) for a, c in OCT_K1], x0 + 200, y0 - 600)
    k2 = index_switch(b, "VECTOR", k, [(a, c, 0.0) for a, c in OCT_K2], x0 + 200, y0 - 900)
    half = combine(b, b.math("MULTIPLY", v["gem_size"], 0.5, x0 + 200, y0 - 1100),
                   b.math("MULTIPLY", v["gem_length"], 0.5, x0 + 200, y0 - 1260), 0.0, x0 + 400, y0 - 1100)
    p_e = b.vmath("SUBTRACT", b.vmath("MULTIPLY", k1, half, x0 + 600, y0 - 600),
                  b.vmath("MULTIPLY", k2, combine(b, v["gem_cx"], v["gem_cy"], 0.0, x0 + 400, y0 - 1400),
                          x0 + 600, y0 - 900), x0 + 800, y0 - 600)
    p_prev = b.at_index(p_e, b.math("FLOORED_MODULO", b.math("ADD", k, 7.0, x0 + 800, y0 - 900), 8.0,
                                    x0 + 1000, y0 - 900), "FLOAT_VECTOR", x0 + 1200, y0 - 900)
    p_next = b.at_index(p_e, b.math("FLOORED_MODULO", b.math("ADD", k, 1.0, x0 + 800, y0 - 1100), 8.0,
                                    x0 + 1000, y0 - 1100), "FLOAT_VECTOR", x0 + 1200, y0 - 1100)
    n1 = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", b.vmath("SUBTRACT", p_e, p_prev, x0 + 1400, y0 - 900), up,
                                      x0 + 1600, y0 - 900), None, x0 + 1800, y0 - 900)
    n2 = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", b.vmath("SUBTRACT", p_next, p_e, x0 + 1400, y0 - 1100), up,
                                      x0 + 1600, y0 - 1100), None, x0 + 1800, y0 - 1100)
    b_e = b.vmath("SCALE", b.vmath("ADD", n1, n2, x0 + 2000, y0 - 900),
                  b.math("DIVIDE", 1.0, b.math("ADD", 1.0, b.vmath("DOT_PRODUCT", n1, n2, x0 + 2000, y0 - 1100),
                                                x0 + 2200, y0 - 1100), x0 + 2400, y0 - 1100), x0 + 2600, y0 - 900)
    path = store(b, circle.outputs["Curve"], "_sc_k", "FLOAT", "POINT", k, x0 + 2800, y0)
    path = store(b, path, "_sc_p", "FLOAT_VECTOR", "POINT", b.switch("VECTOR", is_em, p_r, p_e, x0 + 2800, y0 - 300),
                 x0 + 3000, y0)
    path = store(b, path, "_sc_b", "FLOAT_VECTOR", "POINT", b.switch("VECTOR", is_em, b_r, b_e, x0 + 3000, y0 - 300),
                 x0 + 3200, y0)
    path = store(b, path, "_sc_s", "FLOAT", "POINT", b.switch("FLOAT", is_em, 0.0, 1.0, x0 + 3200, y0 - 300),
                 x0 + 3400, y0)

    # --- клетка: Curve to Mesh — топология, положение P + B d на высоте z ---
    b.section("Cast Cage")
    x0, y0 = 3600, -500
    # огранка по контуру: путь — управляющая петля (N точек), P — точка петли, B — вынос с компенсацией
    # сглаживания (My_Gem_Cast); _sc_u — точка на единичной окружности: у ребра вдоль пути среднее короче 1
    base, has_o = outline_mesh(b, src, v["gem_size"], v["gem_length"], -400, -3600)
    fr = outline_loop(b, base, 600, -3600)
    b.section("Outline Path")
    xo, yo = 3200, -3600
    npts = b.node("GeometryNodeAttributeDomainSize", xo, yo - 300, component="CURVE")
    b.link(fr["loop"], npts.inputs["Geometry"])
    ko = b.node("GeometryNodeInputIndex", xo, yo - 500).outputs[0]
    ang_o = b.math("DIVIDE", b.math("MULTIPLY", ko, 2.0 * pi, xo + 200, yo - 500), npts.outputs["Point Count"],
                   xo + 400, yo - 500)
    path_o = store(b, fr["loop"], "_sc_p", "FLOAT_VECTOR", "POINT", fr["pos"], xo + 200, yo)
    path_o = store(b, path_o, "_sc_b", "FLOAT_VECTOR", "POINT", fr["offset"], xo + 400, yo)
    path_o = store(b, path_o, "_sc_s", "FLOAT", "POINT", fr["sharp"], xo + 600, yo)
    path_o = store(b, path_o, "_sc_u", "FLOAT_VECTOR", "POINT",
                   combine(b, b.math("COSINE", ang_o, None, xo + 600, yo - 500),
                           b.math("SINE", ang_o, None, xo + 600, yo - 650), 0.0, xo + 800, yo - 500), xo + 800, yo)
    b.section("Cast Cage")
    path = b.switch("GEOMETRY", has_o, path, path_o, x0 - 200, y0)
    n_path = b.node("GeometryNodeAttributeDomainSize", x0 - 400, y0 + 400, component="CURVE")
    b.link(path, n_path.inputs["Geometry"])
    kq = b.node("GeometryNodeInputIndex", x0 - 400, y0 + 600).outputs[0]
    # номер точки пути k — единичный вектор под углом 2 pi k / N (у замыкающего пролёта не скачет)
    aq = b.math("DIVIDE", b.math("MULTIPLY", kq, 2.0 * pi, x0 - 300, y0 + 600), n_path.outputs["Point Count"],
                x0 - 200, y0 + 600)
    path = store(b, path, "_cqv", "FLOAT_VECTOR", "POINT",
                 combine(b, b.math("COSINE", aq, None, x0 - 100, y0 + 600), b.math("SINE", aq, None, x0 - 100, y0 + 750),
                         0.0, x0, y0 + 600), x0 - 200, y0 + 200)
    # предел сужения: точка каста — P + B d (d — отступ сечения, внутрь < 0). Сторона k..k+1 при отступе d длиной
    # L + s d, s = (B_k+1 - B_k) . t: внутрь короткая сторона (срез угла изумруда, плечи острия триллианта) исчезает и
    # выворачивается — самопересечение стенки при Tilt. Сторона «схлопнута» на кольце сечения с отступом d, когда
    # d < d_e = -(1 - KEEP) L / s (сырая длина меньше KEEP L). Цепочка схлопнутых сторон (до 2 в каждую сторону от
    # точки) сходится в точку пересечения отступов двух несхлопнутых сторон по краям: X(d) = решение n_L x = c_L + d,
    # n_R x = c_R + d; точки цепочки — X + KEEP (P - середина цепочки), уменьшенная копия без переворота. Считается
    # на клетке по исходному пути (без опорных точек Edge Round): номер вершины = точка пути * точек сечения + точка
    # сечения; опорные точки потом — доля t между своими концами (_sc_koa, _sc_kob, _sc_t)
    b.section("Offset Limit")
    xl, yl = x0 - 2800, y0 + 9000
    nxt = b.node("GeometryNodeOffsetPointInCurve", xl, yl - 300)
    nxt.inputs["Offset"].default_value = 1
    pp_ = attr(b, "_sc_p", "FLOAT_VECTOR", xl, yl)
    bp_ = attr(b, "_sc_b", "FLOAT_VECTOR", xl, yl - 150)
    edge = b.vmath("SUBTRACT", b.at_index(pp_, nxt.outputs["Point Index"], "FLOAT_VECTOR", xl + 200, yl - 300), pp_,
                   xl + 400, yl - 300)
    e_len = b.vmath("LENGTH", edge, None, xl + 600, yl - 300)
    t_e = b.vmath("SCALE", edge, b.math("DIVIDE", 1.0, b.math("MAXIMUM", e_len, 1e-9, xl + 600, yl - 450), xl + 800,
                                         yl - 450), xl + 1000, yl - 300)
    shrink = b.vmath("DOT_PRODUCT", b.vmath("SUBTRACT", b.at_index(bp_, nxt.outputs["Point Index"], "FLOAT_VECTOR",
                                                                   xl + 200, yl - 600), bp_, xl + 400, yl - 600),
                     t_e, xl + 1200, yl - 450)
    d_e = b.switch("FLOAT", b.cmp("GREATER_THAN", shrink, 1e-6, xl + 1400, yl - 600), -1e6,
                   b.math("DIVIDE", b.math("MULTIPLY", e_len, CAST_KEEP - 1.0, xl + 1400, yl - 300),
                          b.math("MAXIMUM", shrink, 1e-6, xl + 1400, yl - 450), xl + 1600, yl - 300), xl + 1800, yl - 300)
    n_e = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", edge, up, xl + 1200, yl - 750), None, xl + 1400, yl - 750)
    # схлопывается только сторона, что сжимается заметно раньше хотя бы одной соседней: равномерное сжатие всего
    # контура (круг 1 мм с толстой стенкой) переворота не даёт — как было
    path = store(b, path, "_sc_de0", "FLOAT", "POINT", d_e, xl + 1900, yl)
    de0 = attr(b, "_sc_de0", "FLOAT", xl + 1900, yl - 900)
    prv = b.node("GeometryNodeOffsetPointInCurve", xl + 1900, yl - 1050)
    prv.inputs["Offset"].default_value = -1
    nb_min = b.math("MINIMUM", b.at_index(de0, prv.outputs["Point Index"], "FLOAT", xl + 2100, yl - 900),
                    b.at_index(de0, nxt.outputs["Point Index"], "FLOAT", xl + 2100, yl - 1050), xl + 2300, yl - 900)
    local = b.cmp("GREATER_THAN", de0, madd(b, b.math("ABSOLUTE", de0, None, xl + 2100, yl - 1200), CAST_LOCAL, nb_min,
                                            xl + 2300, yl - 1200), xl + 2500, yl - 900)
    path = store(b, path, "_sc_de", "FLOAT", "POINT", b.switch("FLOAT", local, -1e6, de0, xl + 2700, yl - 900), xl + 2000, yl)
    path = store(b, path, "_sc_ne", "FLOAT_VECTOR", "POINT", n_e, xl + 2200, yl)
    path = store(b, path, "_sc_ce", "FLOAT", "POINT", b.vmath("DOT_PRODUCT", n_e, pp_, xl + 2200, yl - 300), xl + 2400, yl)
    k_o = b.node("GeometryNodeInputIndex", xl + 2400, yl - 300).outputs[0]
    for i, name in enumerate(("_sc_ko", "_sc_koa", "_sc_kob")):
        path = store(b, path, name, "FLOAT", "POINT", k_o, xl + 2600 + 200 * i, yl)
    path = store(b, path, "_sc_t", "FLOAT", "POINT", 0.0, xl + 3200, yl)
    # клетка по исходному пути и её вершины с пределом
    m1 = b.node("GeometryNodeCurveToMesh", xl, yl - 1200)
    b.link(path, m1.inputs["Curve"])
    b.link(profile, m1.inputs["Profile Curve"])
    n_o = n_path.outputs["Point Count"]

    def vertex_of(k_, x_, y_):
        """номер вершины клетки по исходному пути: точка пути k_, та же точка сечения"""
        return madd(b, attr(b, "_sc_np", "FLOAT", x_, y_), k_,
                    madd(b, attr(b, "_sc_off", "FLOAT", x_, y_ - 150), n_o, attr(b, "_sc_jl", "FLOAT", x_, y_ - 300),
                         x_ + 200, y_ - 150), x_ + 400, y_)
    kk = attr(b, "_sc_ko", "FLOAT", xl, yl - 1850)
    cnt = [0]

    def ring(value, dtype, step):
        """значение точки пути k + step на том же кольце сечения"""
        cnt[0] += 1
        yy = yl - 2000 - 450 * cnt[0]
        idx = vertex_of(b.math("FLOORED_MODULO", b.math("ADD", kk, step, xl + 600, yy), n_o, xl + 800, yy), xl + 1000, yy)
        return b.at_index(value, idx, dtype, xl + 1600, yy)
    dz1 = sep(b, attr(b, "_sc_dz", "FLOAT_VECTOR", xl + 1600, yl - 1700), xl + 1800, yl - 1700)
    dd = dz1["X"]
    de_ = attr(b, "_sc_de", "FLOAT", xl + 1600, yl - 1900)

    def gone(step):
        """сторона k + step .. k + step + 1 схлопнута на этом кольце"""
        return b.cmp("LESS_THAN", dd, ring(de_, "FLOAT", step), xl + 1600, yl - 2000 - 150 * cnt[0])
    flags_l, flags_r = [gone(-1)], [gone(0)]
    for i in (2, 3):
        flags_l.append(b.boolean("AND", flags_l[-1], gone(-i), xl + 1800, yl - 2000 - 150 * cnt[0]))
        flags_r.append(b.boolean("AND", flags_r[-1], gone(i - 1), xl + 1800, yl - 2000 - 150 * cnt[0]))
    lb, rb = -1.0, 0.0
    for fl, fr_ in zip(flags_l, flags_r):
        lb = b.math("SUBTRACT", lb, fl, xl + 2000, yl - 2000 - 150 * cnt[0])
        rb = b.math("ADD", rb, fr_, xl + 2000, yl - 2150 - 150 * cnt[0])
    in_run = b.boolean("OR", flags_l[0], flags_r[0], xl + 2200, yl - 1700)
    ne1, ce1 = attr(b, "_sc_ne", "FLOAT_VECTOR", xl + 1600, yl - 3600), attr(b, "_sc_ce", "FLOAT", xl + 1600, yl - 3750)
    p1 = attr(b, "_sc_p", "FLOAT_VECTOR", xl + 1600, yl - 3900)
    n_l, n_r = sep(b, ring(ne1, "FLOAT_VECTOR", lb), xl + 2400, yl - 3600), sep(b, ring(ne1, "FLOAT_VECTOR", rb),
                                                                              xl + 2400, yl - 3750)
    c_l = b.math("ADD", ring(ce1, "FLOAT", lb), dd, xl + 2400, yl - 3900)
    c_r = b.math("ADD", ring(ce1, "FLOAT", rb), dd, xl + 2400, yl - 4050)
    det = b.math("SUBTRACT", b.math("MULTIPLY", n_l["X"], n_r["Y"], xl + 2600, yl - 3600),
                 b.math("MULTIPLY", n_l["Y"], n_r["X"], xl + 2600, yl - 3750), xl + 2800, yl - 3600)
    det_s = b.switch("FLOAT", b.cmp("LESS_THAN", det, 0.0, xl + 2800, yl - 3750),
                     b.math("MAXIMUM", det, 1e-3, xl + 3000, yl - 3600), b.math("MINIMUM", det, -1e-3, xl + 3000, yl - 3750),
                     xl + 3200, yl - 3600)
    xx = b.math("DIVIDE", b.math("SUBTRACT", b.math("MULTIPLY", c_l, n_r["Y"], xl + 2600, yl - 3900),
                                 b.math("MULTIPLY", c_r, n_l["Y"], xl + 2600, yl - 4050), xl + 2800, yl - 3900),
                det_s, xl + 3400, yl - 3900)
    yy_ = b.math("DIVIDE", b.math("SUBTRACT", b.math("MULTIPLY", c_r, n_l["X"], xl + 2600, yl - 4200),
                                  b.math("MULTIPLY", c_l, n_r["X"], xl + 2600, yl - 4350), xl + 2800, yl - 4200),
                 det_s, xl + 3400, yl - 4200)
    mid = b.vmath("SCALE", b.vmath("ADD", ring(p1, "FLOAT_VECTOR", b.math("ADD", lb, 1.0, xl + 2200, yl - 4500)),
                                   ring(p1, "FLOAT_VECTOR", rb), xl + 2600, yl - 4500), 0.5, xl + 2800, yl - 4500)
    merged = vma(b, b.vmath("SUBTRACT", p1, mid, xl + 3000, yl - 4500), (CAST_KEEP, CAST_KEEP, 0.0),
                 combine(b, xx, yy_, 0.0, xl + 3600, yl - 4000), xl + 3800, yl - 4300)
    raw = vma(b, attr(b, "_sc_b", "FLOAT_VECTOR", xl + 3400, yl - 3300), combine(b, dd, dd, dd, xl + 3600, yl - 3300), p1,
              xl + 3800, yl - 3300)
    # цепочка длиннее 3 сторон в одну сторону (весь контур сжимается равномерно — круг 1 мм с толстой стенкой) —
    # переворота нет, точка как была
    short = b.boolean("NOT", b.boolean("OR", flags_l[2], flags_r[2], xl + 2800, yl - 3300), None, xl + 3000, yl - 3300)
    use = b.boolean("AND", b.boolean("AND", in_run, short, xl + 3200, yl - 3300),
                    b.cmp("GREATER_THAN", b.math("ABSOLUTE", det, None, xl + 3000, yl - 3450), 1e-3, xl + 3200, yl - 3450),
                    xl + 3400, yl - 3450)
    m1_pos = b.node("GeometryNodeSetPosition", xl + 4200, yl - 1200)
    b.link(m1.outputs["Mesh"], m1_pos.inputs["Geometry"])
    b.link(b.vmath("ADD", b.switch("VECTOR", use, raw, merged, xl + 4000, yl - 3300),
                   combine(b, 0.0, 0.0, dz1["Y"], xl + 4000, yl - 3450), xl + 4200, yl - 3300), m1_pos.inputs["Position"])
    limited = m1_pos.outputs["Geometry"]
    # Edge Round > 0: вертикальное ребро на острой вершине пути скругляют опорные точки на его сторонах; P, B и
    # номер точки пути у опорной — в той же доле стороны (на вынесенном контуре она на той же доле его стороны).
    # Скругляется вершина с поворотом меньше 60° (срезы изумруда, ашера, октагона): крапан в ней не стоит.
    # Прямые и острые углы (принцесса, треугольник, остриё груши) остаются острыми (_sc_c — crease на кольце):
    # скругление отодвигает угол каста от крапана, стоящего в нём (принцесса 7 мм с корзинкой — уже при 0.08).
    # Глухой каст (без крапанов) — все острые вершины.
    b.section("Edge Round")
    xe, ye = x0 - 2800, y0 + 5200
    pp = attr(b, "_sc_p", "FLOAT_VECTOR", xe, ye)
    legs = []
    for i, step in enumerate((-1, 1)):
        n = b.node("GeometryNodeOffsetPointInCurve", xe, ye - 200 - 160 * i)
        n.inputs["Offset"].default_value = step
        q = b.at_index(pp, n.outputs["Point Index"], "FLOAT_VECTOR", xe + 200, ye - 200 - 160 * i)
        legs.append(b.vmath("NORMALIZE", b.vmath("SUBTRACT", *((pp, q) if step < 0 else (q, pp)), xe + 400,
                                                 ye - 200 - 160 * i), None, xe + 600, ye - 200 - 160 * i))
    gentle = b.cmp("GREATER_THAN", b.vmath("DOT_PRODUCT", legs[0], legs[1], xe + 800, ye - 200), CORNER_SOFT,
                   xe + 1000, ye - 200)
    is_sharp = b.cmp("GREATER_THAN", attr(b, "_sc_s", "FLOAT", xe, ye - 600), 0.5, xe + 200, ye - 600)
    rounded = b.boolean("AND", is_sharp, b.boolean("OR", is_bezel, gentle, xe + 1200, ye - 200), xe + 1400, ye - 400)
    path = store(b, path, "_sc_r", "FLOAT", "POINT", rounded, xe + 1600, ye)
    path = store(b, path, "_sc_c", "FLOAT", "POINT",
                 b.boolean("AND", is_sharp, b.boolean("NOT", rounded, None, xe + 1600, ye - 400), xe + 1800, ye - 400),
                 xe + 2000, ye)
    path = b.switch("GEOMETRY", er_on, path,
                    hold_corners(b, path, hh, attr(b, "_sc_p", "FLOAT_VECTOR", xe + 2200, ye - 300),
                                 [("_sc_p", "FLOAT_VECTOR"), ("_sc_b", "FLOAT_VECTOR"), ("_cqv", "FLOAT_VECTOR")],
                                 xe + 2400, ye, sharp=attr(b, "_sc_r", "FLOAT", xe + 2200, ye - 500), clear=("_sc_c",),
                                 ends_of="_sc_ko"),
                    x0 - 100, y0 + 200)
    # точка пути после опорных — своя точка единичной окружности: у ребра кольца сечения среднее длиной 1
    n_w = b.node("GeometryNodeAttributeDomainSize", x0 - 100, y0 + 1000, component="CURVE")
    b.link(path, n_w.inputs["Geometry"])
    aw = b.math("DIVIDE", b.math("MULTIPLY", b.node("GeometryNodeInputIndex", x0 - 100, y0 + 800).outputs[0], 2.0 * pi,
                                 x0 + 100, y0 + 800), n_w.outputs["Point Count"], x0 + 300, y0 + 800)
    path = store(b, path, "_sc_w", "FLOAT_VECTOR", "POINT",
                 combine(b, b.math("COSINE", aw, None, x0 + 500, y0 + 800), b.math("SINE", aw, None, x0 + 500, y0 + 950),
                         0.0, x0 + 700, y0 + 800), x0 + 100, y0 + 200)
    b.section("Cast Cage")
    c2m = b.node("GeometryNodeCurveToMesh", x0, y0)
    b.link(path, c2m.inputs["Curve"])
    b.link(profile, c2m.inputs["Profile Curve"])
    dz = sep(b, attr(b, "_sc_dz", "FLOAT_VECTOR", x0, y0 - 300), x0 + 200, y0 - 300)
    place = b.node("GeometryNodeSetPosition", x0 + 600, y0)
    b.link(c2m.outputs["Mesh"], place.inputs["Geometry"])
    # вершина — с клетки по исходному пути (рамка Offset Limit): точка пути без опорных — своя вершина там, опорная —
    # доля t между вершинами концов своей стороны на том же кольце сечения
    picks = []
    for i, name in enumerate(("_sc_koa", "_sc_kob")):
        sm = b.node("GeometryNodeSampleIndex", x0 + 600, y0 - 1800 - 200 * i, data_type="FLOAT_VECTOR", domain="POINT")
        b.link(limited, sm.inputs["Geometry"])
        b.link(b.node("GeometryNodeInputPosition", x0 + 400, y0 - 2200).outputs[0], b.enabled(sm, "Value"))
        b.link(vertex_of(attr(b, name, "FLOAT", x0, y0 - 1800 - 200 * i), x0 + 200, y0 - 1800 - 500 * i),
               sm.inputs["Index"])
        picks.append(b.enabled_out(sm, "Value"))
    tt_ = attr(b, "_sc_t", "FLOAT", x0 + 400, y0 - 2400)
    b.link(vma(b, b.vmath("SUBTRACT", picks[1], picks[0], x0 + 800, y0 - 1900), combine(b, tt_, tt_, tt_, x0 + 800, y0 - 2400),
               picks[0], x0 + 1000, y0 - 1900), place.inputs["Position"])
    # ребро вдоль пути: концы на соседних точках пути — дробный средний _sc_k; Emerald — все рёбра
    along = b.cmp("GREATER_THAN", b.math("FRACT", attr(b, "_sc_k", "FLOAT", x0 + 600, y0 - 900), None,
                                         x0 + 800, y0 - 900), 0.25, x0 + 1000, y0 - 900)
    # контур: вдоль пути — по _sc_u, острая точка пути — по corner (вместо «все точки острые» у Emerald)
    along = b.switch("BOOLEAN", has_o, along,
                     b.cmp("LESS_THAN", b.vmath("LENGTH", attr(b, "_sc_u", "FLOAT_VECTOR", x0 + 600, y0 - 1200), None,
                                                x0 + 800, y0 - 1200), 0.9999, x0 + 1000, y0 - 1200), x0 + 1100, y0 - 900)
    sharp_pt = b.switch("BOOLEAN", has_o, is_em, b.cmp("GREATER_THAN", attr(b, "_sc_s", "FLOAT", x0 + 600, y0 - 1350),
                                                        0.5, x0 + 800, y0 - 1350), x0 + 1000, y0 - 1350)
    crease = b.boolean("OR", along, sharp_pt, x0 + 1200, y0 - 900)
    # круглый рант: вдоль пути без crease (сечение скругляется); острые точки пути — crease на кольцах
    # сечения (углы пути острые)
    crease = b.switch("BOOLEAN", rail_round, crease,
                      b.boolean("AND", b.boolean("NOT", along, None, x0 + 1000, y0 - 1050), sharp_pt, x0 + 1200,
                                y0 - 1050), x0 + 1400, y0 - 900)
    # Edge Round > 0: рёбра держат опорные точки сечения и пути; crease — только на кольце сечения в острой
    # вершине пути, которая не скругляется (_sc_c), и вдоль пути на острых рёбрах сечения (_sc_h)
    ring = b.cmp("GREATER_THAN", b.vmath("LENGTH", attr(b, "_sc_w", "FLOAT_VECTOR", x0 + 600, y0 - 1500), None,
                                         x0 + 800, y0 - 1500), 0.9999, x0 + 1000, y0 - 1500)
    hard = b.boolean("AND", ring, b.cmp("GREATER_THAN", attr(b, "_sc_c", "FLOAT", x0 + 600, y0 - 1650), 0.5,
                                        x0 + 1000, y0 - 1650), x0 + 1200, y0 - 1500)
    hard_s = b.boolean("AND", b.boolean("NOT", ring, None, x0 + 1200, y0 - 1800),
                       b.cmp("GREATER_THAN", attr(b, "_sc_h", "FLOAT", x0 + 600, y0 - 1800), 0.5, x0 + 1000, y0 - 1800),
                       x0 + 1400, y0 - 1800)
    crease = b.switch("BOOLEAN", er_on, crease, b.boolean("OR", hard, hard_s, x0 + 1600, y0 - 1500), x0 + 1800, y0 - 900)
    cage = store(b, place.outputs["Geometry"], "crease_edge", "FLOAT", "EDGE", crease, x0 + 1200, y0)
    rm = b.node("GeometryNodeRemoveAttribute", x0 + 1400, y0)
    rm.inputs["Pattern Mode"].default_value = "Wildcard"
    rm.inputs["Name"].default_value = "_sc_*"
    b.link(cage, rm.inputs["Geometry"])
    cage = rm.outputs["Geometry"]

    # --- Subdivision и прорезь: параллелепипед HeightBool на середине высоты + OffsetBool ---
    b.section("Subdivision, Slot")
    x0, y0 = 5400, -500
    cast_sd = subd(b, cage, v["set_subdiv"], x0, y0)
    cbb = b.node("GeometryNodeBoundBox", x0, y0 - 400)
    b.link(cage, cbb.inputs["Geometry"])
    size = sep(b, b.vmath("SCALE", b.vmath("SUBTRACT", cbb.outputs["Max"], cbb.outputs["Min"], x0 + 200, y0 - 400),
                          gc.SLOT_SIZE, x0 + 400, y0 - 400), x0 + 600, y0 - 400)
    mid = sep(b, b.vmath("SCALE", b.vmath("ADD", cbb.outputs["Max"], cbb.outputs["Min"], x0 + 200, y0 - 600), 0.5,
                         x0 + 400, y0 - 600), x0 + 600, y0 - 600)
    cube = b.node("GeometryNodeMeshCube", x0 + 800, y0 - 400)
    b.link(combine(b, size["X"], size["Y"], gi("Cast", "HeightBool"), x0 + 800, y0 - 600), cube.inputs["Size"])
    slot_z = b.math("ADD", madd(b, h_cast, -0.5, z_top, x0 + 600, y0 - 800), gi("Cast", "OffsetBool"),
                    x0 + 800, y0 - 800)
    slot = transform(b, cube.outputs["Mesh"], x0 + 1000, y0 - 400,
                     translation=combine(b, mid["X"], mid["Y"], slot_z, x0 + 1000, y0 - 700))
    cast = b.switch("GEOMETRY", gi("Cast", "CastBool"), cast_sd, boolean(b, "DIFFERENCE", cast_sd, [slot],
                                                                         x0 + 1200, y0 - 200), x0 + 1400, y0)
    has_sd = icmp(b, "GREATER_THAN", v["set_subdiv"], 0, x0 + 1400, y0 + 300)
    cast = b.switch("GEOMETRY", has_sd, cage, cast, x0 + 1600, y0)

    # --- глухой каст: своя посадка (без прорези), только при Subdivision > 0 ---
    sz = stone_sz(b, v, 4800, -3000)
    stone = stone_mesh(b, src, v["gem_size"], v["gem_length"], sz, 5400, -2400)
    seat, _hull, _on = seat_operands(b, stone, v["gem_size"], v["gem_length"], sz, v["gem_culet"],
                                     sep(b, cbb.outputs["Max"], 6400, -2200)["Z"], gi("Bezel", "Bezel Cutter"),
                                     v["set_on"], v["found"], 6600, -2400)
    b.section("Bezel Seat")
    x0, y0 = 8000, -1200
    bezel = b.switch("GEOMETRY", has_sd, cage, boolean(b, "DIFFERENCE", cast_sd, seat, x0, y0 - 200), x0 + 200, y0)
    cast = b.switch("GEOMETRY", is_bezel, cast, bezel, x0 + 400, y0)
    # корзинка: без прорези и своей посадки (её режет My_Setting_Bool)
    cast = b.switch("GEOMETRY", is_basket, cast, b.switch("GEOMETRY", has_sd, cage, cast_sd, x0 + 200, y0 + 200),
                    x0 + 500, y0)
    # корона: стенка без прорези, верх опускается между крапанами (после SubD)
    crown = build_crown(b, cast_sd, base, fr, has_o, is_em, v, circle.outputs["Curve"], p_e, z_top, h_cast, tan_t,
                        gi("Crown", "Crown Depth"), n_path.outputs["Point Count"], 8000, -6000)
    b.section("Bezel Seat")
    cast = b.switch("GEOMETRY", is_crown, cast, b.switch("GEOMETRY", has_sd, cage, crown, x0 + 400, y0 + 400),
                    x0 + 550, y0)
    seated = b.boolean("AND", is_bezel, has_sd, x0, y0 - 600)
    # ShowCutter — операнды посадки инстансом: My_Setting_Bool пропускает инстансы, в металл не попадёт
    shown = b.node("GeometryNodeGeometryToInstance", x0 + 200, y0 - 400)
    b.link(join(b, seat, x0, y0 - 400), shown.inputs["Geometry"])
    cast = join(b, [cast, gate(b, b.boolean("AND", seated, b.switch("BOOLEAN", is_bezel, False, gi("Bezel", "ShowCutter"),
                                                                  x0, y0 - 800), x0 + 200, y0 - 600),
                                shown.outputs["Instances"], x0 + 400, y0 - 400)], x0 + 600, y0)
    # камень посажен здесь — My_Setting_Bool посадку не режет второй раз (совпадающие катеры дают
    # стенки нулевой толщины). Store на домене INSTANCE ссылку инстанса на объект не ломает.
    mark = b.node("GeometryNodeStoreNamedAttribute", x0 + 600, y0 - 800, data_type="BOOLEAN", domain="INSTANCE")
    mark.inputs["Name"].default_value = "set_seated"
    b.link(b.g("Geometry"), mark.inputs["Geometry"])
    b.link(b.cmp("GREATER_THAN", attr(b, "gem_r", "FLOAT", x0 + 200, y0 - 1000), 0.0, x0 + 400, y0 - 1000),
           mark.inputs["Selection"])
    b.link(seated, mark.inputs["Value"])
    cq = b.node("GeometryNodeRemoveAttribute", x0 + 800, y0)
    cq.inputs["Pattern Mode"].default_value = "Wildcard"
    cq.inputs["Name"].default_value = "_cq*"
    b.link(cast, cq.inputs["Geometry"])
    cast = cq.outputs["Geometry"]
    out = finish_metal(b, gi, "Cast", v, use_obj, cast, x0 + 1000, stream=mark.outputs["Geometry"])
    finish(b, ng, out, x0 + 2600)
    restore_menu(ng, "Type", CAST_TYPES, kept, had_type)
    restore_menu(ng, "Rail Shape", RAIL_SHAPES, kept_rail, had_rail)
    return ng


def build_crown(b, cast_sd, base, fr, has_o, is_em, v, circle8, p_e, z_top, h_cast, tan_t, depth, n_path, ox, oy):
    """Каст-корона: стенка Wall без прорези; верх на Z Offset у каждого места крапана и на Z Offset - Crown Depth
    посередине между соседними местами (по длине контура). Делается после SubD: у вершины стенки — доля пути
    x между местами по ближайшей точке плотной петли рундиста; z сжимается к низу стенки так, что верх
    опускается на Depth * f(x), и вершина сдвигается вбок на (z' - z) tan T (наружная линия остаётся по Tilt).
    f: tri = 1 - |1 - 2x| (0 у места, 1 посередине), s = tri ** CROWN_POW, дно V скруглено радиусом CROWN_SOFT мм
    по длине контура: f = 1 - h(t) / h(L/2), t = (1 - s) L / 2, h(t) = sqrt(t^2 + r^2) - r.
    Место вершины стенки на петле — по номеру точки пути каста (интерполирован SubD), плотная петля — с
    постоянным числом точек на пролёт пути. Места — те же, что у My_Stone_Prongs (Count и ° Z он пишет на инстанс камня: set_count, set_rotz); без
    крапанов в стеке — верх ровный. Петля: контур — предел петли, Round — окружность, Emerald — восьмиугольник.
    Subdivision 0 — клетка стенки без прорези и без выреза."""
    b.section("Crown")
    cnt = [0]

    def at():
        cnt[0] += 1
        return ox + 180 * (cnt[0] // 14), oy - 150 * (cnt[0] % 14)

    def m(op, a, c=None):
        return b.math(op, a, c, *at())

    # места крапанов — как в My_Stone_Prongs: Round — Count точек через 360 / Count от ° Z (set_count, set_rotz
    # на инстансе камня), Emerald — середины срезов углов, контур — его вершины без рёбер; крапанов нет — ровно
    circ = b.node("GeometryNodeMeshCircle", *at(), fill_type="NONE")
    b.link(v["set_count"], circ.inputs["Vertices"])
    b.link(v["gem_r"], circ.inputs["Radius"])
    r_pts = transform(b, circ.outputs["Mesh"], *at(), rotation=axis_angle(b, (0.0, 0.0, 1.0), v["set_rotz"], *at()))
    quad = index_switch(b, "VECTOR", b.node("GeometryNodeInputIndex", *at()).outputs[0],
                        [(1.0, 1.0, 0.0), (-1.0, 1.0, 0.0), (-1.0, -1.0, 0.0), (1.0, -1.0, 0.0)], *at())
    e_pts = b.node("GeometryNodePoints", *at())
    e_pts.inputs["Count"].default_value = 4
    b.link(b.vmath("MULTIPLY", quad, combine(b, madd(b, v["gem_cx"], -0.5, m("MULTIPLY", v["gem_size"], 0.5), *at()),
                                             madd(b, v["gem_cy"], -0.5, m("MULTIPLY", v["gem_length"], 0.5), *at()),
                                             0.0, *at()), *at()), e_pts.inputs["Position"])
    o_pts = b.node("GeometryNodeMeshToPoints", *at(), mode="VERTICES")
    b.link(base, o_pts.inputs["Mesh"])
    b.link(site_pick(b, base, v["set_count"], *at()), o_pts.inputs["Selection"])
    r_cloud = b.node("GeometryNodeMeshToPoints", *at(), mode="VERTICES")
    b.link(r_pts, r_cloud.inputs["Mesh"])
    sites = b.switch("GEOMETRY", has_o, b.switch("GEOMETRY", is_em, r_cloud.outputs["Points"], e_pts.outputs["Points"],
                                                 *at()), o_pts.outputs["Points"], *at())
    has_sites = icmp(b, "GREATER_THAN", v["set_count"], 0, *at())

    # плотная петля рундиста по ходу против часовой
    # точек на пролёт пути: контур — LIMIT_RES (предел Безье), Round — 45 (окружность 360 от 0°, путь через 45°),
    # Emerald — 50 (восьмиугольник, каждая сторона на 50 частей)
    rc_ = b.node("GeometryNodeCurvePrimitiveCircle", *at(), mode="RADIUS")
    rc_.inputs["Resolution"].default_value = 360
    b.link(v["gem_r"], rc_.inputs["Radius"])
    oc = b.node("GeometryNodeSetPosition", *at())
    b.link(circle8, oc.inputs["Geometry"])
    b.link(p_e, oc.inputs["Position"])
    res = b.node("GeometryNodeSubdivideCurve", *at())
    b.link(oc.outputs["Geometry"], res.inputs["Curve"])
    res.inputs["Cuts"].default_value = 49
    loop_c = b.switch("GEOMETRY", is_em, rc_.outputs["Curve"], res.outputs["Curve"], *at())
    per_span = b.switch("FLOAT", has_o, b.switch("FLOAT", is_em, 45.0, 50.0, *at()), float(LIMIT_RES), *at())
    lp = b.node("GeometryNodeCurveToPoints", *at(), mode="EVALUATED")
    b.link(loop_c, lp.inputs["Curve"])
    dense = b.switch("GEOMETRY", has_o, lp.outputs["Points"], fr["limit"].outputs["Points"], *at())
    # Layout By Count у огранок с контуром и изумруда — те же места, что у My_Stone_Prongs (Round — окружность выше)
    is_round = b.boolean("NOT", b.boolean("OR", has_o, is_em, *at()), None, *at())
    even = count_sites(b, dense, v["set_count"], v["set_rotz"], v["gem_size"], ox - 3000, oy)
    b.section("Crown")
    sites = b.switch("GEOMETRY", b.boolean("AND", v["set_even"], b.boolean("NOT", is_round, None, *at()), *at()), sites, even,
                     *at())
    nd = b.node("GeometryNodeAttributeDomainSize", *at(), component="POINTCLOUD")
    b.link(dense, nd.inputs["Geometry"])
    n_d = nd.outputs["Point Count"]
    pos = b.node("GeometryNodeInputPosition", *at()).outputs[0]
    idx = b.node("GeometryNodeInputIndex", *at()).outputs[0]
    # место -> номер ближайшей точки петли
    near_d = b.node("GeometryNodeSampleNearest", *at(), domain="POINT")
    b.link(dense, near_d.inputs["Geometry"])
    b.link(pos, near_d.inputs["Sample Position"])
    sites = store(b, sites, "_cr_i", "FLOAT", "POINT", near_d.outputs["Index"], *at())
    near_s = b.node("GeometryNodeSampleNearest", *at(), domain="POINT")
    b.link(sites, near_s.inputs["Geometry"])
    b.link(pos, near_s.inputs["Sample Position"])
    s_i = b.node("GeometryNodeSampleIndex", *at(), data_type="FLOAT", domain="POINT")
    b.link(sites, s_i.inputs["Geometry"])
    b.link(attr(b, "_cr_i", "FLOAT", *at()), b.enabled(s_i, "Value"))
    b.link(near_s.outputs["Index"], s_i.inputs["Index"])
    is_site = b.cmp("LESS_THAN", m("ABSOLUTE", m("SUBTRACT", b.enabled_out(s_i, "Value"), idx)), 0.5, *at())
    first = stat(b, sites, attr(b, "_cr_i", "FLOAT", *at()), None, "POINT", "Min", *at())
    # нормаль петли наружу (против часовой: (t_y, -t_x)) — до сортировки
    nxt = m("FLOORED_MODULO", m("ADD", idx, 1.0), n_d)
    prv = m("FLOORED_MODULO", m("SUBTRACT", idx, 1.0), n_d)
    tang = b.vmath("SUBTRACT", b.at_index(pos, nxt, "FLOAT_VECTOR", *at()), b.at_index(pos, prv, "FLOAT_VECTOR", *at()),
                   *at())
    nrm = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", tang, (0.0, 0.0, 1.0), *at()), None, *at())
    dense = store(b, store(b, dense, "_cr_m", "FLOAT", "POINT", is_site, *at()), "_cr_n", "FLOAT_VECTOR", "POINT",
                  nrm, *at())
    dense = store(b, dense, "_cr_o", "FLOAT", "POINT", idx, *at())
    # с первого места по ходу; группы — участки от места до места
    srt = b.node("GeometryNodeSortElements", *at(), domain="POINT")
    b.link(dense, srt.inputs["Geometry"])
    b.link(m("FLOORED_MODULO", m("SUBTRACT", idx, first), n_d), srt.inputs["Sort Weight"])
    dense = srt.outputs["Geometry"]
    e = b.vmath("DISTANCE", pos, b.at_index(pos, m("FLOORED_MODULO", m("ADD", idx, 1.0), n_d), "FLOAT_VECTOR", *at()),
                *at())
    grp = b.node("GeometryNodeAccumulateField", *at(), data_type="FLOAT", domain="POINT")
    b.link(attr(b, "_cr_m", "FLOAT", *at()), grp.inputs["Value"])
    acc = b.node("GeometryNodeAccumulateField", *at(), data_type="FLOAT", domain="POINT")
    b.link(e, acc.inputs["Value"])
    b.link(grp.outputs["Leading"], acc.inputs["Group ID"])
    tot = acc.outputs["Total"]
    x = m("DIVIDE", acc.outputs["Trailing"], tot)
    tri = m("SUBTRACT", 1.0, m("ABSOLUTE", m("SUBTRACT", 1.0, m("MULTIPLY", x, 2.0))))
    sv = m("POWER", tri, CROWN_POW)
    half = m("MULTIPLY", tot, 0.5)

    def soft(t):
        return m("SUBTRACT", m("SQRT", m("ADD", m("MULTIPLY", t, t), CROWN_SOFT * CROWN_SOFT)), CROWN_SOFT)
    shape = m("SUBTRACT", 1.0, m("DIVIDE", soft(m("MULTIPLY", m("SUBTRACT", 1.0, sv), half)), soft(half)))
    dz = b.switch("FLOAT", has_sites, 0.0, m("MULTIPLY", depth, shape), *at())
    dense = store(b, dense, "_cr_dz", "FLOAT", "POINT", dz, *at())
    back = b.node("GeometryNodeSortElements", *at(), domain="POINT")      # обратно в порядок петли
    b.link(dense, back.inputs["Geometry"])
    b.link(attr(b, "_cr_o", "FLOAT", *at()), back.inputs["Sort Weight"])
    dense = back.outputs["Geometry"]

    # стенка: место вершины на петле — по номеру точки пути (интерполирован SubD). Ближайшая точка в плане не
    # годится: внутри митры острого угла она на стороне, а не в углу
    # вектор номера пути интерполирован внутри пролёта k..k+1 линейно: угол phi' от начала пролёта даёт долю
    # t = tan phi' / (sin D + tan phi' (1 - cos D)), D = 2 pi / N
    wv = sep(b, attr(b, "_cqv", "FLOAT_VECTOR", *at()), *at())
    phi = m("FLOORED_MODULO", m("ARCTAN2", wv["Y"], wv["X"]), 2.0 * pi)
    dd = m("DIVIDE", 2.0 * pi, n_path)
    k0 = m("FLOOR", m("DIVIDE", phi, dd))
    tp = m("TANGENT", m("SUBTRACT", phi, m("MULTIPLY", k0, dd)))
    tq = m("DIVIDE", tp, m("ADD", m("SINE", dd), m("MULTIPLY", tp, m("SUBTRACT", 1.0, m("COSINE", dd)))))
    q = m("ADD", k0, tq)
    pick = m("FLOORED_MODULO", m("ROUND", m("MULTIPLY", q, per_span)), n_d)
    pv = sep(b, pos, *at())

    def from_dense(name, dtype):
        n = b.node("GeometryNodeSampleIndex", *at(), data_type=dtype, domain="POINT")
        b.link(dense, n.inputs["Geometry"])
        b.link(attr(b, name, dtype, *at()), b.enabled(n, "Value"))
        b.link(pick, n.inputs["Index"])
        return b.enabled_out(n, "Value")
    z_bot = m("SUBTRACT", z_top, h_cast)
    dz_w = m("MULTIPLY", from_dense("_cr_dz", "FLOAT"), m("DIVIDE", m("SUBTRACT", pv["Z"], z_bot), h_cast))
    shift = m("MULTIPLY", m("MULTIPLY", dz_w, -1.0), tan_t)          # (z' - z) tan T
    n_w = from_dense("_cr_n", "FLOAT_VECTOR")
    # стенка после SubD 2 — 32 вершины по кругу: места и середины между ними не на вершинах, грань не
    # достаёт до высоты. Линейно x4 вдоль и поперёк (поверхность та же), потом сдвиг вершин
    fine = b.node("GeometryNodeSubdivideMesh", *at())
    b.link(cast_sd, fine.inputs["Mesh"])
    fine.inputs["Level"].default_value = CROWN_REFINE
    sp = b.node("GeometryNodeSetPosition", *at())
    b.link(fine.outputs["Mesh"], sp.inputs["Geometry"])
    b.link(b.vmath("ADD", vma(b, n_w, combine(b, shift, shift, 0.0, *at()), pos, *at()),
                   combine(b, 0.0, 0.0, m("MULTIPLY", dz_w, -1.0), *at()), *at()), sp.inputs["Position"])
    # Crown Depth 0 — та же стенка, что Wall без прорези (без измельчения)
    return b.switch("GEOMETRY", b.cmp("GREATER_THAN", depth, 0.0, *at()), cast_sd, sp.outputs["Geometry"], *at())


# --- My_Setting_Bool ---------------------------------------------------------------------------

def build_bool():
    _pr, rc, gc = mods()
    ng, b, gi = begin(BOOL)
    v = read_stone(b, b.g("Geometry"), -200, 2400, ATTRS + [("set_seated", "BOOLEAN")])
    w, ln, set_on, found = v["gem_size"], v["gem_length"], v["set_on"], v["found"]
    # камень уже посажен глухим кастом — своя посадка и оболочка камня не нужны
    enable = b.boolean("AND", found, b.boolean("NOT", v["set_seated"], None, 1000, 2600), 1200, 2600)

    # --- металл (меш) и всё остальное (инстансы — камни — проходят нетронутыми) ---
    b.section("Metal")
    parts = b.node("GeometryNodeSeparateComponents", 0, 0)
    b.link(b.g("Geometry"), parts.inputs["Geometry"])
    metal = parts.outputs["Mesh"]
    rest = join(b, [s for s in parts.outputs if s.name != "Mesh"], 200, -300)
    # острова — отдельные операнды Manifold (перекрытия внутри одного операнда он не склеивает)
    split = b.node("GeometryNodeSplitToInstances", 400, 0, domain="FACE")
    b.link(metal, split.inputs["Geometry"])
    b.link(b.node("GeometryNodeInputMeshIsland", 200, -150).outputs["Island Index"], split.inputs["Group ID"])
    islands = split.outputs["Instances"]
    mbb = b.node("GeometryNodeBoundBox", 200, 200)
    b.link(metal, mbb.inputs["Geometry"])
    metal_top = sep(b, mbb.outputs["Max"], 400, 200)["Z"]

    # --- камень из потока и посадка: Cutter * (W, L, W) или авто-катер; Set — оболочка камня и Cutter
    # ниже рундиста ---
    sz = stone_sz(b, v, -600, -1800)
    stone = stone_mesh(b, b.g("Geometry"), w, ln, sz, 0, -1200)
    seat, set_hull, hull_on = seat_operands(b, stone, w, ln, sz, v["gem_culet"], metal_top, gi("Bool", "Cutter"),
                                            set_on, enable, 1200, -1200)

    # --- общие резаки: BoolObject и объекты BoolCollection — отдельные операнды ---
    b.section("Booleans")
    x0, y0 = 2800, 0
    bool_obj = object_info(b, gi("Bool", "BoolObject"), "RELATIVE", x0, y0 - 900).outputs["Geometry"]
    coll = b.node("GeometryNodeCollectionInfo", x0, y0 - 1100, transform_space="RELATIVE")
    b.link(gi("Bool", "BoolCollection"), coll.inputs["Collection"])
    coll.inputs["Separate Children"].default_value = True
    coll.inputs["Reset Children"].default_value = False
    bools = join(b, [bool_obj, coll.outputs["Instances"]], x0 + 200, y0 - 1000)
    has_bool = has_instances(b, bools, x0 + 200, y0 - 1200)
    # BoolCutter: union островов, посадка, общие резаки
    united = boolean(b, "UNION", None, [islands], x0, y0)
    seated = boolean(b, "DIFFERENCE", united, seat, x0 + 200, y0)
    seated = b.switch("GEOMETRY", has_bool, seated, boolean(b, "DIFFERENCE", seated, [bools], x0 + 400, y0 - 200),
                      x0 + 600, y0)
    # без BoolCutter: каждый остров минус (общие резаки + оболочка камня при Set)
    fe_in = b.node("GeometryNodeForeachGeometryElementInput", x0, y0 - 400)
    fe_out = b.node("GeometryNodeForeachGeometryElementOutput", x0 + 800, y0 - 400)
    fe_in.pair_with_output(fe_out)
    fe_out.domain = "INSTANCE"
    b.link(islands, fe_in.inputs["Geometry"])
    piece = b.node("GeometryNodeRealizeInstances", x0 + 200, y0 - 400)
    b.link(fe_in.outputs["Element"], piece.inputs["Geometry"])
    b.link(boolean(b, "DIFFERENCE", piece.outputs["Geometry"], [bools, set_hull], x0 + 400, y0 - 400),
           fe_out.inputs["Generation_0"])
    cuts = b.boolean("OR", has_bool, hull_on, x0 + 600, y0 - 700)
    apart = b.switch("GEOMETRY", cuts, metal, fe_out.outputs["Generation_0"], x0 + 1000, y0 - 400)
    bool_cutter = gi("Bool", "BoolCutter")
    result = b.switch("GEOMETRY", bool_cutter, apart, seated, x0 + 1200, y0)
    # катер — использованные операнды посадки
    used = b.switch("GEOMETRY", bool_cutter, set_hull, join(b, seat, x0 + 1000, y0 - 900), x0 + 1200, y0 - 900)
    result = join(b, [result, gate(b, gi("Bool", "ShowCutter"), used, x0 + 1400, y0 - 900)], x0 + 1600, y0)

    # --- выход: сглаживание, Realize All, остальное (камни) — последним ---
    b.section("Output")
    x0 = 4600
    result = smooth(b, result, gi(None, "Smooth"), x0, 0)
    realize = b.node("GeometryNodeRealizeInstances", x0 + 600, 0)
    b.link(result, realize.inputs["Geometry"])
    b.link(gi(None, "Realize All"), realize.inputs["Realize All"])
    realize.inputs["Depth"].default_value = 2
    out = join(b, [realize.outputs["Geometry"], rest], x0 + 800, 0)
    # клетка (Subdivision 0) — всё как пришло
    cage = b.boolean("AND", found, icmp(b, "EQUAL", v["set_subdiv"], 0, x0 + 800, 300), x0 + 1000, 300)
    out = b.switch("GEOMETRY", cage, out, b.g("Geometry"), x0 + 1200, 0)
    return finish(b, ng, out, x0 + 1400)


def build_all():
    return [build_stone(), build_prongs(), build_cast(), build_bool()]


# --- My_Stone_Cutter ---------------------------------------------------------------------------

def build_cutter():
    """Катер посадки по контуру огранки, на отдельном объекте (Stones — объект со стеком My_Stone; пуст — камень
    из своего потока). Сечение — контур рундиста (встроенный Outline <Cut> или свой из потока), предел петли
    в мм. Три части, Manifold Union в одно тело (вместе — шесть колец катера-шаблона под глухую закрепку):
        шахта и рундист — труба по контуру: шахта (Handle) с выносом Girdle Offset + Handle Offset от площадки +
            Handle Top до Girdle Top + Handle Bottom (Handle Bottom > 0 — от рундиста к шахте конус,
            0 — ступенька), рундист с выносом Girdle Offset от Girdle Top до -Girdle Bottom - Seat Depth;
        отверстие (Hole) — контур * Hole Size % от низа рундиста - Hole Top до калетты - Seat Depth - Hole Bottom:
            Hole Top = 0 — своя труба от низа рундиста (полка); Hole Top > 0 — продолжение трубы рундиста,
            от рундиста к отверстию конус (своей трубы нет: совпавшие торцы двух труб дают вырожденные рёбра);
        посадка — сам камень (W, L, Height), шире на Girdle Offset с каждой стороны, ниже на Seat Depth: повторяет
            павильон любой огранки (у ступенчатых калетта — линия, у кушона павильон выпуклый); грани рундиста
            камня, где контур рундиста проходит внутри них (кушон, до 0.05 мм), выступают из полосы рундиста.
    Stones Collection — катеры всех камней коллекции одним объектом, значения общие: каждый объект коллекции
        (Collection Info, Separate Children, Relative) — источник, как Stones; объекты без камня пропускаются.
        Источники — инстансы (свой поток или Stones — один, матрица — перенос в свои координаты), катер каждого
        строится в цикле For Each Element в координатах своего камня: инстанс без матрицы раскрывается на один
        уровень (Realize, Depth 1 — камень остаётся инстансом с атрибутами). Несколько катеров — одно тело:
        Manifold Union, каждый инстанс — отдельный операнд (перекрытие катеров соседних камней склеивается);
        один катер выходит как есть (повторный Union сдвигает вырожденные рёбра, объём тот же)."""
    ng, b, gi = begin(CUTTER)
    move_after(ng, "Stones Collection", "Stones")
    move_in_panel(ng, "Hole Top", "Hole Size")
    one, use_obj = stone_source(b, gi, -3000, 2400)
    b.section("Stone Sources")
    x0, y0 = -2200, 2400
    g2i = b.node("GeometryNodeGeometryToInstance", x0, y0)
    b.link(one, g2i.inputs["Geometry"])
    placed = b.node("GeometryNodeSetInstanceTransform", x0 + 200, y0 - 200)
    b.link(g2i.outputs["Instances"], placed.inputs["Instances"])
    b.link(object_info(b, gi(None, "Stones"), "RELATIVE", x0, y0 - 400).outputs["Transform"], placed.inputs["Transform"])
    coll = b.node("GeometryNodeCollectionInfo", x0 + 200, y0 - 700, transform_space="RELATIVE")
    b.link(gi(None, "Stones Collection"), coll.inputs["Collection"])
    coll.inputs["Separate Children"].default_value = True
    coll.inputs["Reset Children"].default_value = False
    sources = join(b, [b.switch("GEOMETRY", use_obj, g2i.outputs["Instances"], placed.outputs["Instances"], x0 + 400, y0),
                       coll.outputs["Instances"]], x0 + 600, y0)
    b.section("Each Stone")
    fe_in = b.node("GeometryNodeForeachGeometryElementInput", x0 + 1000, y0)
    fe_out = b.node("GeometryNodeForeachGeometryElementOutput", 8200, 0)
    fe_in.pair_with_output(fe_out)
    fe_out.domain = "INSTANCE"
    fe_out.input_items.new("MATRIX", "Transform")
    b.link(sources, fe_in.inputs["Geometry"])
    b.link(b.node("GeometryNodeInstanceTransform", x0 + 800, y0 - 200).outputs["Transform"], fe_in.inputs["Transform"])
    local = b.node("GeometryNodeSetInstanceTransform", x0 + 1200, y0)     # Transform не подключён — единичная
    b.link(fe_in.outputs["Element"], local.inputs["Instances"])
    opened = b.node("GeometryNodeRealizeInstances", x0 + 1400, y0)
    b.link(local.outputs["Instances"], opened.inputs["Geometry"])
    opened.inputs["Realize All"].default_value = False
    opened.inputs["Depth"].default_value = 1        # 0 не раскрывает ничего (замер)
    src = opened.outputs["Geometry"]
    b.frame = None
    v = read_stone(b, src, 200, 2400)
    w, ln = v["gem_size"], v["gem_length"]
    # --- контур: свой из потока (носитель контура) или встроенный по огранке ---
    own, has_o = outline_mesh(b, src, w, ln, 0, -2000)
    b.section("Outline")
    raw = object_info(b, by_cut(b, v["gem_cut"], [builtin_outline(c.upper(), force=True) for c in CUTS], 0, -3000),
                      "ORIGINAL", 200, -3000, instance=False).outputs["Geometry"]
    # изумруд (носителя контура нет): концы скосов петли — по gem_cx / gem_cy камня (Corner у My_Stone)
    pe = sep(b, b.node("GeometryNodeInputPosition", 0, -3400).outputs[0], 200, -3400)
    ex, ey = b.math("ABSOLUTE", pe["X"], None, 400, -3400), b.math("ABSOLUTE", pe["Y"], None, 400, -3550)
    nx = b.switch("FLOAT", b.cmp("GREATER_EQUAL", ey, 0.5 - EPS, 600, -3400), ex,
                  b.math("SUBTRACT", 0.5, b.math("DIVIDE", v["gem_cx"], w, 600, -3700), 800, -3700), 800, -3400)
    ny = b.switch("FLOAT", b.cmp("GREATER_EQUAL", ex, 0.5 - EPS, 600, -3550), ey,
                  b.math("SUBTRACT", 0.5, b.math("DIVIDE", v["gem_cy"], ln, 600, -3850), 800, -3850), 800, -3550)
    em_sp = b.node("GeometryNodeSetPosition", 1000, -3000)
    b.link(raw, em_sp.inputs["Geometry"])
    b.link(combine(b, b.math("MULTIPLY", b.math("SIGN", pe["X"], None, 600, -4000), nx, 1000, -3400),
                   b.math("MULTIPLY", b.math("SIGN", pe["Y"], None, 600, -4150), ny, 1000, -3550), pe["Z"], 1000, -3700),
           em_sp.inputs["Position"])
    raw = b.switch("GEOMETRY", icmp(b, "EQUAL", v["gem_cut"], CUTS.index("Emerald"), 1000, -2800), raw,
                   em_sp.outputs["Geometry"], 1200, -3000)
    builtin = transform(b, raw, 1400, -3000, scale=combine(b, w, ln, 1.0, 1200, -3200))
    base = b.switch("GEOMETRY", has_o, builtin, own, 1200, -2400)
    fr = outline_loop(b, base, 1400, -2400)
    b.section("Section")
    x0, y0 = 4600, -2400
    poly = b.node("GeometryNodeResampleCurve", x0, y0)
    poly.inputs["Mode"].default_value = "Evaluated"
    b.link(fr["curve"], poly.inputs["Curve"])
    pos = b.node("GeometryNodeInputPosition", x0, y0 - 300).outputs[0]
    nb = []
    for i, step in enumerate((1, -1)):
        n = b.node("GeometryNodeOffsetPointInCurve", x0, y0 - 450 - 150 * i)
        n.inputs["Offset"].default_value = step
        nb.append(b.at_index(pos, n.outputs["Point Index"], "FLOAT_VECTOR", x0 + 200, y0 - 450 - 150 * i))
    normal = b.vmath("NORMALIZE", b.vmath("CROSS_PRODUCT", b.vmath("SUBTRACT", nb[0], nb[1], x0 + 400, y0 - 450),
                                          (0.0, 0.0, 1.0), x0 + 600, y0 - 450), None, x0 + 800, y0 - 450)
    section = store(b, store(b, poly.outputs["Curve"], "_ct_p", "FLOAT_VECTOR", "POINT", pos, x0 + 400, y0),
                    "_ct_b", "FLOAT_VECTOR", "POINT", normal, x0 + 1000, y0)

    # --- высоты колец ---
    b.section("Rings")
    x0, y0 = 0, 1200
    go, gt, gb = gi("Girdle", "Girdle Offset"), gi("Girdle", "Girdle Top"), gi("Girdle", "Girdle Bottom")
    sd = gi("Seat", "Seat Depth")
    hole_on, handle_on = gi("Hole", "Hole"), gi("Handle", "Handle")
    hs = b.math("DIVIDE", gi("Hole", "Hole Size"), 100.0, x0, y0 - 600)
    culet = v["gem_culet"]
    z_gb = b.math("SUBTRACT", b.math("MULTIPLY", gb, -1.0, x0, y0 - 800), sd, x0 + 200, y0 - 800)
    z_ht = b.math("SUBTRACT", z_gb, gi("Hole", "Hole Top"), x0 + 400, y0 - 850)
    z_hb = b.math("MINIMUM", b.math("SUBTRACT", b.math("SUBTRACT", culet, sd, x0 + 400, y0 - 1000),
                                     gi("Hole", "Hole Bottom"), x0 + 600, y0 - 1000),
                  b.math("SUBTRACT", z_ht, 0.01, x0 + 600, y0 - 1150), x0 + 800, y0 - 1000)
    d_h = b.math("ADD", go, gi("Handle", "Handle Offset"), x0, y0 - 200)
    z_hd = b.math("ADD", gt, gi("Handle", "Handle Bottom"), x0, y0 - 300)
    z_top = b.math("MAXIMUM", b.math("ADD", v["gem_table"], gi("Handle", "Handle Top"), x0, y0 - 400),
                   b.math("ADD", z_hd, 0.01, x0 + 200, y0 - 500), x0 + 400, y0 - 400)
    # Handle выкл — кольца шахты на верхнем кольце рундиста (сливаются)
    d_h = b.switch("FLOAT", handle_on, go, d_h, x0 + 600, y0 - 200)
    z_hd = b.switch("FLOAT", handle_on, gt, z_hd, x0 + 600, y0 - 300)
    z_top = b.switch("FLOAT", handle_on, gt, z_top, x0 + 600, y0 - 400)
    # конус (Hole Top > 0): отверстие — два нижних кольца трубы рундиста; без конуса они на нижнем кольце
    # рундиста (сливаются), отверстие — своя труба
    cone = b.boolean("AND", hole_on, b.cmp("GREATER_THAN", gi("Hole", "Hole Top"), 0.0, x0 + 800, y0 - 700),
                     x0 + 1000, y0 - 700)
    plain = b.boolean("AND", hole_on, b.boolean("NOT", cone, None, x0 + 1200, y0 - 700), x0 + 1400, y0 - 700)
    s_o = b.switch("FLOAT", cone, 1.0, hs, x0 + 1200, y0 - 500)
    d_o = b.switch("FLOAT", cone, go, 0.0, x0 + 1200, y0 - 600)
    z_o1 = b.switch("FLOAT", cone, z_gb, z_ht, x0 + 1200, y0 - 850)
    z_o2 = b.switch("FLOAT", cone, z_gb, z_hb, x0 + 1200, y0 - 1000)
    b.frame = None

    def tube(rings, x, y):
        """Труба по сечению-контуру: кольца (s, d, z) сверху вниз, торцы закрыты, грани наружу."""
        b.section("Tube")
        line = b.node("GeometryNodeMeshLine", x, y)
        line.inputs["Count"].default_value = len(rings)
        line.inputs["Offset"].default_value = (0.0, 0.0, -1.0)
        path = b.node("GeometryNodeMeshToCurve", x + 200, y)
        b.link(line.outputs["Mesh"], path.inputs["Mesh"])
        k = b.node("GeometryNodeInputIndex", x, y - 300).outputs[0]
        path_c = path.outputs["Curve"]
        for i, name in enumerate(("_ct_s", "_ct_d", "_ct_z")):
            path_c = store(b, path_c, name, "FLOAT", "POINT",
                           index_switch(b, "FLOAT", k, [r[i] for r in rings], x + 200, y - 300 - 200 * i),
                           x + 400 + 200 * i, y)
        c2m = b.node("GeometryNodeCurveToMesh", x + 1200, y)
        b.link(path_c, c2m.inputs["Curve"])
        b.link(section, c2m.inputs["Profile Curve"])
        c2m.inputs["Fill Caps"].default_value = True
        sv = attr(b, "_ct_s", "FLOAT", x + 1200, y - 300)
        dv = attr(b, "_ct_d", "FLOAT", x + 1200, y - 450)
        place = b.node("GeometryNodeSetPosition", x + 1800, y)
        b.link(c2m.outputs["Mesh"], place.inputs["Geometry"])
        b.link(b.vmath("ADD", vma(b, attr(b, "_ct_b", "FLOAT_VECTOR", x + 1200, y - 600),
                                  combine(b, dv, dv, dv, x + 1400, y - 450),
                                  b.vmath("SCALE", attr(b, "_ct_p", "FLOAT_VECTOR", x + 1200, y - 750), sv,
                                          x + 1400, y - 750), x + 1600, y - 600),
                       combine(b, 0.0, 0.0, attr(b, "_ct_z", "FLOAT", x + 1200, y - 900), x + 1600, y - 900),
                       x + 1800, y - 600), place.inputs["Position"])
        # кольца сверху вниз, сечение против часовой — грани внутрь: развернуть
        flip = b.node("GeometryNodeFlipFaces", x + 2000, y)
        b.link(place.outputs["Geometry"], flip.inputs["Mesh"])
        merge = b.node("GeometryNodeMergeByDistance", x + 2200, y)
        b.link(flip.outputs["Mesh"], merge.inputs["Geometry"])
        merge.inputs["Distance"].default_value = 1e-5
        return merge.outputs["Geometry"]

    # шахта и рундист; отверстие — от низа рундиста (перекрывает посадку) до калетты - Hole Bottom
    prism = tube([(1.0, d_h, z_top), (1.0, d_h, z_hd), (1.0, go, gt), (1.0, go, z_gb), (s_o, d_o, z_o1),
                  (s_o, d_o, z_o2)], 2000, 1200)
    hole = gate(b, plain, tube([(hs, 0.0, z_gb), (hs, 0.0, z_hb)], 2000, -400), 4600, -400)
    # посадка — сам камень: шире на Girdle Offset по XY, ниже на Seat Depth
    stone = stone_mesh(b, src, w, ln, stone_sz(b, v, 0, -4600), 400, -4400)
    b.section("Seat")
    x0, y0 = 1800, -4400
    # с конусом камень на SEAT_IN уже трубы: рундист камня не совпадает с её стенкой (иначе вырожденные рёбра)
    go_s = b.switch("FLOAT", cone, go, b.math("SUBTRACT", go, SEAT_IN, x0 - 400, y0 - 200), x0 - 200, y0 - 200)
    grow = combine(b, b.math("DIVIDE", madd(b, go_s, 2.0, w, x0, y0 - 200), w, x0 + 200, y0 - 200),
                   b.math("DIVIDE", madd(b, go_s, 2.0, ln, x0, y0 - 350), ln, x0 + 200, y0 - 350), 1.0, x0 + 400, y0 - 200)
    seat = transform(b, stone, x0 + 600, y0, scale=grow,
                     translation=combine(b, 0.0, 0.0, b.math("MULTIPLY", sd, -1.0, x0 + 400, y0 - 500), x0 + 600, y0 - 500))
    # одно замкнутое тело: Manifold Union трёх частей
    b.section("Cutter")
    x0, y0 = 6400, 0
    united = boolean(b, "UNION", None, [prism, seat, hole], x0, y0)
    clean = b.node("GeometryNodeRemoveAttribute", x0 + 1000, y0)
    clean.inputs["Pattern Mode"].default_value = "Wildcard"
    clean.inputs["Name"].default_value = "_ct_*"
    b.link(united, clean.inputs["Geometry"])
    # катер — инстанс с матрицей своего камня; объект без камня — ничего
    inst = b.node("GeometryNodeGeometryToInstance", x0 + 1200, y0)
    b.link(clean.outputs["Geometry"], inst.inputs["Geometry"])
    moved = b.node("GeometryNodeSetInstanceTransform", x0 + 1400, y0)
    b.link(inst.outputs["Instances"], moved.inputs["Instances"])
    b.link(fe_in.outputs["Transform"], moved.inputs["Transform"])
    b.link(gate(b, v["found"], moved.outputs["Instances"], x0 + 1600, y0), fe_out.inputs["Generation_0"])
    b.frame = None
    # один катер — как есть (Realize); несколько — одно тело
    cutters = fe_out.outputs["Generation_0"]
    count = b.node("GeometryNodeAttributeDomainSize", 8400, -300, component="INSTANCES")
    b.link(cutters, count.inputs["Geometry"])
    alone = b.node("GeometryNodeRealizeInstances", 8400, 0)
    b.link(cutters, alone.inputs["Geometry"])
    geo = b.switch("GEOMETRY", icmp(b, "GREATER_THAN", count.outputs["Instance Count"], 1, 8600, -300),
                   alone.outputs["Geometry"], boolean(b, "UNION", None, [cutters], 8600, -500), 8800, 0)
    return finish(b, ng, geo, 9000)


# --- объект со стеком --------------------------------------------------------------------------

def setup(cut, width=None, length=None, diam=None, cutter=None, name=None, cast_type=None):
    """Объект '<Cut> Setting' с четырьмя модификаторами по порядку. У нового модификатора My_Stone —
    Cut и Diam (не задан — камень-единица unit_stone); width, length, diam, cutter, cast_type (Wall / Bezel /
    Basket) — когда заданы. Остальные значения существующих модификаторов не меняются."""
    _pr, rc, gc = mods()
    cut = cut.title()
    groups = dict(zip(ORDER, build_all()))
    name = name or "%s Setting" % cut
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.meshes.new(name))
        bpy.context.scene.collection.objects.link(ob)
    new = set()
    for gname in ORDER:
        if not any(m.type == "NODES" and m.node_group == groups[gname] for m in ob.modifiers):
            md = ob.modifiers.new(gname, "NODES")
            md.node_group = groups[gname]
            new.add(gname)

    def put(gname, key, value):
        md = next(m for m in ob.modifiers if m.type == "NODES" and m.node_group == groups[gname])
        getattr(md.properties.inputs, rc.socket_keys(groups[gname])[key]).value = value

    if STONE in new:
        put(STONE, (None, "Cut"), cut)
        if diam is None:
            diam = taper_objects()[0] if cut == "Taper" else gc.unit_stone(cut.upper())
        if cut == "Emerald" and width is not None and length is None:
            spec = gc.load_module("gem_cast_gems", gc.GEMS_PATH)._CUT_SPECS["EMERALD"]
            length = width * spec.base_length / spec.base_width
    for gname, key, value in ((STONE, (None, "Diam"), diam), (STONE, ("Stone", "Width"), width),
                              (STONE, ("Stone", "Length"), length), (BOOL, ("Bool", "Cutter"), cutter)):
        if value is not None:
            put(gname, key, bpy.data.objects[value] if isinstance(value, str) else value)
    if cast_type:
        put(CAST, (None, "Type"), cast_type.title())
    ob.update_tag()
    print("Stone setting '%s' set up" % ob.name)
    return ob


def main():
    build_all()
    build_cutter()


if __name__ == "__main__":
    main()
