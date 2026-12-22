"""Editable ring heads, matching shoulders, accent rows and an eternity band.

Dimensions in local mm. Ring axis Y. The head sits on a pierced gallery
over a true break in the band. Use the mesh only for the metal booleans.
"""
from pathlib import Path
import math
import runpy

import bpy

HERE = Path(__file__).resolve().parent
H = runpy.run_path(str(HERE/'gn_facet_ring_build.py'))
BASE = [
    ('Inner Diameter','NodeSocketFloat',18.,10.,40.),
    ('Width','NodeSocketFloat',2.4,1.,12.),
    ('Thickness','NodeSocketFloat',1.55,0.7,5.),
    ('Edge Radius','NodeSocketFloat',0.32,0.,3.),
    ('Profile','NodeSocketObject',None,None,None),
    ('Material','NodeSocketMaterial',None,None,None),
]
HEAD = [
    ('Top Width','NodeSocketFloat',2.8,0.,15.),
    ('Cut','NodeSocketMenu',None,None,None),
    ('Stone Width','NodeSocketFloat',4.5,1.5,12.),
    ('Stone Length','NodeSocketFloat',6.,1.5,18.),
    ('Bezel','NodeSocketBool',True,None,None),
    ('Prong Diameter','NodeSocketFloat',0.7,0.2,2.),
    ('Wall','NodeSocketFloat',0.45,0.2,1.5),
    ('Set','NodeSocketBool',False,None,None),
    ('Shoulder Count','NodeSocketInt',0,0,16),
    ('Shoulder Size','NodeSocketFloat',1.65,0.6,3.),
    ('Gap','NodeSocketFloat',0.14,0.04,1.),
]
STYLES = ('My_Solitaire','My_Halo','My_Trilogy','My_Eternity')


class Design(H['Builder']):
    def __init__(self, name, specs):
        super().__init__(H['new_group'](name,specs),'Dimensions')
        self.i = self.node('NodeGroupInput').outputs
        self.ri = self.mul(0.5,self.i['Inner Diameter'])
        self.ro = self.add(self.ri,self.i['Thickness'])

    def add(self,a,b):
        return self.fmath('ADD',a,b)

    def mul(self,a,b):
        return self.fmath('MULTIPLY',a,b)

    def group(self,name,keys=(),**args):
        nd = self.node('GeometryNodeGroup', node_tree=bpy.data.node_groups[name])
        for key in keys:
            self.link(self.i[key],nd.inputs[key])
        for key,value in args.items():
            self.put(nd.inputs[key],value)
        for s in nd.inputs:
            s.hide = not s.is_linked and s.name not in args
        return nd.outputs[0]

    def transform(self,geo,x=0,y=0,z=0,sx=1,sy=1):
        tf = self.chain(geo,'GeometryNodeTransform')
        self.link(self.vec(x,y,z),tf.inputs['Translation'])
        if not isinstance(sx,int) or not isinstance(sy,int):
            self.link(self.vec(sx,sy,1.),tf.inputs['Scale'])
        return tf.outputs[0]

    def cylinder(self,rx,ry,z,h):
        cyl=self.node('GeometryNodeMeshCylinder',fill_type='NGON')
        cyl.inputs['Vertices'].default_value=96
        self.put(cyl.inputs['Depth'],h)
        return self.transform(cyl.outputs['Mesh'],z=z,sx=rx,sy=ry)

    def boolean(self,op,*parts):
        n=self.node('GeometryNodeMeshBoolean',operation=op,solver='MANIFOLD')
        if op=='DIFFERENCE':
            self.link(parts[0],n.inputs['Mesh 1'])
            parts=parts[1:]
        for part in parts:
            self.link(part,n.inputs['Mesh 2'])
        return n.outputs[0]

    def stats(self,geo,field):
        n=self.chain(geo,'GeometryNodeAttributeStatistic',domain='POINT')
        self.link(field,n.inputs['Attribute'])
        return n.outputs

    def base(self,opening):
        keys=[s[0] for s in BASE]
        if 'Top Width' in self.i:
            keys.append('Top Width')
        return self.group('My_Profile_Band',keys,Opening=opening)

    def place_head(self,geo,floor):
        # Anchor by the evaluated bottom, including the cut's true pavilion depth.
        parts=self.chain(geo,'GeometryNodeSeparateComponents')
        bb=self.chain(parts.outputs['Mesh'],'GeometryNodeBoundBox')
        low=self.chain(bb.outputs['Min'],'ShaderNodeSeparateXYZ','Vector').outputs['Z']
        shift=self.fmath('SUBTRACT',floor,low)
        return tuple(self.transform(parts.outputs[k],z=shift) for k in ('Mesh','Instances'))

    def accents(self,metal,points,up,along,size,closed):
        # Store axes on the points before instancing, so the existing prong tool
        # can consume the same row as the cutter and JewelCraft.
        for key,value,kind in (
            ('gem_r',self.mul(size,0.5),'FLOAT'),('gem_size',size,'FLOAT'),
            ('gem_order',self.node('GeometryNodeInputIndex').outputs[0],'INT'),
            ('gem_up',up,'FLOAT_VECTOR'),('gem_along',along,'FLOAT_VECTOR'),('gem_mirror',1.,'FLOAT')):
            nd=self.chain(points,'GeometryNodeStoreNamedAttribute',domain='POINT',data_type=kind)
            nd.inputs['Name'].default_value=key
            self.put(nd.inputs['Value'],value)
            points=nd.outputs[0]
        rot=self.node('FunctionNodeAxesToRotation',primary_axis='Z',secondary_axis='X')
        self.put(rot.inputs['Primary Axis'],up)
        self.put(rot.inputs['Secondary Axis'],along)
        def copies(name,as_instance):
            src=self.node('GeometryNodeObjectInfo',transform_space='ORIGINAL')
            src.inputs['Object'].default_value=bpy.data.objects[name]
            src.inputs['As Instance'].default_value=as_instance
            inst=self.chain(points,'GeometryNodeInstanceOnPoints','Points')
            self.link(src.outputs['Geometry'],inst.inputs['Instance'])
            self.link(rot.outputs[0],inst.inputs['Rotation'])
            self.link(size,inst.inputs['Scale'])
            return inst.outputs[0]
        gems=copies('SampleGem',True)
        tools=copies('SampleCutter',False)
        offset=0.225 if closed and self.ng.name=='My_Halo' else 0.37
        pins=self.group('My_Prongs', Geometry=gems,Prongs=bpy.data.objects['SingleProng'],
                        **{'Scale by Stone':True,'Realize':True,'Show Stones':False,
                           'Prong at Start':not closed,'Prong at End':not closed,
                           'Inner Offset':offset,'Outer Offset':offset,
                           'Max Gap':self.add(self.i['Gap'],0.5)})
        full=self.boolean('UNION',metal,pins)
        return self.boolean('DIFFERENCE',full,tools),gems

    def circular(self,metal,radius,size,halo_z=None):
        # Floor on central angle enforces the requested minimum chord gap.
        ratio=self.fmath('DIVIDE',self.add(size,self.i['Gap']),self.mul(radius,2.))
        angle=self.fmath('ARCSINE',self.fmath('MINIMUM',1.,ratio))
        n=self.fmath('FLOOR',self.fmath('DIVIDE',math.pi,angle))
        idx=self.node('GeometryNodeInputIndex').outputs[0]
        a=self.mul(idx,self.fmath('DIVIDE',math.tau,n))
        s,c=self.fmath('SINE',a),self.fmath('COSINE',a)
        points=self.node('GeometryNodePoints')
        self.put(points.inputs['Count'],n)
        if halo_z is None:
            pos=self.vec(self.mul(radius,s),0,self.mul(radius,c))
            up,along=self.vec(s,0,c),self.vec(c,0,self.mul(s,-1))
        else:
            pos=self.vec(self.mul(radius,c),self.mul(radius,s),halo_z)
            up,along=(0.,0.,1.),self.vec(self.mul(s,-1),c,0.)
        self.link(pos,points.inputs['Position'])
        return self.accents(metal,points.outputs[0],up,along,size,True)

    def shoulders(self,metal,extent):
        self.section='Symmetric shoulder rows'
        size=self.i['Shoulder Size']
        first=self.add(self.add(extent,self.mul(size,0.5)),0.34)
        start=self.fmath('ARCSINE',self.fmath('MINIMUM',1.,self.fmath('DIVIDE',first,self.ro)))
        step=self.mul(2.,self.fmath('ARCSINE',self.fmath('DIVIDE',self.add(size,self.i['Gap']),self.mul(self.ro,2.))))
        capacity=self.fmath('FLOOR',self.fmath('DIVIDE',self.fmath('SUBTRACT',math.pi,start),step))
        count=self.fmath('MINIMUM',self.i['Shoulder Count'],capacity)
        w=self.node('GeometryNodeWarning',warning_type='WARNING')
        self.link(self.fmath('LESS_THAN',count,self.i['Shoulder Count']),w.inputs['Show'])
        w.inputs['Message'].default_value='Shoulder count reduced to fit the band.'
        idx=self.node('GeometryNodeInputIndex').outputs[0]
        centered=self.fmath('SUBTRACT',self.add(idx,0.5),count)
        angle=self.mul(self.fmath('SIGN',centered),
                       self.add(start,self.mul(step,self.add(self.fmath('ABSOLUTE',centered),-0.5))))
        s,c=self.fmath('SINE',angle),self.fmath('COSINE',angle)
        pts=self.node('GeometryNodePoints')
        self.link(self.mul(count,2.),pts.inputs['Count'])
        self.link(self.vec(self.mul(self.ro,s),0,self.mul(self.ro,c)),pts.inputs['Position'])
        cut,gems=self.accents(metal,pts.outputs[0],self.vec(s,0,c),self.vec(c,0,self.mul(s,-1)),size,False)
        sw=self.node('GeometryNodeSwitch',input_type='GEOMETRY')
        self.link(count,sw.inputs['Switch'])
        self.link(metal,sw.inputs['False'])
        self.link(cut,sw.inputs['True'])
        return sw.outputs[0],gems

    def finish(self,metal,*stones):
        self.section='Metal and stone instances'
        paint=self.chain(metal,'GeometryNodeSetMaterial')
        self.link(self.i['Material'],paint.inputs['Material'])
        out=self.node('NodeGroupOutput')
        self.link(self.join(paint.outputs[0],*stones),out.inputs['Geometry'])
        for node in self.ng.nodes:
            if node.type in {'GROUP','GROUP_INPUT'}:
                node.hide=True
        self.layout()
        return self.ng


def build_group(name):
    if name not in STYLES:
        raise ValueError(name)
    if name=='My_Eternity':
        b=Design(name,BASE+[('Gem Size','NodeSocketFloat',1.65,0.5,4.),('Gap','NodeSocketFloat',0.14,0.03,0.8)])
        b.section='Closed band and chord spacing'
        return b.finish(*b.circular(b.base(0.),b.ro,b.i['Gem Size']))
    saved=[]
    for ob in bpy.data.objects:
        for md in ob.modifiers:
            if md.type=='NODES' and md.node_group and md.node_group.name==name:
                prop=md.node_group.interface.items_tree['Cut'].identifier
                saved.append((md,prop,getattr(md.properties.inputs,prop).value))
    extra={'My_Halo':[('Halo Size','NodeSocketFloat',1.3,0.6,2.5)],
           'My_Trilogy':[('Side Size','NodeSocketFloat',2.5,1.,5.)]}.get(name,[])
    head_specs=[(key,kind,0.33 if name=='My_Halo' and key=='Gap' else default,low,high)
                for key,kind,default,low,high in HEAD]
    b=Design(name,BASE+head_specs+extra)
    i=b.i
    b.section='Center setting'
    def center(bezel):
        return b.group('My_Setting',['Cut','Prong Diameter','Wall','Set','Material'],
                       Width=i['Stone Width'],Length=i['Stone Length'],Prongs=not bezel, **{'Cast Thickness':0.56},
                       Type='Bezel' if bezel else 'Wall')
    choose=b.node('GeometryNodeSwitch',input_type='GEOMETRY')
    b.link(i['Bezel'],choose.inputs['Switch'])
    b.link(center(False),choose.inputs['False'])
    b.link(center(True),choose.inputs['True'])
    head,stone=b.place_head(choose.outputs[0],b.add(b.ri,0.46))
    pos=b.node('GeometryNodeInputPosition').outputs[0]
    xyz=b.chain(pos,'ShaderNodeSeparateXYZ','Vector').outputs
    big_x=b.stats(head,b.fmath('ABSOLUTE',xyz['X']))['Max']
    big_y=b.stats(head,b.fmath('ABSOLUTE',xyz['Y']))['Max']
    b.section='Pierced gallery and shoulder joint'
    opening=b.mul(i['Stone Width'],0.70)
    band=b.base(opening)
    extent=big_x
    z=b.add(b.ri,0.47)
    bore=b.cylinder(b.mul(i['Stone Width'],0.31),b.mul(big_y,0.55),z,2.)
    blank=b.cylinder(big_x,big_y,z,0.74)
    stones=[stone]
    if name=='My_Trilogy':
        b.section='Paired side bezels'
        side=i['Side Size']
        unit=b.group('My_Setting',['Material'],Width=side,Type='Bezel',Prongs=False,Wall=0.43)
        side_metal,side_gem=b.place_head(unit,b.add(b.ri,0.70))
        center_x=b.add(b.add(big_x,b.mul(side,0.5)),0.53)
        extent=b.add(center_x,b.add(b.mul(side,0.5),0.46))
        foot=b.cylinder(b.add(b.mul(side,0.5),0.50),b.add(b.mul(side,0.5),0.50),b.add(b.ri,0.57),0.86)
        hole=b.cylinder(b.mul(side,0.17),b.mul(side,0.17),z,b.mul(b.ri,1.8))
        side_parts=[]
        for sign in (-1,1):
            x=b.mul(sign,center_x)
            side_parts.extend([b.transform(foot,x=x),b.transform(side_metal,x=x)])
            stones.append(b.transform(side_gem,x=x))
        bridge=b.node('GeometryNodeMeshCube')
        b.link(b.vec(b.mul(2.,center_x),b.mul(side,0.68),0.63),bridge.inputs['Size'])
        rest=b.boolean('UNION',band,blank,b.transform(bridge.outputs[0],z=z),*side_parts)
        gallery=b.boolean('DIFFERENCE',rest,bore,b.transform(hole,x=center_x),b.transform(hole,x=b.mul(-1,center_x)))
        metal=b.boolean('UNION',gallery,head)
    elif name=='My_Halo':
        b.section='Halo shelf and radial seats'
        size=i['Halo Size']
        radius=b.stats(head,b.hyp(xyz[0],xyz[1]))['Max']
        path=b.add(b.add(radius,b.mul(size,0.5)),0.42)
        extent=b.add(path,b.add(b.mul(size,0.5),0.4))
        shelf=b.cylinder(extent,extent,b.add(b.ri,0.99),1.81)
        opening_tool=b.cylinder(b.add(radius,0.03),b.add(radius,0.03),b.add(b.ri,1.95),2.3)
        gallery=b.boolean('DIFFERENCE',shelf,bore,opening_tool)
        full=b.boolean('UNION',band,gallery,head)
        metal,halo=b.circular(full,path,size,b.add(b.ri,1.895))
        stones.append(halo)
    else:
        gallery=b.boolean('DIFFERENCE',blank,bore)
        metal=b.boolean('UNION',band,gallery,head)
    metal,sides=b.shoulders(metal,extent)
    result=b.finish(metal,*stones,sides)
    for md,prop,val in saved:
        getattr(md.properties.inputs,prop).value=val
    result.interface.items_tree['Shoulder Count'].description='Round accents per shoulder. Zero disables both rows.'
    result.interface.items_tree['Gap'].description='Minimum edge separation between equal round accents, by chord.'
    return result


def build_groups():
    return [build_group(name) for name in STYLES]


if __name__=='__main__':
    build_groups()
