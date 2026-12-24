"""Register the packaged extension and exercise all creation buttons."""
from pathlib import Path
import sys
import tempfile
import zipfile

import bpy


def test():
    assert bpy.app.background and not bpy.data.filepath
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(sys.argv[sys.argv.index('--')+1]) as package:
            package.extractall(Path(folder)/'jewelry_suite')
        sys.path.insert(0,folder)
        import jewelry_suite as suite
        suite.register()
        suite.unregister()
        suite.register()
        suite.register()
        ctx = bpy.context
        ctx.scene.unit_settings.system = 'METRIC'
        ctx.scene.unit_settings.scale_length = 1.
        create = bpy.ops.jewel.create_design
        for name, label in suite.design_panel.MESHES:
            assert create(design=name) == {'FINISHED'}
            assert abs(ctx.object.scale.x-.001)<1.e-8
            ctx.view_layer.update()
            mesh = ctx.object.evaluated_get(ctx.evaluated_depsgraph_get()).data
            assert mesh.polygons, name
        # A stone tree saved before Side Bulge / Girdle existed is kept, new stones get the current one.
        panel = suite.design_panel
        assert create(design='My_Stone') == {'FINISHED'}
        current = ctx.object.modifiers[0].node_group
        assert {'Side Bulge', 'Girdle'} <= set(current.interface.items_tree.keys())
        assert create(design='My_Stone') == {'FINISHED'}
        assert ctx.object.modifiers[0].node_group == current
        del current[panel.TEMPLATE_KEY]
        old = bpy.data.node_groups.new('My_Stone', 'GeometryNodeTree')
        old[panel.TEMPLATE_KEY] = 'My_Stone'
        assert create(design='My_Stone') == {'FINISHED'}
        fresh = ctx.object.modifiers[0].node_group
        assert fresh != old and 'Side Bulge' in fresh.interface.items_tree
        assert fresh.get('jewel_params') and 'Layout' in panel.load_group('My_Part_Prongs').interface.items_tree
        # Layout By Count: Prong Points to Mesh writes the same places and switches the prongs back to them.
        assert create(design='My_Stone') == {'FINISHED'}
        stone = ctx.object

        def put(md, key, value):
            panel.control(md, key).value = value
            md.id_data.update_tag()

        def metal(ob):
            ctx.view_layer.update()
            return [tuple(v.co) for v in ob.evaluated_get(ctx.evaluated_depsgraph_get()).data.vertices]

        def activate(ob):
            for item in ctx.selected_objects:
                item.select_set(False)
            ob.select_set(True)
            ctx.view_layer.objects.active = ob

        for cut in ('Pear', 'Princess', 'Heart', 'Emerald', 'Oval', 'Round'):
            put(stone.modifiers[0], 'Cut', cut)
            activate(stone)
            assert create(design='My_Part_Prongs') == {'FINISHED'}
            prongs = ctx.object
            md = prongs.modifiers[0]
            put(md, 'Layout', 'By Count')
            put(md, 'Count', 5)
            counted = metal(prongs)
            activate(stone)
            assert bpy.ops.object.prong_points_to_mesh() == {'FINISHED'}
            assert panel.control(md, 'Layout').value == 'By Cut'
            own = metal(prongs)
            gap = max(min(max(abs(p[i]-q[i]) for i in range(3)) for q in own) for p in counted)
            assert len(stone.data.vertices) == 5 and len(own) == len(counted) and gap < .02, (cut, gap)
            stone.data.clear_geometry()
            bpy.data.objects.remove(prongs)
        # Crown by Count: any cut takes the number.
        put(stone.modifiers[0], 'Cut', 'Princess')
        activate(stone)
        assert create(design='My_Part_Cast') == {'FINISHED'}
        md = ctx.object.modifiers[0]
        put(md, 'Type', 'Crown')
        put(md, 'Crown by Count', True)
        put(md, 'Crown Count', 5)
        five = metal(ctx.object)
        put(md, 'Crown Count', 7)
        assert five and metal(ctx.object) != five
        assert create(design='My_Halo') == {'FINISHED'}
        assert create(design='My_Validation') == {'FINISHED'}
        assert create(design='My_Validation') == {'FINISHED'}
        assert len(ctx.object.modifiers)==2
        assert create(design='My_Halo') == {'FINISHED'}
        assert ctx.object.modifiers[0].node_group == bpy.data.objects['Halo'].modifiers[0].node_group
        report = suite.print_check.inspect_metal(ctx)
        assert not report['errors'] and 20<report['dimensions'][0]<22, report['errors']
        stl = str(Path(folder)/'test.stl')
        assert bpy.ops.jewel.export_metal_stl(filepath=stl) == {'FINISHED'}
        assert Path(stl).stat().st_size == 84 + 50*len(report['triangles'])
        bpy.ops.curve.primitive_bezier_curve_add(radius=.025)
        curve = ctx.object
        for name, label in suite.design_panel.GUIDES:
            ctx.view_layer.objects.active = curve
            curve.select_set(True)
            assert create(design=name) == {'FINISHED'}
            assert ctx.object.data != curve.data and not curve.modifiers
            ctx.view_layer.update()
        print('Panel passed',len(bpy.data.node_groups),'groups',len(bpy.data.objects),'objects')
        suite.unregister()


if __name__=='__main__':
    test()
