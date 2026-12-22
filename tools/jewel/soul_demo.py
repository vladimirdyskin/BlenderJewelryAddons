"""Generate the isolated Soul review file with three editable scenes."""
from pathlib import Path
from math import pi
from mathutils import Vector
import bpy,sys

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
import jewelry_suite as suite
from jewelry_suite import design_panel as panel,hollow as h,shoulders
output=root/'dist'/'demo'
ops=bpy.ops
c=bpy.context
gold=(.82,.50,.20,1)
silver=(.55,.66,.76,1)
opal=(.10,.50,.63,1)

def init(title):
    scene=c.scene
    scene.name=title
    scene.unit_settings.system='NONE'
    scene.render.engine='BLENDER_WORKBENCH'
    scene.render.resolution_x=1200
    scene.render.resolution_y=560
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    world=bpy.data.worlds.new('Slate')
    world.color=(.038,.05,.068)
    scene.world=world
    shade=scene.display.shading
    shade.light='STUDIO'
    shade.color_type='OBJECT'
    shade.show_cavity=True
    shade.cavity_type='BOTH'
    shade.curvature_ridge_factor=1.35
    shade.curvature_valley_factor=1.4
    cam=bpy.data.objects.new('Review',bpy.data.cameras.new('Ortho'))
    scene.collection.objects.link(cam)
    cam.data.type='ORTHO'
    scene.camera=cam
    cam.hide_set(True)
    return scene

def render(label,scale,view,center=(0,0,0),save_view=False):
    scene=c.scene
    cam=scene.camera
    cam.location=Vector(center)+Vector(view).normalized()*70
    cam.rotation_euler=(0,0,0) if view==(0,0,1) else (-Vector(view)).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=scale
    scene.render.filepath=str(output/(label+'.png'))
    c.view_layer.update()
    ops.render.render(write_still=True)
    if save_view:
        scene['soul_view']=[*center,*cam.rotation_euler.to_quaternion(),float(scale)]
    scene.render.filepath='//'

def add(name,x=None,color=gold):
    if x is not None:c.scene.cursor.location=(x,0,0)
    assert ops.jewel.create_design(design=name)=={'FINISHED'}
    ob=c.object
    ob.color=color
    c.view_layer.update()
    return ob

def values(md,**args):
    for key,value in args.items():panel.control(md,key).value=value
    md.id_data.update_tag()
    c.view_layer.update()

def material(label,color):
    m=bpy.data.materials.new(label)
    m.diffuse_color=color
    return m

def parts():
    scene=init('01 | Components')
    s=add('My_Stone',-4.4,opal)
    values(s.modifiers[0],**{'Width':5.,'Stone Material':material('Aqua',opal)})
    cast=add('My_Part_Cast')
    values(cast.modifiers[0],Type='Basket')
    pins=add('My_Part_Prongs')
    values(pins.modifiers[0],Count=6,**{'ø':.65})
    panel.activate(c,s)
    ops.object.prong_points_to_mesh()
    assert len(s.data.vertices)==6
    for v in s.data.vertices:v.select=v.index==0
    ops.object.mode_set(mode='EDIT')
    ops.mesh.jewel_prong_override(key='above',above=.32)
    ops.mesh.jewel_prong_override(key='diameter',diameter=.78)
    ops.object.mode_set(mode='OBJECT')
    second=add('My_Stone',4.4,silver)
    values(second.modifiers[0],Cut='Oval',Width=4.5,Length=6.2)
    for k in ['Part Cast Blank','My_Stone_Prongs']:
        assert ops.jewel.append_part(part=k)=={'FINISHED'}
    values(second.modifiers[1],Type='Wall')
    values(second.modifiers[2],Tip='Claw')
    panel.activate(c,s)
    c.scene.cursor.location=(0,0,0)
    render('Components-top',18,(0,0,1))
    render('Components',18,(.06,-1,.72),(0,0,-.75),True)
    return scene

def bands():
    ops.scene.new(type='NEW')
    scene=init('02 | Shoulders')
    for i in range(2):
        ob=add('My_Profile_Band',[-13,13][i],gold if i else silver)
        ob.name=['Single axis','Inner and outer'][i]
        shoulders.setup(c,ob,bool(i),turn=bool(i))
    c.scene.cursor.location=(0,0,0)
    render('Shoulders-top',58,(0,0,1))
    render('Shoulders',58,(.08,-1,.23),(0,0,1),True)
    return scene

def biza():
    ops.scene.new(type='NEW')
    scene=init('03 | Hollow and Biza')
    for i in range(2):
        ob=add('My_Profile_Band',(-25,0)[i],gold)
        ob.name=['Pocket','Pocket with plate'][i]
        values(ob.modifiers[0],**{'Width':4.,'Top Width':11.,'Top Thickness':4.2,'Thickness':1.6,'Edge Radius':.12})
        opt=ob.soul_hollow
        opt.arc=pi if i==0 else pi*4/3
        opt.taper=0 if i==0 else 2.
        for action in ('BUILD','CUT'):
            assert ops.jewel.hollow(action=action)=={'FINISHED'}
        if i:
            opt.mode='PINS'
            for action in ('PLATE','PATTERN','SEAT'):
                assert ops.jewel.hollow(action=action)=={'FINISHED'}
            plate=ob['soul_plate']
            plate.color=silver
            ob['soul_seat'].color=gold
            values(plate.modifiers[0],**{'Shape':'Oval','Staggered':True,'Hole Angle':.52,'Hole Length':2.,'Hole Width':1.1,'Bar Width':.46,'Frame Width':.67})
            separate=plate.copy()
            separate.data=plate.data.copy()
            c.collection.objects.link(separate)
            separate.name='Biza | loose example'
            separate.location=(25,0,0)
            values(separate.modifiers[0],**{'Shape':'Diamond','Hole Angle':0.,'Hole Length':2.6,'Hole Width':1.8})
    c.scene.cursor.location=(0,0,0)
    render('Biza-top',81,(0,0,1))
    render('Biza',81,(.18,-1,-.55),(0,0,1),True)
    return scene

def samples():
    ops.scene.new(type='NEW')
    scene=init('04 | Openwork')
    group=panel.load_group('My_Openwork')
    for column,shape in enumerate(('Diamond','Square','Circle','Oval')):
        for row in range(2):
            ops.mesh.primitive_cube_add(size=1,location=((column-1.5)*27,(.5-row)*19,0))
            ob=c.object
            ob.name=shape+(' | staggered' if row else ' | straight')
            ob.data.transform(__import__('mathutils').Matrix.Diagonal((25.4,16.6,1.,1.)))
            ob.color=gold if not row else silver
            md=ob.modifiers.new('Openwork','NODES')
            md.node_group=group
            values(md,**{'Shape':shape,'Hole Length':3.1,'Hole Width':2.,'Bar Width':.6,
                         'Staggered':bool(row),'Hole Angle':.47124 if shape in ('Diamond','Oval') else 0.})
    render('Openwork',113,(0,0,1),save_view=True)


def configure(scene):
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            space=area.spaces.active
            rv=space.region_3d
            if not rv:continue
            rv.view_location=scene['soul_view'][:3]
            rv.view_rotation=scene['soul_view'][3:7]
            rv.view_perspective='ORTHO'
            rv.view_distance=scene['soul_view'][7]*.67
            space.shading.color_type='OBJECT'
            space.shading.show_cavity=True
            space.overlay.show_floor=False
            space.overlay.show_axis_x=False
            space.overlay.show_axis_y=False
            space.overlay.show_cursor=False
            space.clip_start=.005
            if not bpy.app.background:space.show_region_ui=True

if __name__=='__main__':
    assert bpy.app.background and not bpy.data.filepath
    ops.wm.read_factory_settings(use_empty=True)
    output.mkdir(parents=True,exist_ok=True)
    c.preferences.filepaths.save_version=0
    suite.register()
    first=parts()
    bands()
    samples()
    demo=biza()
    configure(demo)
    c.view_layer.update()
    ops.wm.save_as_mainfile(filepath=str(output/'Soul.blend'),compress=True)
    suite.unregister()
    ops.wm.read_factory_settings(use_empty=True)
