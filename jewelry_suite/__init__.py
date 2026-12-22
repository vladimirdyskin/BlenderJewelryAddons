# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

from . import hollow, prong_overrides, shoulders
from . import contour_layout, design_panel, print_check
from . import curve_symmetry, design_report_png, face_tools, gems, gn_instance_face, gn_subdivide_x, hires_snapshot, jc_gem_instances, launch_blender, link_gems, metal_union, object_utils, param_gem, pretty_ruler, prong_points, proto_collection, ruler_publish, surface_pave, ui_panel


# ui_panel первым: в нём панели-группы, родители для панелей остальных модулей.
_MODULES = (
    contour_layout,
    print_check,
    design_panel,
    hollow,
    shoulders,
    ui_panel,
    gems,
    face_tools,
    gn_instance_face,
    gn_subdivide_x,
    curve_symmetry,
    hires_snapshot,
    link_gems,
    metal_union,
    object_utils,
    param_gem,
    prong_points,
    prong_overrides,
    surface_pave,
    pretty_ruler,
    ruler_publish,
    design_report_png,
    jc_gem_instances,
    launch_blender,
    proto_collection,
)

# Раскладка вкладки Jewelry: (модуль, панель, группа из ui_panel или None, порядок, свёрнута по умолчанию).
# Задаётся здесь, а не в самих модулях, чтобы они регистрировались и по отдельности (тесты, отдельный zip).
_LAYOUT = (
    (gems, "VIEW3D_PT_parametric_gems", "VIEW3D_PT_jewel_gems", 0, False),
    (param_gem, "VIEW3D_PT_param_gem", "VIEW3D_PT_jewel_gems", 1, True),
    (surface_pave, "VIEW3D_PT_surface_pave", "VIEW3D_PT_jewel_setting", 0, True),
    (pretty_ruler, "VIEW3D_PT_pretty_ruler", None, 3, True),
)


def _apply_layout() -> None:
    for module, name, parent, order, closed in _LAYOUT:
        cls = getattr(module, name)
        if parent:
            cls.bl_parent_id = parent
        cls.bl_order = order
        if closed:
            cls.bl_options = {"DEFAULT_CLOSED"}


_registered_modules: list[object] = []


def register() -> None:
    if _registered_modules:
        return

    _apply_layout()
    try:
        for module in _MODULES:
            module.register()
            _registered_modules.append(module)
    except Exception:
        for module in reversed(_registered_modules):
            try:
                module.unregister()
            except Exception:
                pass
        _registered_modules.clear()
        raise


def unregister() -> None:
    modules = tuple(_registered_modules) or _MODULES
    first_error: Exception | None = None

    for module in reversed(modules):
        try:
            module.unregister()
        except Exception as exc:
            if first_error is None:
                first_error = exc

    _registered_modules.clear()
    if first_error is not None:
        raise first_error


if __name__ == "__main__":
    register()
