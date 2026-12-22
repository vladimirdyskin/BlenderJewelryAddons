"""Editable exploded views and matching assemblies, in local millimeters."""
import math
from pathlib import Path
import sys
import bpy


def create(output, preview):
    assert bpy.app.background and not bpy.data.filepath and not output.exists()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from jewelry_suite import design_panel as api
    api.register()
    d,c=bpy.data,bpy.context
    sc=c.scene
    sc.unit_settings.system='NONE'

    def material(name,color,metallic,roughness):
        m=d.materials.new(name)
        m.diffuse_color=(*color,1.)
        shader=m.node_tree.nodes['Principled BSDF']
        for key,v in [('Base Color',m.diffuse_color),('Roughness',roughness),('Metallic',metallic)]:
            shader.inputs[key].default_value=v
        return m

    def setting(row,joined):
        y=5.9 if row==0 else -5.9
        cut='Round' if row==0 else 'Pear'
        width=7. if row==0 else 6.
        title=cut+(' | Group' if joined else ' | Parts')
        coll=d.collections.new(title)
        sc.collection.children.link(coll)
        c.view_layer.active_layer_collection=c.view_layer.layer_collection.children[coll.name]
        def add(key,x,**values):
            assert bpy.ops.jewel.create_design(design=key)=={'FINISHED'}
            ob=c.object
            ob.name=title+' | '+ob.name.split('.')[0]
            ob.location=(17.4 if joined else x,y,6.)
            ob.rotation_euler=(math.radians(28),0.,math.radians(-14))
            for key,val in values.items():
                api.control(ob.modifiers[0],key).value=val
            ob.update_tag()
            c.view_layer.update()
            return ob
        stone=add('My_Stone',-17.4,Cut=cut,Width=width,Length=8.6)
        cast=add('My_Part_Cast',-5.8,Material=gold,Type='Basket' if not row else 'Wall',
                 **{'Cast Thickness':.68,'Rail':.72})
        pins=add('My_Part_Prongs',5.8,Material=gold,Count=6,**{'ø':.92})
        objects=[stone,cast,pins]
        if joined:
            api.activate(c,stone)
            for o in objects:
                o.select_set(True)
            assert bpy.ops.jewel.part_group()=={'FINISHED'}
            c.object.name=title
        for o in (cast,pins):
            assert api.source_of(o)==stone
            assert o.evaluated_get(c.evaluated_depsgraph_get()).data.polygons
        return stone

    gold=material('Gold',(.98,.56,.19),.94,.19)
    for row in (0,1):
        for joined in (False,True):
            stone=setting(row,joined)
            if row==0 and not joined:
                active=stone
    for key,color in [('RWPRound',(.12,.48,.72)),('Unit Pear',(.015,.39,.22))]:
        mat=material(key,color,.14,.055)
        bs=mat.node_tree.nodes['Principled BSDF']
        bs.inputs['Transmission Weight'].default_value=.82
        bs.inputs['IOR'].default_value=1.94
        mesh=d.objects[key].data
        mesh.materials.clear()
        mesh.materials.append(mat)
    studio=d.collections.new('Studio')
    sc.collection.children.link(studio)
    c.view_layer.active_layer_collection=c.view_layer.layer_collection.children[studio.name]
    bpy.ops.mesh.primitive_plane_add(size=110)
    c.object.data.materials.append(material('Slate',(.007,.013,.023),0.,.68))
    sc.world=d.worlds.new('Studio')
    sc.world.color=(.29,.33,.39)
    for x,y,z,power,a,b in [(-24,10,32,18000,23,6),(20,8,23,13000,6,22),(0,-25,22,14000,26,5),(-5,12,39,7200,8,6)]:
        bpy.ops.object.light_add(type='AREA',location=(x,y,z))
        light=c.object
        light.data.shape='RECTANGLE'
        light.data.size,light.data.size_y,light.data.energy=a,b,power
        light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add(location=(0.,.5,60.))
    sc.camera=c.object
    sc.camera.data.type='ORTHO'
    sc.camera.data.ortho_scale=47
    sc.render.engine='CYCLES'
    sc.cycles.samples=28
    sc.cycles.use_denoising=True
    sc.cycles.transmission_bounces=10
    sc.render.resolution_x,sc.render.resolution_y=1440,770
    sc.render.resolution_percentage=100
    sc.render.filepath='//Preview.png'
    c.view_layer.active_layer_collection=c.view_layer.layer_collection
    c.view_layer.layer_collection.children[studio.name].hide_viewport=True
    api.activate(c,active)
    c.view_layer.update()
    for screen in d.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.overlay.show_relationship_lines=False
                space.shading.color_type='MATERIAL'
                space.region_3d.view_perspective='ORTHO'
                space.region_3d.view_rotation=(1,0,0,0)
                space.region_3d.view_location=(0,0,5)
                space.region_3d.view_distance=35
            elif area.type=='PROPERTIES':
                area.spaces.active.context='MODIFIER'
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    sc.render.filepath=str(preview)
    bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    create(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
