"""Session-only setup for the lab review file, never installed on startup."""
from pathlib import Path
import sys, tempfile, zipfile
import bpy
here=Path(__file__).resolve().parent
base=here if (here/'Soul.blend').is_file() else here.parents[1]/'soul'
file=base/'Soul.blend'
if Path(bpy.data.filepath).resolve()!=file.resolve():
    raise RuntimeError('Use the supplied Soul.blend file')
if bpy.app.version < (5,2,0):
    raise RuntimeError('Blender 5.2 or newer is required')
temp=tempfile.TemporaryDirectory(prefix='soul-review-')
with zipfile.ZipFile(base/'jewelry_suite-0.8.0.zip') as package:
    package.extractall(Path(temp.name)/'jewelry_suite')
sys.path.insert(0,temp.name)
import jewelry_suite
jewelry_suite._review_temp=temp
jewelry_suite.register()
state=[None]
def frame_review():
    if Path(bpy.data.filepath).resolve()!=file:return None
    scene=bpy.context.scene
    if not scene:return .7
    if state[0]!=scene.name and 'soul_view' in scene:
        v=scene['soul_view']
        for area in bpy.context.screen.areas:
            if area.type!='VIEW_3D':continue
            space=area.spaces.active
            rv=space.region_3d
            rv.view_rotation=v[3:7]
            rv.view_perspective='ORTHO'
            rv.view_location=v[:3]
            rv.view_distance=v[7]*.68
            space.show_region_ui=True
            area.tag_redraw()
        state[0]=scene.name
        print("Soul review",scene.name,len(scene.objects))
    return .6
if not bpy.app.background:
    bpy.app.timers.register(frame_review,first_interval=.6)
else:
    import bmesh
    assert len(bpy.data.scenes)==4
    for scene in bpy.data.scenes:
        bpy.context.window.scene=scene
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        for o in scene.objects:
            if o.type!='MESH' or o.hide_get():continue
            ev=o.evaluated_get(graph)
            if o.name=='Stone':continue
            bm=bmesh.new()
            bm.from_mesh(ev.data)
            assert len(bm.faces)>0 and all(e.is_manifold for e in bm.edges),o.name
            bm.free()
        print('GET',scene.name,len(scene.objects))
    band=bpy.data.objects['Pocket with plate']
    assert band.get('soul_tool') and band.get('soul_plate')
    assert abs(band.soul_hollow.gap-.1)<1e-6 and band.soul_hollow.mode=='PINS'
    assert bpy.data.objects['Biza'].modifiers[0].node_group.name.startswith('My_Openwork')
    print('PASS: saved links, properties, geometry')
    jewelry_suite.unregister()
    temp.cleanup()
