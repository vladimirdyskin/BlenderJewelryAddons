"""Run with an isolated background process and the independent designs library."""
from pathlib import Path
import runpy
import sys

import bpy


def test():
    assert bpy.app.background and not bpy.data.filepath
    root = Path(__file__).resolve().parents[2]
    api = runpy.run_path(str(root/'tools/nodes/gn_designs_publish.py'))
    inspect = runpy.run_path(str(root/'jewel_tools/print_check.py'))['inspect_metal']
    library = str(Path(sys.argv[sys.argv.index('--')+1]).resolve())
    bpy.ops.wm.open_mainfile(filepath=library)
    d,c = bpy.data,bpy.context
    groups = {g.name for g in d.node_groups if g.asset_data}
    assert groups == set(api['DESIGNS'])
    assert not c.scene.objects and c.scene.unit_settings.system=='NONE'
    tests = {
        'My_Profile_Band': (0, [({'Opening':4.},0)]),
        'My_Solitaire': (1, []),
        'My_Halo': (15, []),
        'My_Trilogy': (3, []),
        'My_Eternity': (36, [({'Inner Diameter':21.},42)]),
        'My_Earring': (1, [({'Cut':'Pear'},1)]),
        'My_Pendant': (1, [({'Cut':'Emerald','Flat Bail':True},1)]),
        'My_Tennis_Bracelet': (27, [({'Wrist Diameter':60.},30)]),
        'My_Clasp': (0, [({'Ring Diameter':10.},0)]),
    }
    saved = []
    scenarios=0
    for name,(count,variants) in tests.items():
        g=d.node_groups[name]
        assert g.asset_data.catalog_id == api['CATALOG'] and all(l.is_valid for l in g.links)
        obj=d.objects.new(name,d.meshes.new(name))
        c.scene.collection.objects.link(obj)
        md=obj.modifiers.new(g.name,'NODES')
        md.node_group=g
        c.view_layer.objects.active=obj
        if name in {'My_Solitaire','My_Halo','My_Trilogy'}:
            variants.extend([({'Shoulder Count':3},count+6),
                             ({'Inner Diameter':21.,'Cut':'Emerald'},None),
                             ({'Bezel':False,'Cut':'Pear'},None)])
        for values,expected in [({},count),*variants]:
            for key,val in values.items():
                getattr(md.properties.inputs,g.interface.items_tree[key].identifier).value=val
            obj.update_tag()
            rep=inspect(c,.3 if not values or 'Shoulder Count' in values else 0.)
            print(name,values,rep['stones'],rep['shells'],rep['errors'],flush=True)
            assert not rep['errors'] and rep['volume']>0
            assert rep['shells']==(rep['stones'] if name=='My_Tennis_Bracelet' else 2 if name=='My_Clasp' else 1)
            assert rep['stones']==expected if expected is not None else rep['stones']>=7
            scenarios+=1
        saved.extend((md,g.interface.items_tree[k].identifier,v) for k,v in values.items())
    before={name:len(d.node_groups[name].nodes) for name in groups}
    api['build']()
    for md,key,value in saved:
        assert getattr(md.properties.inputs,key).value==value, (md.name,key,value)
    assert before=={name:len(d.node_groups[name].nodes) for name in groups}
    print('Designs passed', scenarios, 'including parameter preservation')


if __name__=='__main__':
    test()
