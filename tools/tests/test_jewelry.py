"""Blender --factory-startup --background --python-exit-code 1 --python tools/tests/test_jewelry.py -- /path/to/staged.blend"""
from pathlib import Path
import runpy
import sys

import bmesh
import bpy

assert bpy.app.background and not bpy.data.filepath
root = Path(__file__).resolve().parents[1]
publish = runpy.run_path(str(root / 'nodes/gn_parametric_publish.py'))
library = Path(sys.argv[-1]) if '--' in sys.argv else Path.home()/'Documents/Blender/AssetLibrary/MyAssets.blend'
with bpy.data.libraries.load(str(library),link=False) as (src,dst):
    assert set(publish['ASSETS']).issubset(src.node_groups)
    dst.node_groups = list(publish['ASSETS'])


def make(name):
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.collection.objects.link(obj)
    attach(obj,name)
    return obj


def attach(obj,name):
    md = obj.modifiers.new(name,'NODES')
    md.node_group = bpy.data.node_groups[name]
    return md


def param(mod,key):
    return getattr(mod.properties.inputs,mod.node_group.interface.items_tree[key].identifier)


def check(obj, count, **values):
    for key,v in values.items():
        param(obj.modifiers[0],key).value = v
    obj.update_tag()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(dg).data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    vol = bm.calc_volume(signed=True)
    bad = sum(not e.is_manifold for e in bm.edges)
    bm.free()
    gems = [(i.object.original.name,i.matrix_world.translation.copy()) for i in dg.object_instances
            if i.is_instance and i.parent.original == obj and 'gem' in i.object.original]
    warnings = [w.message for m in obj.modifiers for w in m.node_warnings]
    print(obj.name,values,len(gems),len(mesh.polygons),bad,round(vol,4),warnings)
    assert len(gems)==count and bad==0 and vol>0
    return vol,gems,warnings


row = make('My_Ring_Row')
validation = attach(row,'My_Validation')
v0,gems,initial_warnings = check(row,8)
assert all(n == 'SampleGem' and abs(p.length-10.5)<0.001 for n,p in gems)
assert not initial_warnings, initial_warnings
v1 = check(row,8,**{'Cut Seats':False})[0]
v2 = check(row,8,Prongs=False)[0]
assert v1>v0+1 and v1>v2
v3 = check(row,8,**{'Cut Seats':True})[0]
assert v3<v2 and v3<v0
assert abs(check(row,0,**{'Show Stones':False,'Prongs':True})[0]-v0)<0.01
_,gems,_ = check(row,8,**{'Show Stones':True,'Inner Diameter':20.})
assert all(abs(p.length-11.5)<0.001 for _,p in gems)
_,gems,_ = check(row,7,List='1.2x4, 1.5x2, 2x1',**{'Top Width':4.,'Top Thickness':2.})
assert abs(max(p.z for _,p in gems)-12)<0.001
assert any('No row' in msg for msg in check(row,0,List='7x10,10x2')[2])
assert any('centers are closer' in msg for msg in check(row,3,List='1.2x3',Gap=0.01)[2])
check(row,1,List='1.8x1',Gap=0.15)
check(row,2,List='1.8x2')
setting = make('My_Setting')
baseline = check(setting,1)[0]
bpy.ops.mesh.primitive_cube_add(size=2)
host = bpy.context.object
attach(host,'My_Setting')
assert abs(check(host,1)[0]-baseline)<0.001
menu = next(n for n in bpy.data.node_groups['My_Stone'].nodes if n.type=='MENU_SWITCH')
cuts = [item.name for item in menu.enum_items]
assert len(cuts)>=18
for name in cuts:
    _,gems,_=check(setting,1,Cut=name,Width=3.,Length=4.)
    assert gems[0][0]==('RWPRound' if name=='Round' else 'Unit '+name)
check(setting,1,Cut='Emerald',Type='Bezel',Prongs=False,Length=5.)
check(setting,1,Cut='Round',Type='Crown',Prongs=True)
check(setting,1,Cut='Emerald',Tip='Claw',Type='Basket')
groups = {n:len(bpy.data.node_groups[n].nodes) for n in publish['ASSETS']}
assert publish['build']()==groups
assert publish['build']()==groups
assert [param(setting.modifiers[0],key).value for key in ('Cut','Tip','Type')]==['Emerald','Claw','Basket']
assert param(row.modifiers[0],'List').value=='1.8x2'
check(row,2)
check(setting,1)
print('Independent append, list, booleans, validation, cuts and rebuild passed')
