"""Build the parametric jewelry groups in MyAssets, keeping the existing masters."""
import filecmp
from pathlib import Path
import runpy

import bpy

HERE = Path(__file__).resolve().parent
CATALOG = '0d8c4291-31b6-4372-87df-d74166d6de54'
ASSETS = {
    'My_Ring': ('ring','Rings','Rounded band around Y. Zero top values inherit the bottom dimensions. Curve follows the outside.'),
    'Gems List on Curve': ('gems_list','Stones','One spline, diameter x count. Largest at center. Gap is measured along the arc.'),
    'My_Setting': ('jewelry','Settings','Cut, stone dimensions, prongs, cast and seating in one modifier. Disable Prongs for a plain bezel.'),
    'My_Ring_Row': ('jewelry','Rings','Band with graduated round stones, shared prongs and seat cutters. Edit List to change the row.'),
    'My_Pave': ('pave','Stones','Guide curve plus surface object. Tagged stone and prong instances for pave cutters and metal tools.'),
    'My_Chain': ('chain','Chains','Alternating wire links on a guide curve. Check clearance at tight bends.'),
    'My_Ornament': ('ornament','Ornament','Repeat one raised spline around local Z. Adjust copy count and radius.'),
    'My_Validation': ('validation','Modeling','Report edge adjacency, sampled wall thickness and gaps of up to 256 gem_r instances.'),
}


def build():
    data = bpy.data
    for name in ('My_Stone','My_Stone_Prongs','My_Stone_Cast','My_Setting_Bool','My_Prongs',
                 'Pave Rows','Scroll Ornament'):
        if name not in data.node_groups:
            raise RuntimeError(f'Missing master: {name}')
    for name in ('SampleGem','SingleProng','SampleCutter'):
        if name not in data.objects:
            raise RuntimeError(f'Missing source: {name}')
    counts = {}
    for name, (file, tag, desc) in ASSETS.items():
        fn = {'My_Setting':'build_setting','My_Ring_Row':'build_ring_row'}.get(name,'build_group')
        group = runpy.run_path(str(HERE / f'gn_{file}_build.py'))[fn]()
        if group.name != name or not group.is_modifier or any(not l.is_valid for l in group.links):
            raise RuntimeError(f'Invalid group: {name}')
        if not group.asset_data:
            group.asset_mark()
        group.use_fake_user = True
        group.asset_data.catalog_id = CATALOG
        group.asset_data.description = desc
        if not any(t.name == tag for t in group.asset_data.tags):
            group.asset_data.tags.new(tag)
        counts[name] = len(group.nodes)
    return counts


def save(backup=None, stage=None):
    path = Path(bpy.data.filepath)
    if path.name != 'MyAssets.blend' or bpy.data.is_dirty or bpy.context.mode != 'OBJECT':
        raise RuntimeError('Expected saved MyAssets.blend in Object Mode')
    if stage:
        if not bpy.app.background or Path(stage).resolve() == path.resolve():
            raise RuntimeError('Use a separate background staging file')
    elif not backup or path.samefile(backup) or not filecmp.cmp(path, backup, shallow=False):
        raise RuntimeError('Backup missing or out of date')
    objects = set(bpy.data.objects.keys())
    counts = build()
    if objects != set(bpy.data.objects.keys()):
        raise RuntimeError('Object inventory changed')
    bpy.context.view_layer.update()
    status = bpy.ops.wm.save_as_mainfile(filepath=str(stage), copy=True) if stage else bpy.ops.wm.save_mainfile()
    if 'FINISHED' not in status:
        raise RuntimeError('Save failed')
    return counts


if __name__ == '__main__':
    import sys
    if bpy.app.background and '--' in sys.argv:
        print(save(stage=sys.argv[sys.argv.index('--')+1]))
    else:
        raise RuntimeError('Call save(backup=...) with an independent copy of MyAssets.blend')
