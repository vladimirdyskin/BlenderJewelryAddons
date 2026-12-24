# SPDX-License-Identifier: GPL-3.0-or-later
"""Create independent designs and edit their real GN modifier inputs."""
from pathlib import Path

import bpy

LIBRARY = Path(__file__).parent / "assets" / "JewelryDesigns.blend"
PART_LIBRARY = LIBRARY.with_name("JewelryParts.blend")
PARTS = (("My_Stone", "Stone"), ("My_Part_Cast", "Cast"),
         ("My_Part_Prongs", "Prongs"), ("My_Part_Cutter", "Cutter"))
METAL = {key for key, label in PARTS[1:]}
BOOLEAN = 'My_Metal_Bool'
COMPONENTS = (*PARTS[:3], ("My_Profile_Band", "Band"))
MESHES = (
    ("My_Solitaire", "Solitaire"), ("My_Halo", "Halo"),
    ("My_Trilogy", "Trilogy"), ("My_Eternity", "Eternity"),
    ("My_Ring_Row", "Stone Row"), ("My_Ring", "Band"),
    ("My_Profile_Band", "Band"), ("My_Setting", "Setting"),
    ("My_Earring", "Stud"), ("My_Pendant", "Pendant"),
    ("My_Tennis_Bracelet", "Bracelet"), ("My_Clasp", "Toggle Clasp"),
)
GUIDES = (("Gems List on Curve", "Gem List"), ("My_Chain", "Chain"),
          ("My_Pave", "Pave"), ("My_Ornament", "Ornament"))
CHECK = "My_Validation"
LABELS = dict((*PARTS, *MESHES, *GUIDES, (CHECK, "Validation"), (BOOLEAN, "Metal Boolean")))
ITEMS = [(key, label, "Create " + label) for key, label in LABELS.items()]


TEMPLATE_KEY = "_jewelry_soul_080"


STACK = {'Part Cast Blank':'Cast', 'My_Stone_Prongs':'Prongs', 'My_Setting_Bool':'Cut Seat'}


def load_group(name):
    # Bring the shared masters in once. Never reuse unrelated same-name user trees.
    existing = {g.get(TEMPLATE_KEY): g for g in bpy.data.node_groups if not g.library and g.get(TEMPLATE_KEY)}
    # Keep legacy modifiers untouched, but never use a built-in seat for new parts.
    existing = {key:g for key,g in existing.items() if key not in METAL or 'Cut Seat' not in g.interface.items_tree}
    # Before 0.8.2 some stone inputs worked on a few cuts only and prongs had no Layout: new parts get the current groups.
    existing = {key:g for key,g in existing.items() if key != 'My_Stone' or g.get('jewel_params')}
    existing = {key:g for key,g in existing.items()
                if key not in {'My_Part_Prongs','My_Stone_Prongs'} or 'Layout' in g.interface.items_tree}
    existing = {key:g for key,g in existing.items() if key != 'My_Part_Cast' or 'Crown by Count' in g.interface.items_tree}
    if name in existing:
        return existing[name]
    parts = name in dict(PARTS) or name == BOOLEAN or name in STACK or name in {'My_Openwork','My_Profile_Band'}
    if name in dict(PARTS[:3]):
        keys = dict(PARTS[:3])
    elif parts:
        keys = [name]
    elif name in {'My_Ring', 'My_Profile_Band'}:
        keys = ['My_Ring', 'My_Profile_Band']
    else:
        keys = [key for key in LABELS if key not in dict(PARTS) and key != BOOLEAN]
    missing = [key for key in keys if key not in existing]
    library = PART_LIBRARY if parts else LIBRARY
    with bpy.data.libraries.load(str(library), link=False, clear_asset_data=True) as (source, target):
        if not set(missing).issubset(source.node_groups):
            raise ValueError("Missing design templates")
        target.node_groups = list(missing)
    for key, group in zip(missing, target.node_groups):
        if not group or not group.is_modifier:
            raise ValueError("Cannot load " + key)
        group[TEMPLATE_KEY] = key
        existing[key] = group
    return existing[name]


def group_name(mod):
    if mod.type == 'NODES' and mod.node_group:
        return mod.node_group.get(TEMPLATE_KEY) or mod.node_group.name.split('.')[0]
    return None


def modifier(ob, names):
    if ob:
        return next((m for m in ob.modifiers if group_name(m) in names), None)


def control(md, key):
    return getattr(md.properties.inputs, md.node_group.interface.items_tree[key].identifier)


def source_of(ob):
    if modifier(ob, {'My_Stone'}):
        return ob
    md = modifier(ob, METAL)
    return control(md, 'Stone').value if md else None


def reference(md, stone, detach=False):
    control(md, 'Stone').value = None if detach else stone
    md.node_group = md.node_group
    md.id_data.update_tag()


def activate(context, ob):
    for item in context.selected_objects:
        item.select_set(False)
    ob.select_set(True)
    context.view_layer.objects.active = ob


class JEWEL_OT_part_fit(bpy.types.Operator):
    """Select metal and an active stone to refit. Clear the link to suspend the part and preserve its settings"""
    bl_idname = 'jewel.part_fit'
    bl_label = 'Set Stone Reference'
    bl_options = {'UNDO'}
    detach: bpy.props.BoolProperty(default=False)

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        stone = context.object
        if not self.detach and not modifier(stone, {'My_Stone'}):
            self.report({'WARNING'}, 'Select metal first and a My_Stone object last')
            return {'CANCELLED'}
        targets = [m for ob in context.selected_objects if ob.is_editable
                   and (m := modifier(ob, METAL)) and (self.detach or ob != stone)]
        if not targets:
            self.report({'WARNING'}, 'Select a cast, prongs or cutter')
            return {'CANCELLED'}
        for md in targets:
            reference(md, control(md, 'Stone').value if self.detach else stone, self.detach)
        return {'FINISHED'}


PARENT_KEY = '_jewelry_parts_parent'


class JEWEL_OT_part_group(bpy.types.Operator):
    """Group selected objects under an empty or release them without merging geometry"""
    bl_idname = 'jewel.part_group'
    bl_label = 'Group Jewelry Parts'
    bl_options = {'UNDO'}
    release: bpy.props.BoolProperty(default=False)

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        selected = context.selected_objects
        if self.release:
            members = {o for o in selected if o.parent and o.parent.get(PARENT_KEY)}
            for obj in selected:
                if obj.get(PARENT_KEY):
                    members.update(obj.children)
            if not members or any(not ob.is_editable for ob in members):
                self.report({'WARNING'}, 'Select a parts group or one of its members')
                return {'CANCELLED'}
            parents = {o.parent for o in members}
            for ob in members:
                world = ob.matrix_world.copy()
                ob.parent = None
                ob.matrix_world = world
            for parent in parents:
                if not parent.children and parent.is_editable and parent.type == 'EMPTY' and parent.users == 1:
                    bpy.data.objects.remove(parent, do_unlink=True)
            first = next(iter(members))
            activate(context, first)
            for ob in members:
                ob.select_set(True)
        else:
            if len(selected) < 2 or any(o.parent or not o.is_editable or o.get(PARENT_KEY) for o in selected):
                self.report({'WARNING'}, 'Select at least two editable unparented parts')
                return {'CANCELLED'}
            pivot = context.object if context.object in selected else selected[0]
            parent = bpy.data.objects.new('Jewelry Parts', None)
            parent[PARENT_KEY] = True
            parent.empty_display_type = 'PLAIN_AXES'
            parent.empty_display_size = max(max(ob.dimensions) for ob in selected)*.6 or 1.
            context.collection.objects.link(parent)
            parent.location = pivot.matrix_world.translation
            context.view_layer.update()
            for ob in selected:
                ob.parent = parent
                ob.matrix_parent_inverse = parent.matrix_world.inverted()
            activate(context, parent)
        return {'FINISHED'}


class JEWEL_OT_append_part(bpy.types.Operator):
    """Append only the selected operation to the active stone stack"""
    bl_idname = 'jewel.append_part'
    bl_label = 'Append Component'
    bl_options = {'REGISTER', 'UNDO'}
    part: bpy.props.EnumProperty(items=[(k,v,k) for k,v in STACK.items()])

    @classmethod
    def poll(cls, context):
        ob=context.object
        return bool(context.mode=='OBJECT' and ob and ob.is_editable and ob.type=='MESH' and modifier(ob,{'My_Stone'}))

    def execute(self, context):
        tree=load_group(self.part)
        md=context.object.modifiers.new(STACK[self.part],'NODES')
        md.node_group=tree
        context.object.update_tag()
        return {'FINISHED'}


class JEWEL_OT_create_design(bpy.types.Operator):
    """Add a component or a separate operation to the active mesh"""
    bl_idname = "jewel.create_design"
    bl_label = "Jewelry Component"
    bl_options = {'REGISTER', 'UNDO'}
    design: bpy.props.EnumProperty(name="Design", items=ITEMS)

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        name = self.design
        guide = name in dict(GUIDES)
        source = context.object
        stone = source_of(source) if name in METAL and source and source.select_get() else None
        if guide and (not source or source.type != 'CURVE' or len(source.data.splines) != 1):
            self.report({'WARNING'}, "Select a single-spline curve to copy")
            return {'CANCELLED'}
        if name == BOOLEAN:
            if not source or source.type != 'MESH' or not source.is_editable or not source.select_get() or modifier(source, {'My_Stone', 'My_Part_Cutter'}):
                self.report({'WARNING'}, 'Select the metal to cut')
                return {'CANCELLED'}
            if modifier(source, {BOOLEAN}):
                self.report({'INFO'}, 'Use the existing Metal Boolean modifier')
                return {'FINISHED'}
        if name == CHECK:
            if not source or source.type not in {'CURVE', 'MESH'} or not source.is_editable:
                self.report({'WARNING'}, "Select an editable curve or mesh")
                return {'CANCELLED'}
            if any(group_name(m) == CHECK for m in source.modifiers):
                self.report({'INFO'}, "Validation is already present")
                return {'FINISHED'}
        try:
            group = load_group(name)
        except (OSError, RuntimeError, ValueError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        ob = source
        if name not in {CHECK, BOOLEAN}:
            units = context.scene.unit_settings
            mm = 1. if units.system == 'NONE' else units.scale_length * 1000.
            data = source.data.copy() if guide else bpy.data.meshes.new(LABELS[name])
            ob = bpy.data.objects.new(LABELS[name], data)
            context.collection.objects.link(ob)
            if guide:
                data.bevel_depth = data.extrude = 0
                data.bevel_object = data.taper_object = None
                data.dimensions = '3D'
                from mathutils import Matrix
                location, rotation, scale = source.matrix_world.decompose()
                data.transform(Matrix.Diagonal((*[s * mm for s in scale], 1.)))
                ob.location = location
                ob.rotation_euler = rotation.to_euler()
            else:
                ob.location = context.scene.cursor.location
            ob.scale = (1./mm,) * 3
            for item in context.selected_objects:
                item.select_set(False)
            ob.select_set(True)
            context.view_layer.objects.active = ob
        md = ob.modifiers.new(name, 'NODES')
        md.node_group = group
        if name == BOOLEAN:
            tools = [o for o in context.selected_objects if o != ob and modifier(o, {'My_Part_Cutter','My_Stone_Cutter'})]
            if len(tools) == 1:
                control(md, 'BoolObject').value = tools[0]
            else:
                self.report({'INFO'}, 'Choose BoolObject or BoolCollection in Metal Boolean')
        if name == 'My_Stone':
            control(md,'Width').value = 4.
            control(md,'Length').value = 6.
        if name in METAL:
            if stone and modifier(stone, {'My_Stone'}):
                ob.matrix_world = stone.matrix_world.copy()
                reference(md,stone)
                if stone.parent and stone.parent.get(PARENT_KEY):
                    ob.parent = stone.parent
                    ob.matrix_parent_inverse = stone.matrix_parent_inverse.copy()
                    ob.matrix_basis = stone.matrix_basis.copy()
            if name == 'My_Part_Cutter':
                ob.display_type = 'WIRE'
                ob.hide_render = True
        if name == 'My_Pave':
            self.report({'INFO'}, "Choose a Surface in the modifier")
        ob.update_tag()
        return {'FINISHED'}


class VIEW3D_PT_jewelry_designs(bpy.types.Panel):
    bl_label = "Components"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Jewelry"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        ob = context.object
        grid = layout.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        for name,label in COMPONENTS:
            grid.operator("jewel.create_design", text=label).design = name
        row = layout.row(align=True)
        row.operator('jewel.create_design', text='Cutter').design = 'My_Part_Cutter'
        cut = row.row(align=True)
        cut.enabled = bool(ob and ob.type=='MESH' and not modifier(ob, {'My_Stone','My_Part_Cutter',BOOLEAN}))
        cut.operator('jewel.create_design', text='Add Metal Bool').design = BOOLEAN
        row = layout.row(align=True)
        row.operator('jewel.part_group', text='Group')
        row.operator('jewel.part_group', text='Ungroup').release = True
        if modifier(ob, {'My_Stone'}):
            box=layout.box()
            if not ob.data.vertices:
                box.operator('object.prong_points_to_mesh',text='Create Prong Points')
            box.label(text='Add to active stone stack')
            grid=box.grid_flow(columns=2,even_columns=True,align=True)
            for key,label in STACK.items():
                grid.operator('jewel.append_part',text=label).part=key
        if any(modifier(item, METAL) for item in context.selected_objects):
            row = layout.row(align=True)
            link = row.row(align=True)
            link.enabled = bool(modifier(ob, {'My_Stone'}))
            link.operator('jewel.part_fit', text='Fit to Active')
            row.operator('jewel.part_fit', text='Clear Link').detach = True
        if ob:
            for md in ob.modifiers:
                name = group_name(md)
                if name not in LABELS and name not in STACK:
                    continue
                header, body = layout.panel("jewel_controls_" + md.name, default_closed=name == CHECK)
                header.label(text=LABELS.get(name) or STACK[name], icon='GEOMETRY_NODES')
                if not body:
                    continue
                if name=='My_Profile_Band' and md.node_group.get('soul_shoulders'):
                    row=body.row(align=True)
                    for two,label in ((False,'Axis'),(True,'Outlines')):
                        op=row.operator('jewel.shoulders',text=label)
                        op.outlines=two
                        op.relation='FREE' if control(md,'Independent').value else 'TURN' if control(md,'Turn Z 180').value else 'MIRROR'
                body.use_property_split = True
                linked = name in METAL and control(md,'Stone').value
                if linked and not modifier(linked, {'My_Stone'}):
                    body.label(text="Use a My_Stone object",icon='ERROR')
                for s in md.node_group.interface.items_tree:
                    if s.item_type != 'SOCKET' or s.in_out != 'INPUT' or s.hide_in_modifier:
                        continue
                    # Inputs without a meaning for this cut, tip or cast type are hidden, as in the modifier panel.
                    if not md.is_input_visible(s.identifier):
                        continue
                    if s.name.startswith('Fit ') and linked:
                        continue
                    if name == 'My_Part_Cast':
                        style = control(md, 'Type').value
                        if s.parent.name in {'Bezel','Basket','Crown'} and s.parent.name != style:
                            continue
                        if s.name.startswith('Crown ') and style != 'Crown':
                            continue
                    if name == 'My_Part_Prongs' and s.name.startswith('Claw ') and control(md,'Tip').value!='Claw':
                        continue
                    value = getattr(md.properties.inputs, s.identifier, None)
                    if value is not None and hasattr(value, 'value'):
                        body.prop(value, 'value', text=s.name)
        header, guides = layout.panel('jewelry_guides',default_closed=True)
        header.label(text='Along a curve')
        if guides:
            grid = guides.grid_flow(columns=2, even_columns=True, align=True)
            grid.enabled = bool(ob and ob.type == 'CURVE')
            for name,label in GUIDES:
                grid.operator("jewel.create_design", text=label).design = name
            guides.operator("jewel.contour_layout", text="Contour Layout", icon='MOD_ARRAY')
        header, templates = layout.panel('jewelry_templates',default_closed=True)
        header.label(text='Complete designs')
        if templates:
            grid = templates.grid_flow(columns=2, even_columns=True, align=True)
            for name,label in MESHES:
                if name not in dict(COMPONENTS) and name != "My_Ring":
                    grid.operator("jewel.create_design", text=label).design = name
        if ob and ob.type in {'MESH', 'CURVE'}:
            layout.operator("jewel.create_design", text="Add Validation").design = CHECK
        if ob and ob.type == 'MESH' and not modifier(ob, {'My_Stone','My_Part_Cutter'}):
            row = layout.row(align=True)
            row.operator("jewel.check_metal", text="Check Metal")
            row.operator("jewel.export_metal_stl", text="Metal STL")


CLASSES = (JEWEL_OT_append_part, JEWEL_OT_part_fit, JEWEL_OT_part_group, JEWEL_OT_create_design, VIEW3D_PT_jewelry_designs)


def register():
    for cls in CLASSES:
        if not cls.is_registered:
            bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
