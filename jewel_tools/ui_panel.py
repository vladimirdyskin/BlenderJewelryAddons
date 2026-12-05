# Вкладка Jewelry в сайдбаре вьюпорта: группы панелей в порядке работы над изделием.
#   Gems -> Setting -> Modeling -> (Pretty Ruler) -> Output
# Здесь только панели-группы и кнопки модулей jewel_tools. Панели с собственной логикой
# (Parametric Gems, Gem from Outline, Surface Pave, Pretty Ruler) живут в своих модулях
# и подсаживаются в группы таблицей _LAYOUT в jewelry_suite/__init__.py.
# Поля снимка живут в Scene (PropertyGroup) и прокидываются в оператор при клике.

import bpy


class JewelSnapProps(bpy.types.PropertyGroup):
    resolution_x: bpy.props.IntProperty(name="Resolution X", default=4000, min=4, soft_max=16000)
    resolution_y: bpy.props.IntProperty(name="Resolution Y", default=4000, min=4, soft_max=16000)
    filepath: bpy.props.StringProperty(name="Output", default="/tmp/viewport_hi.png", subtype='FILE_PATH')
    file_format: bpy.props.EnumProperty(name="Format",
        items=[('PNG', 'PNG', ''), ('JPEG', 'JPEG', ''), ('TIFF', 'TIFF', '')], default='PNG')
    background: bpy.props.EnumProperty(name="Background",
        items=[('THEME', 'Theme', ''), ('TRANSPARENT', 'Transparent', ''), ('COLOR', 'Color', '')],
        default='THEME')
    bg_color: bpy.props.FloatVectorProperty(name="BG Color", subtype='COLOR', size=3,
        min=0.0, max=1.0, default=(0.05, 0.05, 0.05))
    layout: bpy.props.EnumProperty(name="Layout",
        items=[('SINGLE', 'Single', ''), ('QUAD', 'Quad 2x2', ''), ('SIDE', 'Side by side', '')],
        default='SINGLE')


class _Group:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Jewelry"


def _link_row(col, label, idname):
    split = col.split(factor=0.3, align=True)
    split.label(text=label)
    row = split.row(align=True)
    row.operator(idname, text="Selected").scope = 'SELECTED'
    row.operator(idname, text="All").scope = 'ALL'


class VIEW3D_PT_jewel_gems(_Group, bpy.types.Panel):
    """Камни: подпанели Parametric Gems и Gem from Outline."""
    bl_label = "Gems"
    bl_order = 0

    def draw(self, context):
        pass


class VIEW3D_PT_jewel_setting(_Group, bpy.types.Panel):
    """Закрепка: крапана, связывание одинаковых камней и крапанов; подпанель Surface Pave."""
    bl_label = "Setting"
    bl_order = 1

    def draw(self, context):
        layout = self.layout
        layout.operator("object.prong_points_to_mesh", text="Prong Points to Mesh", icon='VERTEXSEL')
        col = layout.column(align=True)
        col.label(text="Link Identical", icon='LINKED')
        _link_row(col, "Gems", "object.link_identical_gems")
        _link_row(col, "Prongs", "object.link_identical_prongs")


class VIEW3D_PT_jewel_modeling(_Group, bpy.types.Panel):
    """Моделирование: объекты, кривые, грани, узлы."""
    bl_label = "Modeling"
    bl_order = 2

    def draw(self, context):
        layout = self.layout

        col = layout.column(align=True)
        col.label(text="Object", icon='OBJECT_DATA')
        col.operator("object.toggle_display_as", icon='SHADING_WIRE')
        col.operator("object.apply_follow_path", icon='CON_FOLLOWPATH')

        col = layout.column(align=True)
        col.label(text="Curve", icon='MOD_CURVE')
        col.prop(context.scene.jewel_subdivide_x, "segment_length")
        col.operator("object.add_subdivide_x_nodes", text="Add / Update Subdivide X", icon='GEOMETRY_NODES')
        col.operator("curve.symmetrize_bezier", text="Symmetrize Curve", icon='MOD_MIRROR')

        # у операторов граней нет poll: вне Edit Mode они бесполезны, блок не показываем
        if context.mode == 'EDIT_MESH':
            col = layout.column(align=True)
            col.label(text="Faces", icon='FACESEL')
            grid = col.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
            grid.operator("mesh.even_gap_faces", text="Even Gap")
            grid.operator("mesh.spread_faces", text="Spread")
            grid.operator("mesh.shuffle_faces", text="Shuffle")
            grid.operator("mesh.insert_between_faces", text="Insert Between")

        col = layout.column(align=True)
        col.label(text="Geometry Nodes", icon='NODETREE')
        col.operator("node.rebuild_instance_face", text="Rebuild Instance Face")


class VIEW3D_PT_jewel_output(_Group, bpy.types.Panel):
    """Выпуск: металл для STL, вес, отчёт, снимок."""
    bl_label = "Output"
    bl_order = 4
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout

        col = layout.column(align=True)
        col.label(text="Metal for STL", icon='MESH_DATA')
        col.operator("object.metal_union", text="Build Metal Mesh", icon='MOD_BOOLEAN')
        col.operator("object.metal_weigh", text="Weigh Selected", icon='RIGID_BODY')

        col = layout.column(align=True)
        col.label(text="Design Report", icon='TEXT')
        col.prop(context.scene, "jewel_report_dir", text="Folder")
        col.operator("wm.jewel_design_report_png", text="Save Report (PNG)", icon='IMAGE_DATA')

        p = context.scene.jewel_snap
        col = layout.column(align=True)
        col.label(text="Hi-Res Snapshot", icon='RENDER_STILL')
        op = col.operator("render.hires_viewport_snapshot", text="Save Snapshot", icon='RENDER_STILL')
        op.resolution_x = p.resolution_x
        op.resolution_y = p.resolution_y
        op.filepath = p.filepath
        op.file_format = p.file_format
        op.background = p.background
        op.bg_color = p.bg_color
        op.layout = p.layout
        header, body = layout.panel("jewel_snapshot_settings", default_closed=True)
        header.label(text="Snapshot Settings")
        if body:
            body.prop(p, "layout")
            sub = body.column(align=True)
            sub.prop(p, "resolution_x")
            sub.prop(p, "resolution_y")
            body.prop(p, "file_format")
            body.prop(p, "background")
            if p.background == 'COLOR':
                body.prop(p, "bg_color")
            body.prop(p, "filepath")


_PANELS = (VIEW3D_PT_jewel_gems, VIEW3D_PT_jewel_setting, VIEW3D_PT_jewel_modeling, VIEW3D_PT_jewel_output)


def register():
    bpy.utils.register_class(JewelSnapProps)
    bpy.types.Scene.jewel_snap = bpy.props.PointerProperty(type=JewelSnapProps)
    for cls in _PANELS:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_PANELS):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.jewel_snap
    bpy.utils.unregister_class(JewelSnapProps)
