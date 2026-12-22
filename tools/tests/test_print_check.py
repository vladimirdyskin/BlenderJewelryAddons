"""Factory-startup checkout of the non-destructive STL gate."""
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from struct import unpack_from

import bpy
import bmesh


def test():
    assert bpy.app.background and not bpy.data.filepath
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = bpy.context
    api = runpy.run_path(str(Path(__file__).resolve().parents[2]/'jewel_tools/print_check.py'))
    inspect = api['inspect_metal']
    c.scene.unit_settings.system = 'NONE'
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = c.object
    obj.scale=(-2,1,1)
    rep=inspect(c)
    assert not rep['errors'] and abs(rep['volume']-16.) < 1.e-5, rep['errors']
    assert rep['dimensions']==(4.,2.,2.)
    with TemporaryDirectory() as folder:
        path = Path(folder)/'Metal.stl'
        api['write_stl'](path,rep)
        valid=path.read_bytes()
        assert unpack_from('<I',valid,80)==(12,) and len(valid)==684
        obj.scale.z=.1
        thin=inspect(c)
        assert thin['thin']>0 and not inspect(c,0.)['errors']
        try:
            api['write_stl'](path,thin)
        except ValueError:
            pass
        else:
            raise AssertionError("Export accepted a thin wall")
        assert path.read_bytes()==valid
    obj.scale=(.001,)*3
    c.scene.unit_settings.system='METRIC'
    c.scene.unit_settings.scale_length=1.
    assert abs(inspect(c)['volume']-8.)<1.e-5
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.remove(next(iter(bm.faces)))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    assert any('open' in e for e in inspect(c)['errors'])
    bpy.ops.mesh.primitive_cube_add(size=2.)
    first=c.object
    bpy.ops.mesh.primitive_cube_add(size=2.,location=(1.,.5,.7))
    first.select_set(True)
    bpy.ops.object.join()
    assert inspect(c)['intersections'] > 0
    print("STL safety tests passed")


if __name__=='__main__':
    test()
