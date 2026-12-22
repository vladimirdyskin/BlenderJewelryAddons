"""Generate a separate appendable library, never save over the source masters."""
from pathlib import Path
import runpy
import sys

import bpy

HERE=Path(__file__).resolve().parent
CATALOG='0d8c4291-31b6-4372-87df-d74166d6de54'
STOCK=('My_Ring','My_Setting','My_Ring_Row','My_Chain','My_Pave','My_Ornament',
       'Gems List on Curve','My_Validation','My_Prongs')
DESIGNS={
    'My_Profile_Band':('Rings','Sweep a closed XY profile with optional flat-ended opening at the crown.'),
    'My_Solitaire':('Rings','Center setting on a pierced gallery with optional shoulder stones.'),
    'My_Halo':('Rings','Circular halo around the evaluated setting with matching shoulder rows.'),
    'My_Trilogy':('Rings','Center setting flanked by two round bezels on a pierced bridge.'),
    'My_Eternity':('Rings','Automatic full-circle row with chord spacing, shared prongs and seats.'),
    'My_Earring':('Earrings','Bezel stud with a grooved post and a back bridge.'),
    'My_Pendant':('Pendants','Bezel pendant with a bail fitted to the outer rim.'),
    'My_Tennis_Bracelet':('Bracelets','Round bezel links with alternating eyes around a wrist cylinder.'),
    'My_Clasp':('Clasps','Separate toggle bar and receiver with chain eyes.'),
}


def build():
    for stem,fn in (('profile_band_build','build_group'),('design_rings','build_groups'),
                    ('accessories_build','build_groups')):
        runpy.run_path(str(HERE/f'gn_{stem}.py'))[fn]()
    for name,(tag,description) in DESIGNS.items():
        g=bpy.data.node_groups[name]
        if not g.is_modifier or any(not l.is_valid for l in g.links):
            raise RuntimeError('Broken group '+name)
        if not g.asset_data:
            g.asset_mark()
        g.use_fake_user=True
        g.asset_data.description=description
        g.asset_data.catalog_id=CATALOG
        if tag not in g.asset_data.tags:
            g.asset_data.tags.new(tag)


def publish(source,dest):
    if not bpy.app.background or bpy.data.filepath or Path(dest).exists():
        raise RuntimeError('Use a new output path and a factory startup background process')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='NONE'
    with bpy.data.libraries.load(source,link=False) as (src,load):
        if not set(STOCK)<=set(src.node_groups):
            raise RuntimeError('Missing master groups')
        load.node_groups=list(STOCK)
    for blocks in (bpy.data.node_groups,bpy.data.objects,bpy.data.materials,bpy.data.meshes):
        for block in blocks:
            if block.asset_data:
                block.asset_clear()
    for name in STOCK:
        bpy.data.node_groups[name].use_fake_user=True
    build()
    bpy.ops.wm.save_as_mainfile(filepath=dest,compress=True)
    print('Saved designs',list(DESIGNS))


if __name__=='__main__':
    publish(*sys.argv[sys.argv.index('--')+1:])
