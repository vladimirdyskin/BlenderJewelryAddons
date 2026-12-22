# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit individual loose prong sites on the active mesh."""

from math import degrees, radians

import bmesh
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty

from .prong_points import prong_source, _modifier, _value, _PRONGS, _STONE

_LABELS = {"above": "Above Table", "diameter": "ø", "tilt": "Tilt", "set": "Set",
           "cover": "Set Cover", "height": "Set Height", "tip": "Tip"}
_TIPS = ("Round", "Claw", "Tab")
_ITEMS = [(key, label, "") for key, label in _LABELS.items()]


def _sites(bm):
    return [v for v in bm.verts if v.select and not v.hide and not v.link_edges]


def _layers(bm, key):
    name = "jt_prong_" + key
    layers = bm.verts.layers
    data = layers.int if key in {"set", "tip"} else layers.float
    return data, name, name + "_use"


def _values(bm, sites, key):
    layers, name, flag = _layers(bm, key)
    enabled = bm.verts.layers.int.get(flag)
    data = layers.get(name)
    if enabled is None or data is None:
        return {None}
    return {v[data] if v[enabled] else None for v in sites}


def _default(ob, key):
    if key in {"tilt", "set"}:
        source = _value(prong_source(ob), "Stones") or ob
        md = _modifier(source, _STONE)
    else:
        md = prong_source(ob)
    return _value(md, _LABELS[key]) if md else None


def _display(key, value):
    if key == "tip":
        return _TIPS[value] if isinstance(value, int) and 0 <= value < 3 else str(value)
    if key == "set":
        return "On" if value else "Off"
    if key == "tilt":
        return f"{degrees(value):.2f}°"
    return f"{value:.3g}" + ("%" if key in {"cover", "height"} else " mm")


def _available(context):
    ob = context.edit_object
    return context.mode == "EDIT_MESH" and ob and prong_source(ob)


class MESH_OT_jewel_prong_override(bpy.types.Operator):
    bl_idname = "mesh.jewel_prong_override"
    bl_label = "Selected Prongs"
    bl_description = "Change one setting on selected loose vertices of the active mesh"
    bl_options = {"REGISTER", "UNDO"}

    key: EnumProperty(items=_ITEMS + [("all", "All", "")], options={"SKIP_SAVE"})
    reset: BoolProperty(options={"SKIP_SAVE"})
    above: FloatProperty(name="Above Table", precision=3)
    diameter: FloatProperty(name="ø", default=0.5, min=0.1, precision=3)
    tilt: FloatProperty(name="Tilt", subtype="ANGLE", min=radians(-85), max=radians(85))
    set: BoolProperty(name="Set")
    cover: FloatProperty(name="Set Cover", default=40, min=0, max=100, subtype="PERCENTAGE")
    height: FloatProperty(name="Set Height", default=80, min=0, max=200, subtype="PERCENTAGE")
    tip: EnumProperty(name="Tip", items=[(s, s, "") for s in _TIPS])

    @classmethod
    def poll(cls, context):
        md = _available(context)
        return bool(md and md.node_group.get("jewel_prong_overrides"))

    def invoke(self, context, event):
        if self.reset:
            return self.execute(context)
        ob = context.edit_object
        bm = bmesh.from_edit_mesh(ob.data)
        values = _values(bm, _sites(bm), self.key)
        value = next(iter(values)) if len(values) == 1 else None
        if value is None:
            value = _default(ob, self.key)
        if value is not None:
            if self.key == "tip":
                value = _display("tip", value)
            setattr(self, self.key, value)
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        if self.reset:
            self.layout.label(text="Use shared settings")
        else:
            self.layout.prop(self, self.key)

    def execute(self, context):
        mesh = context.edit_object.data
        bm = bmesh.from_edit_mesh(mesh)
        if not _sites(bm) or (self.key == "all" and not self.reset):
            return {"CANCELLED"}
        for key in (_LABELS if self.key == "all" else [self.key]):
            layers, name, flag = _layers(bm, key)
            flags = bm.verts.layers.int
            if self.reset:
                enabled = flags.get(flag)
                if enabled is not None:
                    for v in _sites(bm):
                        v[enabled] = 0
                continue
            if flags.get(flag) is None:
                flags.new(flag)
            if layers.get(name) is None:
                layers.new(name)
            # Adding a custom data layer can invalidate vertex references.
            value = getattr(self, key)
            if key == "tip":
                value = _TIPS.index(value)
            for v in _sites(bm):
                v[flags[flag]] = 1
                v[layers[name]] = value
        bmesh.update_edit_mesh(mesh, loop_triangles=False, destructive=False)
        return {"FINISHED"}


class VIEW3D_PT_jewel_prong_override(bpy.types.Panel):
    bl_label = "Individual Prongs"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Jewelry"
    bl_context = "mesh_edit"

    @classmethod
    def poll(cls, context):
        return bool(_available(context))

    def draw(self, context):
        layout = self.layout
        if not _available(context).node_group.get("jewel_prong_overrides"):
            layout.label(text="Update My_Stone_Prongs", icon="INFO")
            return
        ob = context.edit_object
        bm = bmesh.from_edit_mesh(ob.data)
        sites = _sites(bm)
        if not sites:
            layout.label(text="Select loose vertices")
            return
        layout.label(text=f"{ob.name} · {len(sites)} selected")
        for key, label in _LABELS.items():
            values = _values(bm, sites, key)
            shared = values == {None}
            value = _default(ob, key) if shared else next(iter(values))
            text = "Mixed" if len(values) > 1 else _display(key, value) if value is not None else "Shared"
            row = layout.row(align=True)
            op = row.operator("mesh.jewel_prong_override", text=f"{label}   {text}", depress=not shared)
            op.key = key
            clear = row.row(align=True)
            clear.enabled = not shared
            op = clear.operator("mesh.jewel_prong_override", text="", icon="LOOP_BACK")
            op.key, op.reset = key, True
        op = layout.operator("mesh.jewel_prong_override", text="Reset Selected", icon="LOOP_BACK")
        op.key, op.reset = "all", True
        if _value(_available(context), "V at Corners"):
            layout.label(text="V corners use shared settings", icon="INFO")


_CLASSES = (MESH_OT_jewel_prong_override, VIEW3D_PT_jewel_prong_override)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
