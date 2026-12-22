"""Build a second 1:1 collection with reusable lighting from parametric_demo."""
import math
from pathlib import Path
import runpy
import sys


def arrange(d,collection,obj,attach,path,gold,silver):
    rings=collection('01 | Rings')
    def model(coll,name,group,xyz,ax=0,az=0,mat=gold,**values):
        item=obj(coll,name,d.meshes.new(name),xyz)
        item.rotation_euler=(math.radians(ax),0.,math.radians(az))
        attach(item,'My_'+group,Material=mat,**values)
        return item
    model(rings,'Solitaire | side stones','Solitaire',(-42,12,10),38,19,
          Cut='Emerald',**{'Shoulder Count':4,'Shoulder Size':1.65,'Gap':0.14,'Stone Width':5.2,'Stone Length':7.})
    row=model(rings,'Halo | edit center and halo size','Halo',(-17,12,10),35,-14,
              Cut='Pear',**{'Stone Width':4.5,'Stone Length':6.})
    model(rings,'Trilogy | paired side settings','Trilogy',(-42,-12,10),45,17,
          mat=silver, Cut='Emerald')
    model(rings,'Eternity | automatic count','Eternity',(-17,-12,10),47,-19)
    accessories=collection('02 | Bracelet and separate toggle')
    model(accessories,'Tennis | articulated links','Tennis_Bracelet',(26,0,19),-31,0)
    model(accessories,'Toggle | two parts','Clasp',(36,0,3),0,-10)
    set_coll=collection('03 | Matching set')
    model(set_coll,'Pendant | bail and center','Pendant',(17,3,6),0,0,
          Cut='Pear',Width=7.,Length=10.,**{'Flat Bail':True})
    for x,a in [(11,25),(21,-25)]:
        model(set_coll,'Stud | grooved post','Earring',(x,-8,14),30,a,
              Cut='Pear',Width=4.,Length=5.5)
    study=collection('04 | Section sketch and open band (hidden)')
    outline=path(study,'Edit section XY',[(-1,0,0),(1,0,0),(1,.55,0),(.68,.92,0),
                                         (0,1,0),(-.68,.92,0),(-1,.55,0)],(0,0,0))
    outline.data.splines[0].use_cyclic_u=True
    model(study,'Band | custom section','Profile_Band',(0,0,12),35,0,Profile=outline,Opening=4.)
    study.hide_viewport=study.hide_render=True
    return row


if __name__=='__main__':
    create=runpy.run_path(str(Path(__file__).with_name('parametric_demo.py')))['create']
    create(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]),arrange=arrange)
