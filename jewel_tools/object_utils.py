# SPDX-License-Identifier: GPL-3.0-or-later

"""Мелкие операции над объектами: Toggle Display As и Apply Follow Path.

Перенесено из отдельных аддонов my_button.py («Toggle Display Full») и
apply_follow_path_addon.py, логика без изменений. Кнопки — в панели Jewel Tools
(ui_panel.py), Toggle Display дополнительно в шапке 3D-вьюпорта.
"""

import bpy


def _selected_meshes(context):
    return [obj for obj in context.selected_objects if obj.type == 'MESH']


def _reference(context, meshes):
    return context.active_object if context.active_object in meshes else meshes[0]


def toggle_icon(context):
    """Иконка кнопки по активному (или первому выбранному) мешу; None — мешей нет."""
    meshes = _selected_meshes(context)
    if not meshes:
        return None
    return 'SHADING_WIRE' if _reference(context, meshes).display_type != 'WIRE' else 'SHADING_SOLID'


class OBJECT_OT_toggle_display_as(bpy.types.Operator):
    bl_idname = "object.toggle_display_as"
    bl_label = "Toggle Display As"
    bl_description = "Switch Display As of the selected meshes between Solid and Wire"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        meshes = _selected_meshes(context)
        if not meshes:
            self.report({'WARNING'}, "No mesh objects selected")
            return {'CANCELLED'}
        # целевой режим — по активному объекту или первому выбранному
        target = 'SOLID' if _reference(context, meshes).display_type == 'WIRE' else 'WIRE'
        for obj in meshes:
            obj.display_type = target
        self.report({'INFO'}, f"{len(meshes)} object(s) set to {target.title()}")
        return {'FINISHED'}


def _apply_follow_path(obj):
    constraints = [c for c in obj.constraints if c.type == 'FOLLOW_PATH']
    if not constraints:
        print(f"No Follow Path constraint found on object: {obj.name}")
        return
    for constraint in constraints:
        if not constraint.target or constraint.target.type != 'CURVE':
            print(f"Invalid target for Follow Path on object: {obj.name}")
            continue
        depsgraph = bpy.context.evaluated_depsgraph_get()
        obj.matrix_world = obj.evaluated_get(depsgraph).matrix_world.copy()
        obj.constraints.remove(constraint)
        print(f"Follow Path constraint applied and removed for: {obj.name}")


class OBJECT_OT_apply_follow_path(bpy.types.Operator):
    bl_idname = "object.apply_follow_path"
    bl_label = "Apply Follow Path"
    bl_description = "Bake the Follow Path position of the selected objects and remove the constraint"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if not context.selected_objects:
            self.report({'WARNING'}, "No objects selected")
            return {'CANCELLED'}
        for obj in context.selected_objects:
            _apply_follow_path(obj)
        self.report({'INFO'}, "Follow Path constraints applied")
        return {'FINISHED'}


def _header_button(self, context):
    icon = toggle_icon(context)
    if icon:
        self.layout.separator()
        self.layout.operator("object.toggle_display_as", text="", icon=icon)


_CLASSES = (OBJECT_OT_toggle_display_as, OBJECT_OT_apply_follow_path)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_HT_header.append(_header_button)


def unregister():
    bpy.types.VIEW3D_HT_header.remove(_header_button)
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
