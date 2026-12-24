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
