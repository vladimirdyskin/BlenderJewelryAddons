"""Create an editable sample file from an independent append of published assets.

Use factory startup in background and pass library path, new file and preview PNG after --.
"""
import math
from pathlib import Path
import runpy
import sys
import bpy


def create(library, output, preview, arrange=None):
    assert bpy.app.background and not bpy.data.filepath
    if output.exists() or output.resolve()==library.resolve():
        raise FileExistsError(output)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d = bpy.data
    sc = bpy.context.scene
    sc.name = 'Jewelry | Parametric studies'
    sc.unit_settings.system = 'NONE'
    script, key = ('gn_designs_publish.py','DESIGNS') if arrange else ('gn_parametric_publish.py','ASSETS')
    assets = runpy.run_path(str(Path(__file__).resolve().parents[1]/'nodes'/script))[key]
    with d.libraries.load(str(library),link=False) as (src,dst):
        assert set(assets).issubset(src.node_groups)
        dst.node_groups = list(assets)
    for g in d.node_groups:
        if g.asset_data:
            g.asset_clear()
    for o in d.objects:
        if o.asset_data:
            o.asset_clear()

    def collection(name):
        c = d.collections.new(name)
        sc.collection.children.link(c)
        return c

    def obj(coll,name,data,location):
        ob = d.objects.new(name,data)
        coll.objects.link(ob)
        ob.location = location
        return ob

    def material(name,color,metal=0.,rough=0.22,coat=0.):
        mat = d.materials.new(name)
        mat.diffuse_color=(*color,1)
        bs=mat.node_tree.nodes.get('Principled BSDF')
        for key,val in [('Base Color',(*color,1)),('Metallic',metal),('Roughness',rough),('Coat Weight',coat)]:
            bs.inputs[key].default_value=val
        return mat

    gold=material('Champagne gold',(0.92,0.53,0.18),0.94,0.19)
    silver=material('Polished platinum',(0.74,0.79,0.85),0.97,0.19)
    teal=material('Lagoon',(0.012,0.27,0.34),0.55,0.10,0.55)
    pale=material('Ice',(0.51,0.77,0.89),0.65,0.09,0.65)
    green=material('Tourmaline',(0.012,0.26,0.135),0.56,0.10,0.7)
    for gem, index in [(pale,2.41),(teal,1.73),(green,1.62)]:
        shader=gem.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Metallic'].default_value=0.12
        shader.inputs['IOR'].default_value=index
        shader.inputs['Transmission Weight'].default_value=0.86
        shader.inputs['Roughness'].default_value=0.035
    # Shading is local to the example. No edits are written to the library.
    for name,mat in [('SampleGem',pale),('SingleProng',gold),('RWPRound',pale),
                     ('Unit Pear',teal),('Unit Emerald',green)]:
        ob=d.objects[name]
        ob.data.materials.clear()
        ob.data.materials.append(mat)

    def attach(ob,group,**values):
        md=ob.modifiers.new(group,'NODES')
        md.node_group=d.node_groups[group]
        for key,val in values.items():
            sock=md.node_group.interface.items_tree[key]
            getattr(md.properties.inputs,sock.identifier).value=val
        ob.update_tag()
        return md

    def path(coll,name,xyz,loc):
        data=d.curves.new(name,'CURVE')
        data.dimensions='3D'
        sp=data.splines.new('POLY')
        sp.points.add(len(xyz)-1)
        for point,co in zip(sp.points,xyz):
            point.co=(*co,1.)
        return obj(coll,name,data,loc)

    def block(coll,name,size,loc,mat):
        data=d.meshes.new(name)
        x,y,z=[u/2 for u in size]
        data.from_pydata([(i,j,k) for k in (-z,z) for i,j in ((-x,-y),(x,-y),(x,y),(-x,y))],
                         [],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        data.update()
        data.materials.append(mat)
        return obj(coll,name,data,loc)

    if arrange:
        row=arrange(d,collection,obj,attach,path,gold,silver)
    else:
        main=collection('01 | Graduated band')
        row=obj(main,'Edit diameter and stone list',d.meshes.new('Band carrier'),(-13,2.3,8.45))
        row.rotation_euler=(math.radians(42),0,math.radians(-19))
        attach(row,'My_Ring_Row', Material=gold)
        attach(row,'My_Validation')
        pins=collection('02 | Settings')
        for x,cut,w,l,kind,mat in [
            (-21,'Pear',4.6,7.3,'Wall',gold),(-12.5,'Round',5.0,5.0,'Basket',silver),
            (-3.3,'Emerald',4.9,6.4,'Bezel',gold)]:
            ob=obj(pins,cut+' | '+kind,d.meshes.new(cut+' carrier'),(x,-12.1,3.8))
            ob.rotation_euler.x=0.19
            attach(ob,'My_Setting',Cut=cut,Width=w,Length=l,Type=kind,Prongs=kind!='Bezel',
                   Material=mat,**{'Prong Diameter':0.76,'Wall':0.6})
        pave=collection('03 | Surface pave')
        base=block(pave,'Surface for pave',(19.4,6.6,1.6),(13,-12,0.81),gold)
        bevel=base.modifiers.new('Round edges','BEVEL')
        bevel.width=0.52
        bevel.segments=5
        guide=path(pave,'Edit rows and size',[(-8.6,0,2.2),(8.6,0,2.2)],(13,-12,0))
        attach(guide,'My_Pave',Surface=base,Rows=3,Gap=0.13,**{'Row Gap':0.13,'Gem Size':1.65,'Seat Offset':0.06})
        chain=collection('04 | Chain')
        trace=path(chain,'Edit chain path',[(x,0.0031*x*x,0) for x in range(-26,27)],(0,14.0,1.7))
        attach(trace,'My_Chain',Material=gold)
        motif=collection('05 | Rosette')
        pts=[]
        for j in range(121):
            t=j/120
            a=-math.pi/2+math.tau*1.23*t
            r=2.95*(1-t)+0.44
            pts.append((r*math.cos(a),r*math.sin(a)+0.45,0))
        scroll=path(motif,'Edit scroll and repeats',pts,(12.6,2.6,0.35))
        attach(scroll,'My_Ornament',Count=8,Radius=5.6,Width=0.64,Thickness=0.52,Material=gold)
        center=obj(motif,'Rosette center',d.meshes.new('Center carrier'),(12.6,2.6,2.4))
        attach(center,'My_Setting',Cut='Round',Width=4.4,Type='Bezel',Prongs=False,Material=gold)
        study=collection('06 | Separate generators (hidden)')
        plain=obj(study,'Plain ring',d.meshes.new('Plain carrier'),(0,0,0))
        attach(plain,'My_Ring',Material=silver,**{'Top Width':5.,'Top Thickness':2.})
        simple=path(study,'GemTestCurve',[(-12,0,0),(12,0,0)],(0,0,14))
        attach(simple,'Gems List on Curve',List='1.2x6, 1.6x2')
        study.hide_render=True
        study.hide_viewport=True

    studio=collection('07 | Studio')
    bg=material('Slate',(0.006,0.011,0.020),0.,0.67)
    block(studio,'Backdrop',(160,120,0.6),(0,0,-0.30),bg)
    sc.world=d.worlds.new('Soft studio')
    sc.world.color=(0.32,0.36,0.42)
    for x,y,z,energy,span,depth in [(-26,18,36,26500,29,11),(28,10,24,17000,9,25),
                                    (4,-27,20,17000,35,4),(0,6,42,7500,7,7)]:
        light=obj(studio,'Softbox',d.lights.new('Softbox','AREA'),(x,y,z))
        if arrange:
            light.location *= 2.1
            energy *= 4.4
            span *= 2.
            depth *= 2.
        light.data.shape='RECTANGLE'
        light.data.size=span
        light.data.size_y=depth
        light.data.energy=energy
        light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
    cam=obj(studio,'Top',d.cameras.new('Top'),(0,0.6,80))
    cam.data.type='ORTHO'
    cam.data.ortho_scale=122 if arrange else 56
    sc.camera=cam
    sc.render.engine='CYCLES'
    sc.cycles.samples=32
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=12
    sc.cycles.transmission_bounces=10
    sc.render.resolution_percentage=100
    sc.render.resolution_x=1680 if arrange else 1440
    sc.render.resolution_y=920 if arrange else 1000
    sc.render.image_settings.file_format='PNG'
    sc.render.filepath='//Preview.png'
    for screen in d.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.overlay.show_overlays=False
                space.shading.color_type='MATERIAL'
                space.region_3d.view_perspective='ORTHO'
                space.region_3d.view_rotation=(1,0,0,0)
                space.region_3d.view_location=(0,0,1)
                space.region_3d.view_distance=80 if arrange else 39
            elif area.type=='PROPERTIES':
                area.spaces.active.context='MODIFIER'
    bpy.context.view_layer.objects.active=row
    row.select_set(True)
    bpy.context.view_layer.layer_collection.children[studio.name].hide_viewport=True
    bpy.context.view_layer.update()
    assert len(row.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons)>1000
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    sc.render.filepath=str(preview)
    bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    create(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
