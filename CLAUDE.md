# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Назначение

Ассистент Владимира по **параметрическому ювелирному моделированию в Blender 5.2**
через MCP-мост (аддон `lab_blender_org/mcp`, TCP localhost:9876) и разработке его аддонов.
Основной инструмент — Geometry Nodes + bpy. Стиль работы Владимира — узлы,
повторяемые параметрические сетапы (раскладка камней по кривой, касты, крапана).

Язык общения — русский. Комментарии в коде можно на русском. print — на английском.

# Критические правила (выстраданы)

1. **СОХРАНЯЙ .blend после структурных изменений нод.**
   Несохранённые node groups теряются при обрыве MCP / перезапуске Blender
   (так пропала рабочая группа `Gems List on Curve`).
   Исключение: файлы клиентской библиотеки (Google Drive, `Rafael3dModels.library`) —
   сохранять только после подтверждения Владимира.

2. **ВСЕГДА сохраняй исходники.** Код, который гоняешь инлайн через
   `execute_blender_code`, живёт только в транскрипте и теряется. Сборку/правку
   графа дублируй в идемпотентный `.py` (комментарии на русском, print на английском).
   Корень репозитория и `local/` в git **не попадают** (см. «Репозиторий»): сборщик GN-группы
   клади в `tools/nodes/`, тест — в `tools/tests/`, разовый скрипт под заказ — в `local/orders/`.

3. **MCP может отвалиться посреди серии вызовов** ("No such tool available", таймаут).
   Не гадать. Дождаться переподключения → ToolSearch
   `select:mcp__Blender__execute_blender_code,...` → продолжить.
   Таймаут без ошибки соединения — проверить, кто слушает порт: `lsof -nP -iTCP:9876`.
   UART-MCP демон (`DocumentsOffline/GitHub/UART-MCP/uart_daemon.py`) тоже занимает 9876,
   тогда аддон MCP в Blender уходит на 9877 и клиент до него не достаёт.

4. **Не трогать рабочие объекты без подтверждения** (`Diams` с `My_Gems_On_Curve`,
   `SampleGem`, касты). Эксперименты — на копиях: `obj.copy()` во временную коллекцию,
   для правки графа — `node_group.copy()`; после проверки всё временное удалить.

5. **Инспектируй граф ПЕРЕД правкой**, не предполагай структуру.
   Результат проверяй замером (позиции инстансов, eval-меш) и рендером/скриншотом.

# Репозиторий и установка аддонов

Рабочая копия: `~/GitHub/BlenderJewelryAddons` = `github.com/vladimirdyskin/BlenderJewelryAddons`
(публичный). На всех Mac одинаково, Blender грузит аддоны прямо из неё.
Старая папка `~/Documents/Blender/ClaudeHelp` (Mac mini) больше не используется.
`.gitignore` — белый список: в git только `tools/`, `parametric_gems/`, `jewel_tools/`,
`pretty_ruler_overlay/`, `jewelry_suite/`, `README.md`, `LICENSE.md`, `CLAUDE.md`.
Вне git: `local/orders/` (скрипты под заказы), `local/old/` (старые разовые), `dist/`, `AGENTS.md`.
`tools/`: `nodes/` сборщики GN, `jewel/` jewel.py, `tests/`, `dev/` отладка; в корне `tools/` — установка и упаковка.
Карта «что для чего» — README.md (по-русски); при добавлении панели/группы обновлять его.

- **Jewelry Suite** (extension, id `jewelry_suite`): папка `jewelry_suite/` собрана из
  относительных симлинков на модули `jewel_tools/`, `parametric_gems/`, `pretty_ruler_overlay/`.
  Вкладка Jewelry: группы Gems / Setting / Modeling / Pretty Ruler / Output (`jewel_tools/ui_panel.py`);
  панель модуля подсаживается в группу таблицей `_LAYOUT` в `jewelry_suite/__init__.py`, не через
  `bl_parent_id` в самом модуле (модули должны регистрироваться и по отдельности).
  Новый модуль: файл в `jewel_tools/` + симлинк в `jewelry_suite/` + запись в `_MODULES`
  (`jewelry_suite/__init__.py`) + в список `SUITE_SUBMODULES` в `tools/enable_jewelry_suite_live.py`.
  Перезагрузка в открытом Blender: прогнать `tools/enable_jewelry_suite_live.py` через MCP.
- **iJewel WebGI Exporter** — отдельный приватный репозиторий `BlenderIJewel`,
  legacy-аддон (`bl_info`), клон `~/GitHub/BlenderIJewel` (рядом с этим репозиторием).
- **Подключение к Blender — симлинками**, обновление — ручным pull:
  - `extensions/user_default/jewelry_suite` → `<клон>/jewelry_suite`
  - `scripts/addons/BlenderIJewel` → `<клон BlenderIJewel>`
  - Новый Mac: `tools/setup_mac.sh` (клоны, симлинки для всех Blender 5.2+, включение аддонов).
    Blender не в `/Applications` (Mac mini: `/Volumes/DataEx/Application/Blender.app`) —
    запускать с `BLENDER=<...>/Blender.app/Contents/MacOS/Blender`.
  - Обновить: `tools/sync.sh ~/GitHub/BlenderJewelryAddons ~/GitHub/BlenderIJewel` (`pull --ff-only`,
    репозиторий с локальными правками пропускается). Потом в Blender Reload Scripts.

# Запуск скриптов

Сборки нет — набор bpy-скриптов. Каждый файл идемпотентен. Способы прогона:
- Через MCP: `execute_blender_code` с `exec(open("<abs path>").read(), ns)` и вызовом `main()` /
  нужной функции из `ns`.
- Вручную: Text Editor Blender → Run Script.
- Тесты аддонов: `tools/tests/test_*.py` (запуск в Blender).

# Blender 5.2: грабли API (проверено эмпирически)

- **Входы GN-модификатора**: `md["Socket_N"] = v` больше не работает (TypeError про IDProperties).
  Правильно: `md.properties.inputs.Socket_N.value = v` (там же `.type`, `.attribute_name`).
  `md.properties.inputs` не итерируется — идентификаторы брать из `ng.interface.items_tree`.
  После смены входа — `obj.update_tag()`, иначе depsgraph не пересчитает.
- `obj.modifiers.move(...)` делает прежнюю python-ссылку на модификатор невалидной — перезапросить.
- **Capture Attribute**: первым идёт сокет `Selection` — подключать items по имени, не по индексу.
- **Compare** и др. с одноимёнными сокетами под разные типы (A/B) — брать активный (`s.enabled`).
- **Domain Size** по умолчанию считает `MESH`; для точек кривой — `component = "CURVE"`.
- **Object Info** с `As Instance` даёт инстанс — Bounding Box по нему пустой.
- **Extrude Mesh (FACES)** удаляет исходные грани; для замкнутого тела — Flip Faces → Join → Merge.
- **Поля пересчитываются в контексте узла-потребителя**: значение от `Spline Length`, переданное
  после Trim в Resample, считается уже по обрезанной кривой. Фиксировать через Capture Attribute.
- **Blender на macOS не смотрит на `$HOME`** для папки настроек. Изолированный запуск —
  `BLENDER_USER_RESOURCES=<папка>/5.2` (иначе фоновый Blender пишет в настоящие настройки).
- **OpenImageIO в Blender собран без FreeType** (`render_text` не работает) — текст в PNG
  рисовать через `blf` + `gpu.types.GPUOffScreen`.
- **Инстанс с отрицательным масштабом** (зеркало, det < 0): после Realize Instances или переноса
  `inst.object.data` по `matrix_world` грани вывернуты (объём −1) — Flip Faces /
  `bmesh.ops.reverse_faces`, иначе Boolean выбрасывает копию как дыру.
- **Mesh Boolean, Manifold**: перекрытия внутри одного меша не склеивает (261 оболочка) — острова
  через Split to Instances, каждый отдельным операндом; незамкнутый вход — молча пустой результат.
  Одно тело и в union, и в difference (совпадающие грани) — обрывки стенок нулевой толщины:
  объём их не видит, проверять глазами (Face Orientation).
- **Ассет через меню Add Modifier** (`object.modifier_add_node_group`) дописывает зависимости
  (SampleGem и пр.) без коллекции — импорт без сцены; перетаскивание из Asset Browser на объект
  в 3D-виде кладёт их в активную коллекцию. В 5.0 убран импорт «Append (Reuse Data)».
- **Ссылка модификатора на объект** (Boolean → Object) не считается пользователем: объект без
  коллекции с такой ссылкой пропадает при сохранении.
- `evaluated_geometry()` держать в переменной, пока читаешь `instances_pointcloud()`
  (иначе ReferenceError). Python-обёртки коллекций `bpy.data.*` новые при каждом обращении —
  сравнивать их через `id()` нельзя.
- **`session_uid` у вычисленной копии (evaluated ID) всегда 0** — ключом кэша брать `ob.original.session_uid`.
  Объекты в `instance_references()` — вычисленные. Камни My_Stone внутри коллекции у `My Instance Face` лежат
  на 3–4 уровня ниже: атрибут `gem_r` искать рекурсивно (`jewel_tools/jc_gem_instances.py`).
- **Remove Attribute и Merge by Distance после Instance on Points** заходят во вложенную геометрию
  и превращают ссылку на объект (Object Info As Instance) в копию его меша: в depsgraph
  `instance_object` становится сам инстансер, и JewelCraft (Gem Map, Design Report —
  `lib/asset.py` `iter_gems`, ищет `"gem"` у исходного объекта) камни не видит. Атрибуты чистить
  на точках до инстансов; Merge by Distance — только по мешу (Separate Components), как в
  `local/orders/z180_merge_mesh_only_patch.py`. Transform Geometry ссылку не ломает.
  Так же ломают (замерено): Set Material на камне, Delete Geometry (внутри `LB_Switch Geometry` —
  для камня обычный Switch), модификатор `Smooth by Angle` после GN с камнями (Set Shade Smooth).
  Realize Instances — только на металл, камень присоединять после.
- **Смена `md.node_group`** на модификаторе (даже на копию группы и обратно) сбрасывает часть
  входов. Сверять «до/после» на копии объекта, не на рабочих модификаторах.
- **Menu Switch при пересборке** (`nodes.clear()` + новый узел) даёт пунктам меню новые внутренние
  id, а модификатор хранит id — режим на модификаторах сам меняется на другой. Значение
  (`md.properties.inputs.<id>.value` — строка с именем пункта) запоминать до пересборки и
  возвращать после, как в `tools/nodes/gn_magen_david_build.py`.

# Технические заметки по MCP

- `execute_blender_code`: возвращать данные через dict с именем `result`.
- Скриншот/рендер: лимит размера ~200000.
- Background-режим: `blender --background file.blend --command blender_mcp`.
- Перед чтением вычисленных свойств (eval-меш, матрицы, инстансы) — обновить depsgraph.
- Документация бандла MCP: `.../blender-mcp/blmcp/data/manual` и `data/api` (RST).

# Рабочие принципы

- Сначала покажи что хочешь сделать — потом делай.
- Минимализм: минимум нод/кода под задачу, ничего спекулятивного.
- Точечные изменения: трогай только нужное, не «улучшай» соседнее.
- Не догадывайся — документация и замер.
- Работаем поэтапно вместе.

# Сделанное в сценах

- `tools/nodes/gn_exact_spacing_patch.py` — патч группы `My_Gems_On_Curve`: тумблер Exact Spacing
  (точный зазор, ряд центрируется), длина камня вдоль кривой по bbox X исходника
  (багеты), исправленная чётность точек (не теряется камень), слияние крайних крапанов
  у шва замкнутой кривой, исправленный Prong at End. Узлы патча с префиксом `ES `.
- `tools/nodes/gn_prong_tilt_patch.py` — вход `Prong Tilt` в `My_Gems_On_Curve`: наклон крапанов
  к камням (+) / наружу (−) вокруг их origin; 2-Prong зеркально, 4-Prong к центру камня.
  Подгруппа `Prong Lean`, узлы `PT `. Заодно убран двойной Prong Scale XY в 4-Prong.
- `tools/nodes/gn_tidy_gems_on_curve.py` — раскладка `My_Gems_On_Curve` по фреймам (новые `TD `),
  удалён вход Stone Material (камни — инстансы `SampleGem` для JewelCraft, Set Material
  на инстансы не действует). Порядок перезапуска: Exact Spacing → Prong Tilt → Boolean → Tidy;
  Tidy нужен открытый редактор нод с группой (размеры узлов есть только после отрисовки).
- `tools/nodes/gn_boolean_patch.py` — панель Boolean в `My_Gems_On_Curve`: `Boolean Object` вычитается
  из крапанов и кастов после зеркала, камни не режутся и остаются инстансами. В меш уходят
  только задетые копии (сфера по Instance Bounds), остальные — инстансы (экспорт iJewel
  переиспользует их меш: 67 KB против 879 KB при Realize). Узлы `BO `. Решатель Exact +
  Self Intersection; `Fast Solver` = Manifold (в ~50 раз быстрее), но на незамкнутом теле
  молча удаляет задетые копии. Realize у инстанса с отрицательным масштабом выворачивает
  грани — после Realize зеркальных копий нужен Flip Faces.
- **Мастер-версия `My_Gems_On_Curve`** — ассет (каталог «MyAsset») в
  `~/Library/Mobile Documents/com~apple~CloudDocs/Documents/Blender/AssetLibrary/MyAssets.blend`
  (библиотека «User Library»); там же `My_Gems_On_CurvePrev` — старая версия.
  В каждом кольце своя копия группы, правки сами не расходятся. Старую копию в кольце
  обновлять скриптами по порядку (Exact Spacing → Prong Tilt → Boolean → Tidy) на её же группе, а не
  append из другого кольца: в `Ring5Diams.blend` в группу добавлены Mesh Boolean по объекту
  `Vert` этого кольца. После обновления сверить камни/крапаны: исправленная чётность может
  добавить камень — прежнюю раскладку возвращает Spacing побольше.
- **Новая связка вместо `My_Gems_On_Curve`**: камни, крапана, катеры и просвет — отдельные группы.
  Скрипты пересобирают узлы целиком, сокеты только добавляют (новый вход встаёт в конец панели,
  значения на модификаторах не сбрасываются; убрать сокет — вручную, `ng.interface.remove`).
  Порядок прогонки: gems_curve → prongs → cutters → channel.
  - `tools/nodes/gn_gems_curve_build.py` — `My_Gems_Curve` (+ подгруппа `Gems Curve Mirror`): только
    камни по кривой, зеркало без дублей на оси (камень, пересекающий ось, один и стоит на оси).
    Auto Size: размер по радиусу точки кривой (Alt+S), Map Range `Curve R` → `Stone ø`,
    к ближайшему `Stone ø Step`. Раскладка в Repeat Zone: центр следующего = S + R + Spacing + r,
    зазор от края до края точный при разных размерах, остаток поровну на зазоры, крайние камни
    на концах кривой. Атрибуты на инстансах: `gem_order`, `gem_up`, `gem_along`, `gem_r`,
    `gem_size`, `gem_mirror` — по ним работают две другие группы; камнем считается инстанс
    с `gem_r` > 0 (у крапанов в том же стеке после Join `gem_*` = 0). Realize — только если
    дальше нет `My_Prongs`.
  - `tools/nodes/gn_prongs_build.py` — `My_Prongs`, модификатор после `My_Gems_Curve` или на отдельном
    объекте (вход `Stones` — кривая с камнями, перенос как в `My_Gem_Cutters`; `Show Stones`
    тогда пропускает только свою геометрию): крапана в зазорах (соседи — по `Max Gap`),
    `Prong at Start/End`. `Scale by Stone`: размеры и отступы заданы для
    камня 1 и умножаются на `gem_size` (в зазоре — среднее двух камней). `Inner/Outer Along Offset`
    (у каждой стороны свой) ≠ 0: крапан зазора на этой стороне делится на два, по одному на камень; размер — по своему камню, отступ вбок —
    по среднему двух (крапана зазора в одну линию). Оси крапана зеркальны относительно камня:
    +Y — от линии ряда наружу (по стороне Inner/Outer), +X — вдоль ряда от своего камня;
    где поворотом не выходит — Scale Y = −1 (несимметричный крапан отражается).
  - `tools/nodes/gn_gem_casts_build.py` — `My_Gem_Casts` (`setup(stones, cast)`): каст из старой
    `My_Gems_On_Curve` отдельным модификатором, как `My_Prongs`: объект `Cast` (SampleCast) на каждый
    камень с его матрицей, `Scale Z` и `Z Offset` в единицах камня; с кастов `gem_*` убираются.
  - `tools/nodes/gn_gem_cutters_build.py` — `My_Gem_Cutters` на отдельном объекте без меша
    (`setup(stones, gap_cutter, stone_cutter)`): камни берёт с объекта `Stones` через Object Info.
    `Gap Cutter` — в середине зазора (+ `Cutters at Ends`), `Stone Cutter` — с матрицей камня
    (`SampleCutter` подходит без подгонки). `gem_up`/`gem_along` — вектора в пространстве объекта
    камней, поэтому расчёт в Object Info Original, в конце Transform Geometry матрицей
    `Transform` у Object Info Relative. Помощники сборки берёт из `gn_prongs_build.py`;
    камни с соседями (`stone_rows`) и перенос в свои координаты (`to_self_space`) — общие
    с `My_Gem_Channel`. Объект без `gem_*` (камни от `My Instance Face`, например `Diams` на
    `My_Facet_Faces`) тоже годится: камень — каждый инстанс, вложенный инстанс объекта с его масштабом
    разворачивается на уровень (Realize Instances, Realize All выкл., Depth 1 — при 0 узел ничего
    не делает), катер получает полную матрицу камня; вверх и вдоль — оси Z и X, радиус — по
    Instance Bounds, порядок соседей для Gap Cutter — по индексу инстанса.
    Вход `Stones Collection` (`setup(collection=...)`): камни — объекты коллекции (Collection Info Relative,
    Separate Children), уже в координатах объекта катеров; непустая коллекция заменяет `Stones`.
  - `tools/nodes/gn_gem_channel_build.py` — `My_Gem_Channel` (`setup(stones, values=...)`): просвет —
    сплошной замкнутый катер вдоль ряда. Путь Catmull-Rom через центры камней, куски рвутся по
    `Max Gap`, за крайними камнями — `Extend`; сечение — скруглённый прямоугольник `Width` × `Height`
    (`Round`), верх сечения по `gem_up`; `Scale by Stone` — всё × `gem_size`, плавно. X профиля у
    Curve to Mesh идёт по нормали пути, поэтому высота — в Width прямоугольника. Отдельный объект и
    свой Boolean: катеры и просвет в одном операнде перекрываются, Manifold такое не склеивает.
  - Мастер-версии всех четырёх — ассеты (каталог «MyAsset») в `MyAssets.blend`. Обновлять прогоном
    build-скриптов в фоновом Blender на самом `MyAssets.blend`: группа пересобирается на месте,
    пометка ассета и каталог сохраняются. У групп, помеченных из Python, пустой
    `catalog_simple_name` (read-only) — каталог задаёт UUID, это не ошибка.
- `tools/nodes/gn_engraving_build.py` — группа `My_Engraving`: V-канавки по кривым (`setup(ob, curves, before=...)`).
  Модификатор на самой поверхности перед Boolean с посадками: отдельный резак, читающий поверхность, дал бы цикл.
  Кривые проецируются (Project Down — лучом вниз по Z, иначе ближайшая точка), `Width`/`Depth` × Radius точки,
  сход на нет `Taper Start/End`, мм. Панель Auto — стебли от камней коллекции `Stones` к `Center` (чужие камни
  не обходит). Грани канавок — атрибут `engraved` (FACE). У кривых без атрибута radius узел Radius даёт не 1 —
  ставить Set Curve Radius. `Auto Smooth` / `Smooth Angle` — сглаживание внутри группы, край канавки острый при
  любом угле, рельеф не дробится. Модификатор Boolean ниже по стеку часть острых рёбер теряет (замер: 1618 из 15956
  рёбер края), а обычный Smooth by Angle 30° после него делает острыми и рёбра рельефа.
  Мастер-версия — ассет в `MyAssets.blend` (MyAsset).
- `tools/nodes/gn_relief_texture_build.py` — группа `My_Relief_Texture`: рельеф только на верхней поверхности вместо
  Remesh + Displace (`setup(ob, image=None, before="My_Engraving")`). Зона — грани с нормалью не дальше `Max Angle` от Z;
  мельчится только она (`Subdivide`), новые точки её края схлопываются в старые вершины — меш замкнут. `Image` — картинка
  высот (проекции по трём осям, UV не нужны), пусто — шум. Стоит ПЕРЕД `My_Engraving`: после Manifold на месте квадов веера
  треугольников, рельеф идёт лучами. Гладкую поверхность хранит в `relief_off` / `relief_n` (POINT), `My_Engraving` ставит
  канавки по ней. Merge by Distance с Selection по краевым рёбрам часть точек не сливает — без Selection, порог 1e-6.
  Мастер-версия — ассет в `MyAssets.blend` (MyAsset).
- `jewel_tools/metal_union.py` — кнопка Build Metal Mesh (панель Output → Metal for STL): металл
  выделенных объектов (меши + GN-инстансы, камни пропускаются) одним замкнутым мешем `Metal`
  в коллекции `Metal`; вход `Cutter` модификатора — катер по матрице каждого камня, вычитается
  после union. Manifold по островам: кольцо из 260 частей за ~0.3 с (Exact — 13.6 с).
  STL пока вручную: выделить `Metal` → File → Export → STL.
- `tools/nodes/gn_openwork_diamond_build.py` — группа `My_Openwork_Diamond` (`setup(ob, before="Curve")`): прорезной узор из ромбов
  сквозь пластину по Z, по контуру — сплошная рамка `Frame Width`, ромбы у рамки обрезаются. Работает в плоском
  пространстве: на ленте кольца (Mirror → Subsurf → Curve) модификатор ставится перед Curve, стенки дыр выходят
  радиальными. Решётка `Cell Length` × `Cell Width`, перемычка `Bar Width`, фаза `Offset X/Y` (0 — перекрестье
  в центре габарита). Рамка: контур верхних граней (normal.z > 0.5) → кривая, сдвиг внутрь по перпендикуляру
  (сторона — Raycast) → Fill Curve → призма; ромбы ∩ призма, острова меньше `Min Hole Area` выбрасываются,
  потом Difference. `new()` ставит модификатор перед закреплённым Smooth by Angle — индекс брать по имени.
  Мастер-версия — ассет в `MyAssets.blend` (MyAsset), обновлять `publish()` из скрипта на этом файле.
- `tools/nodes/gn_openwork_build.py` — группа `My_Openwork` (Soul): то же место в стеке и те же входы плюс `Shape`
  (Diamond / Square / Circle / Oval), `Staggered`, `Hole Angle`, `Hole Length`, `Hole Width`; рамка на углах измеряется
  по нормали к краю. Обе версии оставлены на время проверки, Владимир выберет одну.
- `tools/nodes/gn_stone_setting_build.py` — `My_Stone` → `My_Stone_Prongs` → `My_Stone_Cast` → `My_Setting_Bool`. Правило: вход
  на каждой огранке либо работает, либо спрятан из панели (`cut_input` — вход через Menu Switch от `Cut`, Blender убирает его сам).
  Новый вход или огранка — прогнать `tools/tests/test_stone_params.py`. Крапана `Layout` = By Count: Count и ° Z на любой огранке.
- `tools/nodes/gn_solidify_xy_build.py` — группа `Solidify XY`: толщина строго в плоскости XY
  (Z не меняется), Thickness = реальная толщина по нормали.
- `tools/nodes/gn_magen_david_build.py` — группа `My_Magen_David`: плоский Маген Давид в XY (луч по +Y),
  `Mode` Lines (два треугольника-рамки одним контуром) / Solid / Double Outline (две полосы вдоль
  края, `Offset` — зазор между ними). `Size` — диаметр по концам лучей, `Line Width` — по
  перпендикуляру (в Lines не больше Size/8). Сетка квадами: сектор 60° (Index Switch по индексу
  вершины) × 6 поворотов + Merge by Distance. Мастер-версия — ассет в `MyAssets.blend` (MyAsset).
- `tools/nodes/gn_cube_ring_build.py` — группа `My_Cube_Ring`: кольцо из кубических сегментов с фасками
  (как Chopard Ice Cube), ось по Y, один замкнутый меш без Boolean. Входы Inner Diameter, Thickness
  (до центра наружной грани), Square Size (= ширина), Count (0 — квадратная грань), Chamfer (45° по
  краям грани + V-канавки на боковинах; не больше 0.95 от min(полграни, полширины, толщины) —
  иначе сегменты касаются по линии). Труба Curve to Mesh, вершины по номеру столбца/строки
  (атрибуты `_cr_col`/`_cr_row` с пути и профиля): точки угла — пересечения плоскостей фасок,
  совпавшие вершины сливает Merge by Distance, все грани плоские. Мастер-версия — в `MyAssets.blend`.
- `tools/nodes/gn_facet_ring_build.py` — группа `My_Facet_Ring`: гранёное обручальное кольцо (снаружи плоские
  ромбы и треугольники, внутри цилиндр), ось по Y, один замкнутый меш без Boolean. Входы Inner Diameter,
  Thickness (до центра ромба), Width, Segment Size (длина ромба по окружности), Count (0 — число сегментов
  по Segment Size); число сегментов не меньше, чем нужно, чтобы на краю осталось 0.15 Thickness металла. Боковины и цилиндр — Grid,
  ромбы и треугольники — многоугольники Mesh Circle, вершины формулой по индексу + Merge by Distance.
  На гранях-фасетах атрибуты (домен FACE, координаты кольца): `facet` (1 ромб, 2/3 треугольник со стороны
  +Y/−Y), `facet_center` (у треугольника — центр вписанной окружности), `facet_up`, `facet_along`, `facet_r`.
  В том же скрипте `My_Facet_Faces` (`setup_faces(ring)`) — на отдельном объекте, вход `Ring`: квадратные
  грани-носители в центрах фасет под `My Instance Face` (первая сторона грани — вдоль кольца, по ней
  `Face Rotation` ставит ось X объекта); `Offset Z` — сдвиг вдоль нормали фасеты. Кольцо читается с его модификаторами: Bevel дробит фасету на
  грани с теми же атрибутами, поэтому точки сливаются Merge by Distance — одна грань на фасету.
  Мастер-версии обеих — ассеты в `MyAssets.blend` (MyAsset), обновлять `publish()` из скрипта на этом файле.
- `tools/nodes/gn_screw_heads_build.py` — группа `My_Screw_Heads` (`setup(ring, values)`): «винты» по кругу кольца, модификатор
  на самом кольце (ось Y, первый винт сверху). Входы Count, Diameter (наружный край канавки), Groove/Slot Width,
  Groove/Slot Depth; поверхность каждый винт находит лучом, глубина не зависит от размера и толщины кольца. Канавки и
  шлицы — отдельные операнды Manifold. У катеров без материала Boolean даёт граням номер несуществующего слота —
  после него Set Material Index. Тест — `tools/tests/test_screw_heads.py`.
- `tools/nodes/gn_groups_from_library.py` — `main(names)`: группы открытого файла заменить мастерами из
  `MyAssets.blend`; значения на модификаторах переносятся по именам, дубли помощников (`Unit …`, `Outline …`)
  убираются. Нужен, когда мастер в библиотеке новее сборщика в репозитории (доработан на другом Mac и не
  запушен): библиотека приходит через iCloud сама, сборщики — только через git. Из отстающего репозитория
  `publish()` не запускать — затрёт мастер.
- `jewel_tools/proto_collection.py` — объекты без коллекции, на которые ссылаются модификаторы сцены (SampleGem,
  SampleCast → SampleCastBool, пришедшие с ассетом группы), сами кладутся в скрытую коллекцию `Proto`
  (есть — берётся она). Обход при загрузке файла и когда в файле появляются новые объекты без коллекции.
- `local/old/gn_instance_face_build.py` — графы «Instance Face» / «My Instance Face» (в аддоне — кнопка Rebuild Instance Face).

# Открытая задача: Gems List on Curve

Нода-раскладчик камней по кривой из текстового списка («7x10, 10x2»):
симметрично от центра, крупные в центр, равный зазор edge-to-edge,
инстансинг одного `SampleGem` с масштабом по атрибуту "size".
Интерфейс: Geometry, List(string), Gap(float), Offset(float).
Группа была собрана и потеряна при обрыве MCP — нужна пересборка.
