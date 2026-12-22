from pathlib import Path
import sys,bpy,bmesh
base=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(base))
import jewelry_suite as suite
from jewelry_suite import design_panel as p, shoulders
c=bpy.context
assert bpy.app.background and not bpy.data.filepath
bpy.ops.wm.read_factory_settings(use_empty=True)
c.scene.unit_settings.system='NONE'
suite.register()
def test(ob):
    c.view_layer.update()
    bm=bmesh.new()
    bm.from_mesh(ob.evaluated_get(c.evaluated_depsgraph_get()).data)
    bad=sum(not e.is_manifold for e in bm.edges)
    zero=sum(f.calc_area()<1e-9 for f in bm.faces)
    top=max(v.co.z for v in bm.verts)
    print('mesh',len(bm.verts),bad,zero,round(top,3),round(bm.calc_volume(),3))
    for sign in (1,-1):
        vs=[v.co.y for v in bm.verts if v.co.z>9.55 and v.co.x*sign>0 and abs(v.co.x)<1.6]
        if vs:print(sign,round((max(vs)+min(vs))/2,4))
    assert not bad and bm.calc_volume(signed=True)>0
    bm.free()
    return top
for i in range(2):
    c.scene.cursor.location=(i*26,0,0)
    bpy.ops.jewel.create_design(design='My_Profile_Band')
    ob=c.object
    md=ob.modifiers[0]
    ob.name=['Axis','Outlines'][i]
    before=test(ob)
    for relation in ['MIRROR','TURN','FREE']:
        assert bpy.ops.jewel.shoulders(outlines=bool(i),relation=relation)=={'FINISHED'}
        print('mode',i,relation)
        top=test(ob)
        assert top>before+.3
    guide=p.control(md,'Right outer' if i else 'Right path').value
    pt=guide.data.splines[0].bezier_points[-1]
    pt.co.z+=.5
    assert abs(test(ob)-top-.5)<.002
    pt.co.z-=.5
    p.control(md,'Independent').value=False
    ob.update_tag()
    for k in ['Left path','Left outer']:
        if p.control(md,k).value:p.control(md,k).value.hide_set(True)
(base/'dist/qa').mkdir(parents=True,exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(base/'dist/qa/Shoulders.blend'),compress=True)
print('PASS: two profiles and three relations')
