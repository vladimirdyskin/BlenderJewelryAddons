from pathlib import Path
import bpy,sys,bmesh,time
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from jewelry_suite import hollow as h
from jewelry_suite import design_panel as p
c=bpy.context
assert bpy.app.background and not bpy.data.filepath
bpy.ops.wm.read_factory_settings(use_empty=True)
c.scene.unit_settings.system='NONE'
p.register()
bpy.ops.jewel.create_design(design='My_Profile_Band')
body=c.object
for k,v in {'Width':4.,'Top Width':11.,'Top Thickness':4.2,'Thickness':1.6,'Edge Radius':.12}.items():
    p.control(body.modifiers[0],k).value=v
body.update_tag()
c.view_layer.update()
dg=c.evaluated_depsgraph_get()
mesh=bpy.data.meshes.new_from_object(body.evaluated_get(dg))
for v in mesh.vertices:
    v.co.y+=.04*v.co.x
mesh.update()
for wall,arc,taper in [(.7,h.pi,0),(1,4*h.pi/3,2.8)]:
    start=time.time()
    result,data=h.carve(mesh,wall,arc,taper)
    print('Cutter',len(result.vertices),len(data['rows']),data['sampled'],max(map(max,data['depth'])),round(time.time()-start,2))
    assert data['sampled']>=wall
    assert abs(sum(data['rows'][0][1:])-sum(data['rows'][-1][1:]))>.1
    assert abs(data['rows'][-1][0]/data['radius']-arc/2)<.001
    assert (max(data['depth'][0])<=0)==bool(taper)
try:h.carve(mesh,6,h.pi,0)
except ValueError:print('PASS: refused insufficient thickness')
else:raise AssertionError()
def stats(ob):
    c.view_layer.update()
    bm=bmesh.new()
    bm.from_mesh(ob.evaluated_get(c.evaluated_depsgraph_get()).data)
    vol=bm.calc_volume(signed=True)
    print(ob.name,len(bm.verts),vol,'nonmanifold',sum(not e.is_manifold for e in bm.edges),flush=True)
    assert len(bm.faces) and all(e.is_manifold for e in bm.edges) and vol>0
    bm.free()
    return vol
before=stats(body)
h.generate(c,body,.7,h.pi,0.)
assert stats(body)==before
h.cut(body)
assert stats(body)<before
plate=h.plate(c,body,.1,.45)
v=stats(plate)
pat=h.pattern(plate)
assert stats(plate)<v
for k,v in {'Bar Width':.38,'Shape':'Oval','Staggered':True,'Hole Length':1.75,'Hole Width':.88,'Hole Angle':.46}.items():
    p.control(pat,k).value=v
plate.update_tag()
after=stats(plate)
h.generate(c,body,.8,4*h.pi/3,2.)
assert stats(plate)==after
assert h.plate(c,body,.1,.45)==plate and abs(p.control(pat,'Bar Width').value-.38)<.0001
assert stats(plate)!=after
print('PASS: independent refresh and pattern')
for mode in ['STEP','PINS','MANUAL']:
    guide=None
    if mode=='MANUAL':
        m=bpy.data.meshes.new('Points')
        m.from_pydata([(0,3,9),(3,-4,8)],[],[])
        guide=h.make(c,'Guide',m,body)
    seat=h.supports(c,body,mode,.65,4,guide)
    stats(seat)
    if guide:assert len(seat.data.vertices)==16
print('PASS: perimeter step, automatic and manual square pins')
