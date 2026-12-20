# SPDX-License-Identifier: GPL-3.0-or-later

"""Кнопка «ещё одна копия Blender»: запускает тот же исполняемый файл
(bpy.app.binary_path) отдельным процессом с пустой сценой.

Кнопка — справа в верхней панели (слева от выбора сцены) и пункт в меню File.
Новый процесс в своей сессии (start_new_session), поэтому живёт и после закрытия
первого Blender.
"""

import os
import subprocess

import bpy


class WM_OT_launch_another_blender(bpy.types.Operator):
    bl_idname = "wm.launch_another_blender"
    bl_label = "Launch Another Blender"
    bl_description = "Open one more copy of Blender (same version, empty scene)"

    def execute(self, context):
        binary = bpy.app.binary_path
        if not binary or not os.path.isfile(binary):
            self.report({'ERROR'}, f"Blender executable not found: {binary!r}")
            return {'CANCELLED'}
        try:
            subprocess.Popen(
                [binary],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as exc:
            self.report({'ERROR'}, f"Failed to launch Blender: {exc}")
            return {'CANCELLED'}
        print(f"Launched another Blender: {binary}")
        self.report({'INFO'}, "Launching another Blender...")
        return {'FINISHED'}


def _topbar_button(self, context):
    # у верхней панели два региона; кнопка — в правом, перед выбором сцены
    # (дописанная в конец правого региона обрезается по его ширине)
    if context.region.alignment != 'RIGHT':
        return
    self.layout.operator(WM_OT_launch_another_blender.bl_idname, text="", icon='BLENDER')


def _file_menu(self, context):
    self.layout.operator(WM_OT_launch_another_blender.bl_idname, icon='BLENDER')
    self.layout.separator()


def register():
    bpy.utils.register_class(WM_OT_launch_another_blender)
    bpy.types.TOPBAR_HT_upper_bar.prepend(_topbar_button)
    bpy.types.TOPBAR_MT_file.prepend(_file_menu)


def unregister():
    bpy.types.TOPBAR_MT_file.remove(_file_menu)
    bpy.types.TOPBAR_HT_upper_bar.remove(_topbar_button)
    bpy.utils.unregister_class(WM_OT_launch_another_blender)
