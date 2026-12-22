# SPDX-License-Identifier: GPL-3.0-or-later
"""Extend an open profile band with two guided, contiguous shoulder sweeps."""
import bpy


def build_group():
    g=bpy.data.node_groups['My_Profile_Band']
    if g.get('soul_shoulders'):return g
    assert not g.library
    dest=next(n for n in g.nodes if n.type=='GROUP_OUTPUT' and n.is_active_output)
    base=dest.inputs['Geometry'].links[0].from_socket
    assert base.node.type=='SET_MATERIAL'
    panel=g.interface.new_panel('Manual shoulders',default_closed=True)
    def socket(name,kind='Object',value=None):
        s=g.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocket'+kind,parent=panel)
        if value is not None:s.default_value=value
        return s
    socket('Shoulders','Bool',False)
    socket('Two outlines','Bool',False)
    socket('Independent','Bool',False)
    socket('Turn Z 180','Bool',False)
    for label in ['Right path','Right outer','Left path','Left outer']:socket(label)
    steps=socket('Sections','Int',24)
    steps.min_value=2
    steps.max_value=96
    def node(kind,*args,**settings):
        n=g.nodes.new(kind)
        for k,v in settings.items():setattr(n,k,v)
        for i,v in enumerate(args):
            if isinstance(v,bpy.types.NodeSocket):g.links.new(v,n.inputs[i])
            elif v is not None:n.inputs[i].default_value=v
        return n
    def calc(op,a,b):
        return node('ShaderNodeMath',a,b,operation=op).outputs[0]
    def vec(op,a,b=None):
        return node('ShaderNodeVectorMath',a,b,operation=op).outputs[0]
    def scale(a,b):
        return node('ShaderNodeVectorMath',a,None,None,b,operation='SCALE').outputs[0]
    def switch(cond,a,b,kind='VECTOR'):
        return node('GeometryNodeSwitch',cond,a,b,input_type=kind).outputs[0]
    def store(geo,k,domain,tp,val):
        return node('GeometryNodeStoreNamedAttribute',geo,True,k,val,domain=domain,data_type=tp).outputs[0]
    def load(k,tp):
        return node('GeometryNodeInputNamedAttribute',k,data_type=tp).outputs[0]
    old=set(g.nodes)
    gi=node('NodeGroupInput').outputs
    pos=node('GeometryNodeInputPosition').outputs[0]
    x,y,z=node('ShaderNodeSeparateXYZ',pos).outputs
    half=calc('MULTIPLY',.5,calc('MINIMUM',gi['Opening'],calc('MULTIPLY',.99,gi['Inner Diameter'])))
    def absolute(a):return calc('ABSOLUTE',a,None)
    cap=calc('MULTIPLY',calc('LESS_THAN',absolute(calc('SUBTRACT',absolute(x),half)),.00008),calc('GREATER_THAN',z,0))
    mask='_soul_end_face'
    origin='_soul_origin'
    weight='_soul_weight'
    geo=store(base,mask,'FACE','BOOLEAN',cap)
    geo=store(geo,origin,'POINT','FLOAT_VECTOR',pos)
    tip=load(mask,'BOOLEAN')
    stat=node('GeometryNodeAttributeStatistic',geo,tip,z,domain='POINT',data_type='FLOAT')
    fraction=calc('DIVIDE',calc('SUBTRACT',z,stat.outputs['Min']),stat.outputs['Range'])
    geo=store(geo,weight,'POINT','FLOAT',fraction)
    start=node('GeometryNodeRepeatInput')
    end=node('GeometryNodeRepeatOutput')
    start.pair_with_output(end)
    g.links.new(geo,start.inputs['Geometry'])
    g.links.new(gi['Sections'],start.inputs['Iterations'])
    t=calc('DIVIDE',calc('ADD',start.outputs['Iteration'],1.),gi['Sections'])
    def guide(key):
        info=node('GeometryNodeObjectInfo',gi[key],transform_space='RELATIVE')
        path=info.outputs['Geometry']
        length=node('GeometryNodeCurveLength',path).outputs[0]
        def sample(f):
            return node('GeometryNodeSampleCurve',path,None,f,mode='FACTOR').outputs['Position']
        return vec('SUBTRACT',sample(t),sample(0.)),calc('GREATER_THAN',length,.001)
    def movement(side):
        a,ok=guide(side+' path')
        b,ok2=guide(side+' outer')
        both=calc('MULTIPLY',ok,ok2)
        offset=vec('ADD',a,scale(vec('SUBTRACT',b,a),load(weight,'FLOAT')))
        return switch(gi['Two outlines'],a,offset),switch(gi['Two outlines'],ok,both,'BOOLEAN')
    right,r_ok=movement('Right')
    left,l_ok=movement('Left')
    reflected=vec('MULTIPLY',right,switch(gi['Turn Z 180'],(-1,1,1),(-1,-1,1)))
    left=switch(gi['Independent'],reflected,left)
    source=load(origin,'FLOAT_VECTOR')
    is_right=calc('GREATER_THAN',node('ShaderNodeSeparateXYZ',source).outputs[0],0)
    target=vec('ADD',source,switch(is_right,left,right))
    ext=node('GeometryNodeExtrudeMesh',start.outputs['Geometry'],tip,(0.,0.,0.),0.,False,mode='FACES')
    tagged=store(ext.outputs[0],mask,'FACE','BOOLEAN',ext.outputs['Top'])
    moved=node('GeometryNodeSetPosition',tagged,tip,target)
    g.links.new(moved.outputs[0],end.inputs['Geometry'])
    geo=end.outputs[0]
    for k in (mask,origin,weight):geo=node('GeometryNodeRemoveAttribute',geo,None,k).outputs[0]
    enabled=calc('MULTIPLY',gi['Shoulders'],calc('GREATER_THAN',half,.0001))
    enabled=calc('MULTIPLY',enabled,calc('MULTIPLY',r_ok,switch(gi['Independent'],True,l_ok,'BOOLEAN')))
    g.links.new(switch(enabled,base,geo,'GEOMETRY'),dest.inputs['Geometry'])
    # Lay out the additional graph in columns without disturbing existing nodes.
    columns={}
    cells={}
    dx=base.node.location_absolute.x+310
    ordered=[n for n in g.nodes if n!=end]
    ordered.insert(ordered.index(moved)+1,end)
    for n in ordered:
        if n in old:continue
        level=1+max((columns.get(l.from_node,0) for i in n.inputs for l in i.links),default=-1)
        if n==end:level=columns[moved]+1
        columns[n]=level
        n.location=(dx+level*240,-cells.get(level,0)*420)
        cells[level]=cells.get(level,0)+1
    dest.location=(dx+(max(columns.values())+1)*240,0)
    g['soul_shoulders']=1
    assert all(e.is_valid for e in g.links)
    return g
