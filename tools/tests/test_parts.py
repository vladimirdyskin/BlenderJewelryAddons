"""Exercise independent components, editing, grouping and persistence in Blender."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bmesh
import bpy
from mathutils import Vector


def test():
    assert bpy.app.background and not bpy.data.filepath
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c=bpy.context
    d=bpy.data
    c.scene.unit_settings.system='NONE'
    c.scene.cursor.location=(4.,1.,7.)
    with TemporaryDirectory() as directory:
        with ZipFile(sys.argv[-1]) as package:
            package.extractall(Path(directory)/'jewelry_suite')
        sys.path.insert(0,directory)
        import jewelry_suite as suite
        suite.register()
        panel=suite.design_panel

        def add(name):
            assert bpy.ops.jewel.create_design(design=name)=={'FINISHED'}
            c.view_layer.update()
            return c.object

        def put(ob, **values):
            for key,v in values.items():
                panel.control(ob.modifiers[0],key).value=v
            ob.update_tag()
            c.view_layer.update()

        def empty(ob):
            c.view_layer.update()
            return not len(ob.evaluated_get(c.evaluated_depsgraph_get()).data.vertices)

        def volume(ob):
            c.view_layer.update()
            dg=c.evaluated_depsgraph_get()
            assert not any(i.is_instance and i.parent and i.parent.original==ob for i in dg.object_instances)
            bm=bmesh.new()
            bm.from_mesh(ob.evaluated_get(dg).data)
            try:
                assert len(bm.faces) and all(e.is_manifold for e in bm.edges), ob.name
                return round(bm.calc_volume(signed=True),5)
            finally:
                bm.free()

        s=add('My_Stone')
        put(s,Width=4.6,Length=6.4)
        cast=add('My_Part_Cast')
        pins=add('My_Part_Prongs')
        assert len(c.scene.objects)==3 and all(len(o.modifiers)==1 for o in (s,cast,pins))
        assert 'My_Setting_Bool' not in d.node_groups and 'My_Metal_Bool' not in d.node_groups
        assert 'My_Part_Cutter' not in d.node_groups and 'My_Stone_Cutter' not in d.node_groups
        assert all('Cut Seat' not in o.modifiers[0].node_group.interface.items_tree for o in (cast,pins))
        assert not panel.control(cast.modifiers[0], 'CastBool').value
        # The stone itself cuts its corners (Corner input). Metal has nothing but the slot.
        booleans=[n for g in d.node_groups if g.name!='My_Stone' for n in g.nodes if n.type=='MESH_BOOLEAN']
        assert len(booleans)==1 and booleans[0].parent.label=='Subdivision, Slot'
        before=volume(cast),volume(pins)
        cutter=add('My_Part_Cutter')
        assert before==(volume(cast),volume(pins))
        for target in (pins,cast):
            if target==cast:
                put(cast,Type='Bezel')
            uncut=volume(target)
            panel.activate(c,target)
            cutter.select_set(True)
            assert add('My_Metal_Bool')==target
            md=target.modifiers[-1]
            assert len(target.modifiers)==2 and panel.control(md,'BoolObject').value==cutter
            result=volume(target)
            print('Optional cut',target.name,uncut,result,flush=True)
            assert 0<result<uncut
            md.show_viewport=False
            assert volume(target)==uncut
            target.modifiers.remove(md)
            assert volume(target)==uncut
        put(cast,Type='Wall')
        assert before==(volume(cast),volume(pins))
        metal=[cast,pins,cutter]
        assert len(c.scene.objects)==4
        assert 'My_Setting' not in d.node_groups
        assert all(panel.source_of(ob)==s and ob.matrix_world==s.matrix_world for ob in metal)
        initial=list(map(volume,metal))
        put(s,Width=5.3)
        enlarged=list(map(volume,metal))
        print('Linked change',initial,enlarged)
        assert all(x<y for x,y in zip(initial,enlarged))
        put(pins,Count=6)
        full=volume(pins)
        assert volume(cast)==enlarged[0]
        put(pins,**{'Only Prong':3})
        assert abs(volume(pins)*6-full)<.0001
        put(pins,**{'Only Prong':0,'Skip Prong':3})
        assert abs(volume(pins)*6-5*full)<.001
        put(pins,**{'Skip Prong':0})
        put(cast,Type='Bezel')
        assert volume(cast)!=enlarged[0] and volume(pins)==full
        put(s,Cut='Pear')
        pear=list(map(volume,metal))
        assert pear[1]!=full
        put(s,ShowStone=False)
        assert list(map(volume,metal))==pear
        put(s,ShowStone=True)
        cast.location.x+=3.
        assert volume(cast)==pear[0] and s.location.x==4.
        panel.activate(c,cast)
        assert bpy.ops.jewel.part_fit(detach=True)=={'FINISHED'}
        assert panel.source_of(cast) is None and empty(cast)
        put(s,Width=4.)
        assert empty(cast) and volume(pins)!=pear[1]
        other=add('My_Stone')
        put(other,Width=3.7)
        cast.select_set(True)
        assert bpy.ops.jewel.part_fit()=={'FINISHED'} and panel.source_of(cast)==other
        v=volume(cast)
        put(other,Width=4.2)
        assert volume(cast)>v
        panel.activate(c,s)
        cast.select_set(True)
        assert bpy.ops.jewel.part_fit()=={'FINISHED'}
        pins.select_set(True)
        c.view_layer.update()
        before=[o.matrix_world.translation.copy() for o in [s,cast,pins]]
        assert bpy.ops.jewel.part_group()=={'FINISHED'}
        root=c.object
        root.location.x+=5.
        c.view_layer.update()
        assert all((o.matrix_world.translation-p-Vector((5,0,0))).length<.0001 for o,p in zip([s,cast,pins],before))
        assert bpy.ops.jewel.part_group(release=True)=={'FINISHED'}
        c.view_layer.update()
        assert all(o.parent is None for o in [s,cast,pins])
        assert all((o.matrix_world.translation-p-Vector((5,0,0))).length<.0001 for o,p in zip([s,cast,pins],before))
        assert len(c.scene.objects)==5
        print('Rebind, filters and ungroup passed')
        filename=str(Path(directory)/'parts.blend')
        bpy.ops.wm.save_as_mainfile(filepath=filename)
        bpy.ops.wm.open_mainfile(filepath=filename)
        s,cast,pins,cutter=[d.objects[n] for n in ['Stone','Cast','Prongs','Cutter']]
        assert panel.source_of(pins)==s and panel.source_of(cast)==s
        v=volume(cast)
        d.objects.remove(pins,do_unlink=True)
        assert volume(cast)==v
        put(s,Width=5.1)
        assert volume(cast)!=v
        d.objects.remove(s,do_unlink=True)
        assert empty(cast) and empty(cutter) and panel.source_of(cast) is None
        assert empty(add('My_Part_Prongs'))
        print('Save, reload, removal and empty reference passed')
        suite.unregister()


if __name__=='__main__':
    test()
