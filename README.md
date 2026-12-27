# Jewelry Suite

## Soul 0.8.0 для проверки на другом компьютере

**[Скачать тестовый комплект для Blender 5.2](https://raw.githubusercontent.com/vladimirdyskin/BlenderJewelryAddons/codex/soul-workshop-0.8.0/soul/Soul-0.8.0-test.zip)** · [Инструкция по четырём сценам](soul/Review.md) · [Отчёт по зазорам](soul/curve/report.md)

Распакуй комплект. Запусти Open-Soul.command на Mac или Open-Soul.cmd на Windows. Для ручной проверки установи внутренний [ZIP аддона](soul/jewelry_suite-0.8.0.zip) через Install from Disk и открой [Soul.blend](soul/Soul.blend). Для этих сцен достаточно Blender 5.2. Git, Homebrew и приватный экспортёр для проверки не требуются.

## Основной проект

Аддон Blender 5.2+ для параметрического ювелирного моделирования: камни, касты, раскладка
по кривой и поверхности, металл для STL, размеры и отчёт. Всё на вкладке **Jewelry**
боковой панели 3D-вьюпорта (N).

Рядом живёт второй аддон — **iJewel WebGI Exporter** (экспорт в GLB для iJewel3D),
это отдельный приватный репозиторий `BlenderIJewel`.

## Установка и обновление (Mac)

Нужен Blender 5.2+, один раз запущенный, и [Homebrew](https://brew.sh). Blender на время
установки закрыть, иначе при выходе он перезапишет настройки.

```bash
brew install gh && gh auth login && gh auth setup-git
git clone https://github.com/vladimirdyskin/BlenderJewelryAddons.git ~/GitHub/BlenderJewelryAddons
~/GitHub/BlenderJewelryAddons/tools/setup_mac.sh
```

`setup_mac.sh` клонирует `BlenderIJewel` рядом, ставит симлинки из папок Blender на клоны,
включает оба аддона. Blender не в `/Applications` — добавить `BLENDER=<путь>/Blender.app/Contents/MacOS/Blender`.

Обновить (потом в Blender **F3 → Reload Scripts** или перезапуск):

```bash
~/GitHub/BlenderJewelryAddons/tools/sync.sh ~/GitHub/BlenderJewelryAddons ~/GitHub/BlenderIJewel
```

Репозиторий с локальными правками `sync.sh` не трогает, только сообщает.

## Что где в Blender (вкладка Jewelry)

Панели идут в порядке работы над изделием. Каждая сворачивается, Blender запоминает состояние.

| Панель | Что в ней |
|---|---|
| **Gems** | **Parametric Gems** — камни с настоящей огранкой, редактируемые размеры, метаданные JewelCraft, связанные касты (настройки камня также в Properties → Object). **Gem from Outline** — параметрическая груша по контуру рундиста выбранного каста (My_Stone) |
| **Setting** | **Prong Points to Mesh** — места крапанов каста в меш объекта для правки руками. **Link Identical** — связать одинаковые камни / крапана в общий меш (выделенные или все). **Surface Pave** — закрасить область на поверхности, и на ней раскладываются круглые камни; Live Pave показывает их прямо при закраске |
| **Modeling** | **Object:** Toggle Display As — выделенные меши Solid ↔ Wire (кнопка есть и в шапке вьюпорта); Apply Follow Path — запечь положение от констрейнта Follow Path и убрать его. **Curve:** Subdivide X (досабдив меша перед Curve-модификатором), Symmetrize Curve. **Faces** (видно только в Edit Mode): Even Gap, Spread, Shuffle, Insert Between. **Geometry Nodes:** Rebuild Instance Face |
| **Pretty Ruler** | Красивые размеры поверх штатного Measure: стрелки, выноски, углы, привязка к геометрии, калибровка референса по линейке. Быстрое включение и выключение — кнопка с линейкой в шапке вьюпорта, рядом с Overlays. **Publish** — выгрузка GLB с размерами в веб-просмотрщик |
| **Output** | **Metal for STL:** Build Metal Mesh — весь металл в один замкнутый меш для печати; Weigh Selected — объём и вес. **Design Report** — отчёт по камням и металлу в PNG (данные из JewelCraft), папка — поле Folder. **Hi-Res Snapshot** — снимок вьюпорта в любом разрешении; разрешение, фон и раскладка — в Snapshot Settings |

Кнопка с логотипом Blender справа в верхней панели, слева от выбора сцены (и File → Launch Another Blender) открывает ещё одну копию Blender с пустой сценой.

Кнопки, которым не подходит выделение, серые: например, Symmetrize Curve активна только на кривой.

## Geometry Nodes группы

### Параметрические изделия

В версии 0.7.1 откройте **N → Jewelry → Components**. Каждый генератор создаёт один
редактируемый объект. Начните со Stone, задайте огранку и размеры. Затем нажмите Cast
и Prongs. Металл берёт форму камня через вход Stone. После создания каждую деталь
можно сдвинуть и повернуть отдельно. Вырез под камень выполняется отдельным модификатором.
Для выреза создайте Cutter, выделите резак, затем металл и нажмите Add Metal Bool.
Удаление этого модификатора восстанавливает исходную геометрию.
Шинка создаётся кнопкой Band или Profile Band.

- Выделите детали и нажмите **Group**. Общий Empty управляет положением сборки.
  **Ungroup** на нём освобождает все детали, на выбранной детали освобождает только её.
- Для замены камня выделите металл, последним выделите новый камень и нажмите **Fit to Active**.
  Связь меняет форму, положение остаётся прежним.
- **Detach** копирует текущие параметры огранки в Local fit и снимает ссылку на камень.
  Перед удалением исходного камня используйте Detach на зависимых деталях. Чтобы просто скрыть
  камень с сохранением связи, выключите ShowStone.
- **Only Prong** оставляет один крапан по номеру, **Skip Prong** пропускает указанный.
  Нумерация начинается с 1, ноль отключает фильтр. Номера относятся к островам меша.
- Панель **Along a curve** содержит Chain, Ornament, Pave и Gem List.
  Для них нужна кривая с одним сплайном. Для Pave дополнительно укажите Surface.
- Прежние шаблоны целых изделий доступны в свёрнутом разделе Complete designs.

| Ассет | Назначение | Сборщик в tools/nodes |
|---|---|---|
| My_Stone | Независимый камень и источник размеров | `gn_stone_setting_build.py` |
| My_Part_Cast, My_Part_Prongs, My_Part_Cutter | Отдельные компоненты с входом Stone и локальными параметрами | `gn_parts_publish.py` |
| My_Ring | Шинка с переменным сечением и выходом Curve для направляющей | `gn_ring_build.py` |
| Gems List on Curve | Градуированный ряд на одном сплайне | `gn_gems_list_build.py` |
| My_Ring_Row, My_Setting | Кольцо с камнями и отдельный генератор каста с камнем | `gn_jewelry_build.py` |
| My_Pave | Ряды на поверхности с метками камней и крапанов | `gn_pave_build.py` |
| My_Chain | Чередующиеся звенья вдоль кривой | `gn_chain_build.py` |
| My_Ornament | Радиальные повторы завитка по сплайну | `gn_ornament_build.py` |
| My_Profile_Band | Профиль по эскизу и разрыв под каст | `gn_profile_band_build.py` |
| My_Solitaire, My_Halo, My_Trilogy, My_Eternity | Кольца с центральной закрепкой или непрерывным рядом | `gn_design_rings.py` |
| My_Earring, My_Pendant, My_Tennis_Bracelet, My_Clasp | Пусета, подвеска, браслет и отдельный тогл | `gn_accessories_build.py` |
| My_Validation | Проверки рёбер, толщины и зазоров | `gn_validation_build.py` |

[План, примеры, ограничения и проверка](tools/jewel/ROADMAP.md).
Группы собираются в файле с мастер-группами и объектами библиотеки.
Публикация всех восьми групп через `gn_parametric_publish.py` требует резервной копии.

### Основные группы и инструменты

Группы живут в `.blend` (библиотека ассетов `MyAssets.blend`). Для каждой есть
идемпотентный скрипт-сборщик в `tools/nodes/`: повторный запуск пересобирает группу,
ничего не плодя. Запуск — Text Editor → Run Script или через MCP.

| Что | Группы | Сборщик |
|---|---|---|
| Каст с камнем (основная связка) | My_Stone → My_Stone_Prongs → My_Stone_Cast → My_Setting_Bool, My_Stone_Cutter | `gn_stone_setting_build.py` (+ `_update`, `_publish`) |
| Касты отдельно | My_Round_Cast, My_Gem_Cast, My_Prongs, My_Gem_Casts (касты на камни ряда) | `gn_round_cast_build.py`, `gn_gem_cast_build.py`, `gn_prongs_build.py`, `gn_gem_casts_build.py` |
| Гравировка линиями по поверхности | My_Engraving | `gn_engraving_build.py` |
| Рельефная текстура на верхней поверхности | My_Relief_Texture | `gn_relief_texture_build.py` |
| Катеры и просвет | My_Gem_Cutters, My_Gem_Channel, Pave Cutters | `gn_gem_cutters_build.py`, `gn_gem_channel_build.py`, `gn_pave_cutters_build.py` |
| Камни по кривой | My_Gems_Curve; патчи к My_Gems_On_Curve (Exact Spacing, наклон крапанов, булеан, порядок) | `gn_gems_curve_build.py`, `gn_exact_spacing_patch.py`, `gn_prong_tilt_patch.py`, `gn_boolean_patch.py`, `gn_tidy_gems_on_curve.py` |
| Паве рядами | Pave Rows | `gn_pave_rows_build.py` |
| Дорожка по кругу (eternity) | My_Eternity: камень + корзинка + перемычка N раз, число камней по диаметру и зазору; корзинка и перемычка — свои объекты или из параметров тем же конвейером, что Prong/Cube (точки ломаной, толщина проволоки, бокс перемычки) | `gn_eternity_build.py` |
| Кольцо «шахматка» | My_Checker_Ring: центральный ряд камней и два боковых со сдвигом на полшага, одно Count на все ряды; размер, толщина, выборка, ячейки-соты, посадки и крапана — в параметрах | `gn_checker_ring_build.py` |
| Металл | My_Metal_Bool (Manifold-булеан металла, камень остаётся инстансом), Solidify XY (толщина только в XY) | `gn_metal_bool_build.py`, `gn_solidify_xy_build.py` |
| Кольца | My_Facet_Ring (+ My_Facet_Faces — грани-носители на фасетах под камни), My_Cube_Ring | `gn_facet_ring_build.py`, `gn_cube_ring_build.py` |
| «Винты» по кругу кольца (круглая канавка и шлиц), модификатор на самом кольце | My_Screw_Heads | `gn_screw_heads_build.py` |
| Прорезной узор (сквозь пластину, рамка по контуру; на ленте кольца — перед Curve) | My_Openwork (ромб, квадрат, круг, овал; поворот и размер отверстий), My_Openwork_Diamond (первая версия, только ромбы) | `gn_openwork_build.py`, `gn_openwork_diamond_build.py` |
| Орнамент и формы | Scroll Ornament, Wire Tube, My_Magen_David, My Array Flip | `gn_scroll_ornament_build.py`, `gn_wire_tube_build.py`, `gn_magen_david_build.py`, `gn_array_flip_build.py` |
| Инстансы на гранях | My Instance Face (зеркало), Circular Instance Array, Face Rotation по UV | `gn_instance_face_mirror_patch.py`, `gn_circular_step_rotation_patch.py`, `gn_face_rotation_uv_patch.py` |
| Части меша | Island Pick (одна несвязанная часть — остров — другого объекта, с его модификаторами; исходник не трогается) | `gn_island_pick_build.py` |
| Группы из библиотеки | группы открытого файла заменить мастерами из `MyAssets.blend` (когда мастер новее сборщика) | `gn_groups_from_library.py` |

Параметры `My_Stone` и `My_Stone_Prongs` по огранкам. Вход, который для огранки не имеет смысла, в панели модификатора
не показывается; `0` у всех входов формы значит «как у камня».

| Вход | Где работает |
|---|---|
| Width, Height, Girdle | все 18 огранок |
| Length | все, кроме Round |
| Corner (скос угла, мм) | все, кроме Round, Oval, Cushion |
| Side Bulge (выпуклость сторон, %) | все, кроме Round, Oval; предел: Octagon 3.5, Marquise и Princess 6, Pear и Heart 7 |
| Taper Angle | Emerald, Princess, Baguette, Square, Asscher, Radiant, Flanders, Octagon, Cushion, Taper |
| Squareness | Cushion, Oval |
| Layout: By Cut | крапана на местах огранки; Count — у Round и Marquise, ° Z — у Round |
| Layout: By Count | Count крапанов поровну по контуру и ° Z — на всех огранках |

В режиме By Cut Count у остальных огранок ничего не меняет: для своего числа крапанов включить By Count. У отдельного каста из
плагина (Type = Crown) то же делает галочка Crown by Count.

Проверка, что молчащих входов нет: `tools/tests/test_stone_params.py`.

**`tools/jewel/jewel.py`** — изделие как короткая программа: `stone()`, `prongs()`, `cast()`,
`seat()` ставят и настраивают живую связку каста. Справочник — `tools/jewel/jewel_api.md`.

## Структура репозитория

```
jewelry_suite/          аддон, который ставится в Blender (из симлинков на модули ниже)
jewel_tools/            модули инструментов (по файлу на функцию)
parametric_gems/        модуль камней + assets/gems.blend
pretty_ruler_overlay/   модуль линейки
tools/                  setup_mac.sh, sync.sh, package_extensions.py, enable_jewelry_suite_live.py
tools/nodes/            сборщики и патчи Geometry Nodes групп
tools/jewel/            jewel.py и его справочник
tools/tests/            тесты (запуск в Blender, команда — в шапке каждого файла)
tools/dev/              отладка и разовые утилиты
tools/glb/              optimize_ijewel_glb.mjs — сжатие GLB из iJewel для веба (Node: `cd tools/glb && npm i`)
.claude/skills/         скилл Claude: изделие по заказу Trello / фото
```

Не в git (локально у каждого): `local/orders/` — скрипты под конкретные заказы,
`local/old/` — старые разовые скрипты, `dist/` — собранные zip и превью тестов.

## Разработка

- **Новый модуль:** файл в `jewel_tools/`, симлинк в `jewelry_suite/`, строка в `_MODULES`
  (`jewelry_suite/__init__.py`) и в `SUITE_SUBMODULES` (`tools/enable_jewelry_suite_live.py`).
- **Раскладка панелей:** группы и кнопки — `jewel_tools/ui_panel.py`; в какую группу попадает
  панель модуля — таблица `_LAYOUT` в `jewelry_suite/__init__.py`.
- **Перезагрузить аддон в открытом Blender:** прогнать `tools/enable_jewelry_suite_live.py`.
- **Тесты:** `Blender --factory-startup --background --python-exit-code 1 --python tools/tests/<test>.py`.
  Чтобы фоновый Blender не трогал настоящие настройки — `BLENDER_USER_RESOURCES=<tmp>/5.2`.
- **Zip для установки без git:** `python3 tools/package_extensions.py` → `dist/` (симлинки
  разворачиваются в обычные файлы). Штатный `blender --command extension build` не подходит.

Лицензия — GPL-3.0-or-later, см. манифесты и NOTICE у ассетов.
