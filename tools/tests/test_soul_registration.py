"""Exercise registration through Blender's restricted add-on context, in a sandbox."""
from pathlib import Path
import bpy,sys,addon_utils,zipfile,tempfile
assert bpy.app.background and not bpy.data.filepath
with tempfile.TemporaryDirectory() as tmp:
    with zipfile.ZipFile(sys.argv[-1]) as package:package.extractall(Path(tmp)/'jewelry_suite')
    sys.path.insert(0,tmp)
    for i in range(2):
        mod=addon_utils.enable('jewelry_suite',default_set=False,persistent=False)
        assert mod and str(mod.__file__).startswith(tmp)
        assert hasattr(bpy.types.Object,'soul_hollow')
        assert bpy.ops.jewel.create_design(design='My_Profile_Band')=={'FINISHED'}
        assert bpy.ops.jewel.shoulders(outlines=bool(i))=={'FINISHED'}
        addon_utils.disable('jewelry_suite',default_set=False)
        assert not hasattr(bpy.types.Object,'soul_hollow')
    print('PASS: register, disable and re-enable in restricted context')
