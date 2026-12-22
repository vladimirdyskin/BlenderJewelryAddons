"""Regression for linked parts and the independent modifier stack."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector
base=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(base))
import jewelry_suite as suite
from jewelry_suite import design_panel as dp
c=bpy.context
ops=bpy.ops
def add(k):
    assert ops.jewel.create_design(design=k)=={'FINISHED'}
    c.view_layer.update()
    return c.object
def vertices(o,frame):
    c.view_layer.update()
    ob=o.evaluated_get(c.evaluated_depsgraph_get())
    mat=frame.matrix_world.inverted() @ ob.matrix_world
    return [mat@v.co for v in ob.data.vertices]
def check():
    assert bpy.app.background and not bpy.data.filepath
    ops.wm.read_factory_settings(use_empty=True)
    c.scene.unit_settings.system='NONE'
    suite.register()
    s=add('My_Stone')
    parts=[add(k) for k in ('My_Part_Cast','My_Part_Prongs','My_Part_Cutter')]
    basepts=[vertices(o,s) for o in parts]
    assert all(basepts)
    s.location=(3,-2,4)
    s.rotation_euler=(0.4,-0.1,1.2)
    s.scale=(1.3,1.3,1.3)
    for hide in [False,True,False]:
        s.hide_set(hide)
        for obj,pts in zip(parts,basepts):
            new=vertices(obj,s)
            assert len(new)==len(pts) and max((a-b).length for a,b in zip(pts,new))<.0001
    print('PASS: location, rotation, scale, hide')
    dp.activate(c,s)
    for o in parts:o.select_set(True)
    assert ops.object.duplicate()=={'FINISHED'}
    dup=c.object
    assert dup!=s
    copies=[o for o in c.selected_objects if o!=dup]
    assert len(copies)==3 and all(dp.source_of(o)==dup for o in copies)
    dp.activate(c,parts[1])
    assert ops.object.duplicate()=={'FINISHED'}
    dup=c.object
    assert dp.source_of(dup)==s
    dp.control(dup.modifiers[0],'Only Prong').value=1
    assert dp.control(parts[1].modifiers[0],'Only Prong').value==0
    print('PASS: assembly and prong duplication')
    dp.activate(c,s)
    assert ops.object.prong_points_to_mesh()=={'FINISHED'}
    before=vertices(parts[1],s)
    assert len(s.data.vertices)==4
    ops.object.mode_set(mode='EDIT')
    ops.mesh.select_all(action='SELECT')
    assert ops.mesh.jewel_prong_override(key='above',above=.45)=={'FINISHED'}
    ops.object.mode_set(mode='OBJECT')
    after=vertices(parts[1],s)
    assert max(v.z for v in after)>max(v.z for v in before)+.35
    print('PASS: overrides through separate stone')

    ops.wm.read_factory_settings(use_empty=True)
    c.scene.unit_settings.system='NONE'
    st=add('My_Stone')
    counts=[]
    for key in dp.STACK:
        assert ops.jewel.append_part(part=key)=={'FINISHED'}
        counts.append(len(vertices(st,st)))
        print(key,counts[-1])
    assert counts[1]>counts[0]>0 and counts[2]>0 and counts[2]!=counts[1]
    assert len(st.modifiers)==4 and len(c.scene.objects)==1
    print('PASS: stack')
    suite.unregister()
check()
