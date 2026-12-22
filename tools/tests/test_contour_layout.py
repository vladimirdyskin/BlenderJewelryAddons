"""Blender factory-startup test for guided contour layouts."""
from math import pi, cos, sin
from pathlib import Path
import runpy

import bpy
from mathutils import Vector


def test():
    assert bpy.app.background and not bpy.data.filepath
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='NONE'
    api = runpy.run_path(str(Path(__file__).resolve().parents[2]/'jewel_tools/contour_layout.py'))
    api['register']()
    c, d = bpy.context, bpy.data
    bpy.ops.mesh.primitive_cube_add(size=1)
    gem = c.object
    gem.scale.x = 2
    gem['gem'] = {'cut':'EMERALD','stone':'DIAMOND'}
    path = d.curves.new('Guide','CURVE')
    path.dimensions = '3D'
    guide = d.objects.new('Guide',path)
    c.collection.objects.link(guide)
    guide.select_set(True)
    sp = path.splines.new('POLY')
    sp.points.add(1)
    sp.points[1].co = (11,0,0,1)
    guide.location.x = 4
    def instances():
        c.view_layer.update()
        return [i.matrix_world.copy() for i in c.evaluated_depsgraph_get().object_instances
                if i.is_instance and i.object.original == gem]
    layout = bpy.ops.jewel.contour_layout
    assert layout(gap=.2) == {'FINISHED'}
    row = c.object
    assert len(instances()) == 5
    positions = sorted(m.translation.x for m in instances())
    assert all(abs(x-(5+i*2.2)) < .0001 for i,x in enumerate(positions)), positions
    assert layout(rotation=pi/2, gap=.2) == {'FINISHED'}
    assert row == c.object and len(instances()) == 9 and len(row.modifiers)==1
    assert all(abs((m.to_3x3() @ Vector((0,1,0))).x)>.999 for m in instances())
    assert layout(spacing='ARC',rotation=0.,gap=.2)=={'FINISHED'} and len(instances())==5
    sp.points.add(126)
    for i,p in enumerate(sp.points):
        a = 2*pi*i/128
        p.co = (5*cos(a),5*sin(a),0,1)
    sp.use_cyclic_u = True
    assert layout(spacing='EXACT',rotation=0.,gap=.2)=={'FINISHED'}
    mats = instances()
    assert 10 < len(mats) < 15, len(mats)
    contours = [[m @ Vector((x,y,0)) for x,y in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))] for m in mats]
    gaps = [api['girdle_distance'](a,b) for i,a in enumerate(contours) for b in contours[:i]]
    assert .19995 <= min(gaps) < .20005, min(gaps)
    assert len(d.objects)==3 and len(d.meshes)==2 and len(d.node_groups)==1
    c.scene.unit_settings.system = 'METRIC'
    c.scene.unit_settings.scale_length = 1.
    guide.location.x = 0
    guide.scale = (.001,)*3
    gem.scale = (.002,.001,.001)
    assert layout(gap=.2)=={'FINISHED'} and len(instances())==len(mats)
    api['unregister']()
    print('Contour layout passed', len(mats), min(gaps))


if __name__=='__main__':
    test()
