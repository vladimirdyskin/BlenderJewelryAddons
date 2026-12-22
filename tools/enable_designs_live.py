"""Activate the new operators without restarting Jewelry Suite or touching scene data."""
import importlib
import sys
from pathlib import Path

import bpy


def enable():
    suite = sys.modules.get('bl_ext.user_default.jewelry_suite')
    if not suite or not suite._registered_modules:
        raise RuntimeError('Enable Jewelry Suite first')
    previous = suite._MODULES
    added = []
    try:
        for name in ('contour_layout', 'print_check', 'design_panel'):
            module = importlib.import_module(suite.__name__ + '.' + name)
            if module not in suite._registered_modules:
                if name == 'design_panel' and not Path(module.LIBRARY).is_file():
                    raise FileNotFoundError(module.LIBRARY)
                added.append(module)
                module.register()
        suite._MODULES = tuple(m for m in added if m not in previous) + previous
        suite._registered_modules.extend(added)
    except Exception:
        suite._MODULES = previous
        for module in reversed(added):
            module.unregister()
        raise
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()
    return [module.__name__ for module in added]


if __name__ == '__main__':
    print('Activated modules', enable())
