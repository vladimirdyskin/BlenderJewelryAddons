"""Build standalone, locally transformable setting components in a new library."""
from pathlib import Path
import math
import sys
import bpy

PARTS = {'My_Part_Cast':'My_Stone_Cast', 'My_Part_Prongs':'My_Stone_Prongs',
         'My_Part_Cutter':'My_Stone_Cutter'}
CATALOG = '0d8c4291-31b6-4372-87df-d74166d6de54'


def unseated_cast(g):
    """Edit the disposable appended copy only. Preserve the wall slot and all profiles."""
    if g.library or g.users > 1:
        raise RuntimeError('Expected an unused local cast master')
    g.name='Part Cast Blank'
    # The master has a special Bezel path. Bypass its subtraction, preview
    # and seated flag together, leaving its subdivision and profile intact.
    seat, = [n for n in g.nodes if n.type=='MESH_BOOLEAN' and n.operation=='DIFFERENCE'
             and n.parent and n.parent.label=='Bezel Seat']
    preview, = [n for n in g.nodes if n.type=='JOIN_GEOMETRY' and n.parent
                and n.parent.label=='Bezel Seat' and any(l.from_node.type=='SWITCH' and
                l.from_node.inputs['False'].is_linked for l in n.inputs[0].links)]
    marker, = [n for n in g.nodes if n.type=='STORE_NAMED_ATTRIBUTE'
               and n.inputs['Name'].default_value=='set_seated']
    def bypass(node, source):
        for edge in list(node.outputs[0].links):
            g.links.new(source,edge.to_socket)
        g.nodes.remove(node)
    blank=seat.inputs['Mesh 1'].links[0].from_socket
    if blank.node.type!='SUBDIVISION_SURFACE':
        raise RuntimeError('Unexpected bezel profile')
    bypass(seat,blank)
    metal, = [l.from_socket for l in preview.inputs[0].links if l.from_node.inputs['False'].is_linked]
    bypass(preview,metal)
    bypass(marker,marker.inputs['Geometry'].links[0].from_socket)
    # Delete upstream nodes that served only the discarded seat operations.
    live=set()
    pending=[n for n in g.nodes if n.type in {'GROUP_OUTPUT','WARNING'}]
    incoming={}
    for link in g.links:
        incoming.setdefault(link.to_node,[]).append(link.from_node)
    while pending:
        n=pending.pop()
        if n in live:
            continue
        live.add(n)
        pending.extend(incoming.get(n,()))
        if n.parent:
            pending.append(n.parent)
    for n in list(g.nodes):
        if n not in live:
            g.nodes.remove(n)
        elif n.type=='FRAME' and n.label=='Bezel Seat':
            n.label='Cast profiles'
    for key in ('ShowCutter','Bezel Cutter'):
        g.interface.remove(g.interface.items_tree[key])
    slot=g.interface.items_tree['CastBool']
    slot.default_value=False
    slot.description='Optional horizontal slot in the wall'
    operations=[n for n in g.nodes if n.type=='MESH_BOOLEAN']
    if len(operations)!=1 or operations[0].parent.label!='Subdivision, Slot':
        raise RuntimeError('Unexpected subtraction in the blank cast')
    return g


def component(name, master):
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.is_modifier = True
    link = g.links.new

    def node(kind,x,y,**props):
        n = g.nodes.new(kind)
        n.location=(x,y)
        for key,val in props.items():
            setattr(n,key,val)
        return n

    def socket(key,kind,**props):
        s = g.interface.new_socket(name=key,in_out='INPUT',socket_type='NodeSocket'+kind)
        for prop,val in props.items():
            setattr(s,prop,val)
        return s

    def expose(tree,skip):
        panels={}
        for s in tree.interface.items_tree:
            if s.item_type!='SOCKET' or s.in_out!='INPUT' or s.name in skip:
                continue
            key = s.name
            section = s.parent.name
            if section and section not in panels:
                panels[section]=g.interface.new_panel(section,default_closed=section not in ('Cast','Prongs'))
            item=g.interface.new_socket(name=key,in_out='INPUT',socket_type=s.socket_type,parent=panels.get(section))
            for prop in ('subtype','min_value','max_value','description','default_value'):
                if hasattr(s,prop) and not (prop=='default_value' and s.socket_type=='NodeSocketMenu'):
                    setattr(item,prop,getattr(s,prop))
            yield s.name,key

    g.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    socket('Geometry','Geometry')
    socket('Stone','Object',description='Follow a My_Stone object. Clear the link to hide this part.')
    if name=='My_Part_Prongs':
        for key in ('Only Prong','Skip Prong'):
            socket(key,'Int',min_value=0,max_value=128,description='One-based island number. Zero disables this filter.')
    if name=='My_Part_Cast':
        socket('Crown Count','Int',default_value=4,min_value=2,max_value=32)
        socket('Crown Rotation','Float',subtype='ANGLE',default_value=math.pi/4)
        socket('Crown by Count','Bool',default_value=False,description='Spread Crown Count evenly along the girdle of any cut. '
               'Off: Count and Rotation work for Round, other cuts use their own places')
    metal=bpy.data.node_groups[master]
    controls=list(expose(metal,{'Geometry','Stones','Stones Collection'}))
    inputs=node('NodeGroupInput',-1150,100).outputs

    def group(tree,controls,x,y):
        n=node('GeometryNodeGroup',x,y,node_tree=tree)
        n.width=205
        for key,source in controls:
            link(inputs[source],n.inputs[key])
        return n

    # Keep only stone carriers. Never copy metal from an existing stack.
    info=node('GeometryNodeObjectInfo',-850,360,transform_space='ORIGINAL')
    link(inputs['Stone'],info.inputs['Object'])
    parts=node('GeometryNodeSeparateComponents',-640,320)
    link(info.outputs['Geometry'],parts.inputs[0])
    stream=parts.outputs['Instances']
    if name=='My_Part_Cast':
        for j,(attr,kind,key) in enumerate([('set_count','INT','Crown Count'),('set_rotz','FLOAT','Crown Rotation'),
                                               ('set_even','BOOLEAN','Crown by Count')]):
            store=node('GeometryNodeStoreNamedAttribute',-190+230*j,310,domain='INSTANCE',data_type=kind)
            store.inputs['Name'].default_value=attr
            link(stream,store.inputs['Geometry'])
            link(inputs[key],store.inputs['Value'])
            stream=store.outputs[0]
    part=group(metal,controls,520,250)
    link(stream,part.inputs['Geometry'])
    result=part.outputs[0]
    if name=='My_Part_Prongs':
        island=node('GeometryNodeInputMeshIsland',390,-805)
        index=node('ShaderNodeMath',590,-805,operation='ADD')
        index.inputs[1].default_value=1.
        link(island.outputs['Island Index'],index.inputs[0])
        def compare(key,op,y):
            n=node('FunctionNodeCompare',820,y,data_type='INT',operation=op)
            link(index.outputs[0],n.inputs['A'])
            link(inputs[key],n.inputs['B'])
            return n.outputs[0]
        only=node('FunctionNodeBooleanMath',1030,-440,operation='AND')
        link(inputs['Only Prong'],only.inputs[0])
        link(compare('Only Prong','NOT_EQUAL',-500),only.inputs[1])
        exclude=node('FunctionNodeBooleanMath',1240,-465,operation='OR')
        link(only.outputs[0],exclude.inputs[0])
        link(compare('Skip Prong','EQUAL',-780),exclude.inputs[1])
        delete=node('GeometryNodeDeleteGeometry',1450,250,domain='POINT')
        link(result,delete.inputs[0])
        link(exclude.outputs[0],delete.inputs['Selection'])
        result=delete.outputs[0]
    x=1670 if name=='My_Part_Prongs' else 820
    split=node('GeometryNodeSeparateComponents',x,240)
    link(result,split.inputs[0])
    relative=node('GeometryNodeObjectInfo',x,-80,transform_space='RELATIVE')
    link(inputs['Stone'],relative.inputs['Object'])
    transform=node('GeometryNodeTransform',x+250,240)
    transform.inputs['Mode'].default_value='Matrix'
    link(relative.outputs['Transform'],transform.inputs['Transform'])
    link(split.outputs['Mesh'],transform.inputs[0])
    link(transform.outputs[0],node('NodeGroupOutput',x+490,240).inputs[0])
    if any(not l.is_valid for l in g.links):
        raise ValueError(name)
    if name=='My_Part_Prongs':
        g['jewel_prong_overrides']=1
    g.asset_mark()
    g.asset_data.catalog_id=CATALOG
    g.asset_data.description='Independent metal component. Choose a stone to fit and follow.'
    g.use_fake_user=True
    print(name,len(g.nodes),len(g.links))


def publish(source,dest):
    if not bpy.app.background or bpy.data.filepath or Path(dest).exists():
        raise ValueError('Use factory startup with a new destination')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='NONE'
    with bpy.data.libraries.load(source,link=False,clear_asset_data=True) as (src,load):
        load.node_groups=[*PARTS.values(),'My_Stone','My_Metal_Bool','My_Setting_Bool','My_Openwork']
    bpy.data.node_groups['My_Metal_Bool'].use_fake_user=True
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import gn_prong_overrides,gn_shoulders_build
    import gn_openwork_build
    gn_openwork_build.build_group()
    gn_prong_overrides.build()
    with bpy.data.libraries.load(str(Path(source).with_name('JewelryDesigns.blend')),link=False,clear_asset_data=True) as (src,load):
        load.node_groups=['My_Profile_Band']
    gn_shoulders_build.build_group().use_fake_user=True
    blank=unseated_cast(bpy.data.node_groups['My_Stone_Cast'])
    for key in ('My_Openwork','My_Stone','My_Setting_Bool','My_Stone_Prongs','My_Stone_Cutter',blank.name):
        bpy.data.node_groups[key].use_fake_user=True
    # The Stone button tells the current stone from older copies already in a file (jewel_tools/design_panel.py).
    bpy.data.node_groups['My_Stone']['jewel_params']=1
    for name,master in PARTS.items():
        component(name,blank.name if name=='My_Part_Cast' else master)
    bpy.ops.wm.save_as_mainfile(filepath=dest,compress=True)


if __name__=='__main__':
    publish(*sys.argv[sys.argv.index('--')+1:])
