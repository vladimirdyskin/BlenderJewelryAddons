"""Compose editable setting and band generators from the MyAssets masters."""
from pathlib import Path
import runpy

import bpy


class Graph:
    def __init__(self, name, specs):
        g = bpy.data.node_groups.get(name) or bpy.data.node_groups.new(name, 'GeometryNodeTree')
        self.tree = g
        g.is_modifier = True
        g.nodes.clear()
        items = g.interface.items_tree
        if not any(i.item_type == 'SOCKET' and i.in_out == 'OUTPUT' for i in items):
            g.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        for key, kind, default, *bounds in specs:
            if any(i.item_type == 'SOCKET' and i.name == key and i.in_out == 'INPUT' for i in items):
                continue
            s = g.interface.new_socket(name=key, in_out='INPUT', socket_type='NodeSocket'+kind)
            if default is not None:
                s.default_value = default
            if bounds:
                s.min_value, s.max_value = bounds
        self.inputs = self.node('NodeGroupInput', 0, 0).outputs

    def put(self, dest, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, dest)
        elif value is not None:
            dest.default_value = value

    def node(self, kind, x, y, args=None, **props):
        n = self.tree.nodes.new(kind)
        n.location = x, y
        for k, v in props.items():
            setattr(n, k, v)
        for key, value in (args or {}).items():
            self.put(n.inputs[key], value)
        return n

    def group(self, name, x, y, forwarded, overrides=None):
        args = {key: self.inputs[key] for key in forwarded}
        args.update(overrides or {})
        n = self.node('GeometryNodeGroup', x, y, args, node_tree=bpy.data.node_groups[name])
        n.width = 200
        for s in n.inputs:
            if not s.is_linked and s.name not in args:
                s.hide = True
        return n.outputs

    def select(self, x, y, toggle, no, yes):
        return self.node('GeometryNodeSwitch', x, y,
                         {'Switch': toggle, 'False': no, 'True': yes}, input_type='GEOMETRY').outputs[0]

    def finish(self, x, geo):
        self.node('NodeGroupOutput', x, 0, {0: geo})
        return self.tree


def build_setting():
    """Keep cut-specific dimensions and seating logic inside the existing groups."""
    name = 'My_Setting'
    menus = ('Cut','Tip','Type')
    previous = {}
    for o in bpy.data.objects:
        for md in o.modifiers:
            if md.type == 'NODES' and md.node_group and md.node_group.name == name:
                for key in menus:
                    sock = md.node_group.interface.items_tree.get(key)
                    if sock:
                        previous[md,key] = getattr(md.properties.inputs, sock.identifier).value
    b = Graph(name, [
        ('Geometry','Geometry',None), ('Cut','Menu',None),
        ('Width','Float',2.,0.1,100.), ('Length','Float',3.,0.1,100.),
        ('Height','Float',0.,0.,100.), ('Type','Menu',None),
        ('Prongs','Bool',True), ('Tip','Menu',None),
        ('Count','Int',4,2,32), ('Prong Diameter','Float',0.5,0.05,10.),
        ('Cast Thickness','Float',0.4,0.05,10.), ('Wall','Float',0.45,0.05,10.),
        ('Below Culet','Float',0.4,0.,10.), ('Set','Bool',False),
        ('Material','Material',None),
    ])
    i = b.inputs
    # Only isolated control vertices belong to this generator. A default cube
    # must never be passed into the final metal union as a solid.
    connected = b.node('GeometryNodeInputMeshVertexNeighbors',-220,-460).outputs['Vertex Count']
    controls = b.node('GeometryNodeDeleteGeometry',20,-490,
                      {'Geometry':i['Geometry'], 'Selection':connected},domain='POINT').outputs[0]
    stone = b.group('My_Stone', 250, 0, ['Cut','Width','Length','Height','Below Culet','Set'],
                    {'Geometry':controls})[0]
    prongs = b.group('My_Stone_Prongs', 500, -120, ['Tip','Count','Material'],
                     {'Geometry':stone, 'ø':i['Prong Diameter']})[0]
    assembly = b.select(750, 0, i['Prongs'], stone, prongs)
    cast = b.group('My_Stone_Cast', 960, 0, ['Type','Cast Thickness','Wall','Material'],
                   {'Geometry':assembly})[0]
    seat = b.group('My_Setting_Bool', 1200, 0, [], {'Geometry':cast})[0]
    ng = b.finish(1450, seat)
    for key, help_text in {
        'Prongs':'Disable for a plain bezel. Keep enabled for wall, basket or crown settings.',
        'Count':'Number of prongs for the round cut. Other cuts use their own outline sites.',
        'Height':'Zero uses the native height of the stone scaled to its width.',
        'Wall':'Wall thickness for the Bezel type.',
        'Set':'Preview the bent tips or closed bezel lip.',
    }.items():
        ng.interface.items_tree[key].description = help_text
    for (md,key), value in previous.items():
        getattr(md.properties.inputs, ng.interface.items_tree[key].identifier).value = value
    return ng


def build_ring_row():
    """A single source of dimensions for band, stones, shared prongs and bores."""
    band = runpy.run_path(str(Path(__file__).with_name('gn_ring_build.py')))['SOCKETS']
    b = Graph('My_Ring_Row', [
        *((key, kind.removeprefix('NodeSocket'), val, *([lo, hi] if lo is not None else []))
          for key, kind, val, lo, hi in band),
        ('List','String','1.6x6, 2x2'), ('Gap','Float',0.1,0.,5.),
        ('Offset','Float',0.,-500.,500.), ('Show Stones','Bool',True),
        ('Prongs','Bool',True), ('Prong Offset','Float',0.375,0.,3.),
        ('Prong Scale','Float',1.,0.1,5.), ('Cut Seats','Bool',True),
        ('Cutter Scale','Float',1.,0.1,3.),
    ])
    i = b.inputs
    ring = b.group('My_Ring',250,0,[s[0] for s in band])
    row = b.group('Gems List on Curve',500,-100,['List','Gap','Offset'],{'Geometry':ring['Curve']})[0]
    prongs = b.group('My_Prongs',760,-160,[],{
        'Geometry':row, 'Prongs':bpy.data.objects['SingleProng'], 'Show Stones':False,
        'Realize':True, 'Scale by Stone':True, 'Prong at Start':True, 'Prong at End':True,
        'Inner Offset':i['Prong Offset'], 'Outer Offset':i['Prong Offset'],
        'Inner Scale XY':i['Prong Scale'], 'Outer Scale XY':i['Prong Scale'],
        'Metal Material':i['Material'],
    })[0]
    union = b.node('GeometryNodeMeshBoolean',1060,0,operation='UNION',solver='MANIFOLD')
    for part in (ring['Geometry'],prongs):
        b.put(union.inputs['Mesh 2'], part)
    metal = b.select(1300,0,i['Prongs'],ring['Geometry'],union.outputs[0])

    # Round cutters need only their local Z axis and the source diameter.
    points = b.node('GeometryNodeInstancesToPoints',780,-840,{0:row}).outputs[0]
    def attr(name,kind,y):
        return b.node('GeometryNodeInputNamedAttribute',780,y,{'Name':name},data_type=kind).outputs[0]
    up = attr('gem_up','FLOAT_VECTOR',-1060)
    diam = attr('gem_size','FLOAT',-1340)
    rotation = b.node('FunctionNodeAlignRotationToVector',1010,-1050,{'Vector':up},axis='Z').outputs[0]
    size = b.node('ShaderNodeMath',1010,-1350,{0:diam,1:i['Cutter Scale']},operation='MULTIPLY').outputs[0]
    scale = b.node('ShaderNodeCombineXYZ',1230,-1350,{0:size,1:size,2:diam}).outputs[0]
    cutter = b.node('GeometryNodeObjectInfo',1020,-670,
                    {'Object':bpy.data.objects['SampleCutter'],'As Instance':False})
    cutters = b.node('GeometryNodeInstanceOnPoints',1450,-660,{
        'Points':points,'Instance':cutter.outputs['Geometry'],'Rotation':rotation,'Scale':scale,
    }).outputs[0]
    cut = b.node('GeometryNodeMeshBoolean',1670,0,{'Mesh 1':metal,'Mesh 2':cutters},
                 operation='DIFFERENCE',solver='MANIFOLD')
    cut_metal = b.select(1880,0,i['Cut Seats'],metal,cut.outputs[0])
    paint = b.node('GeometryNodeSetMaterial',2090,0,{'Geometry':cut_metal,'Material':i['Material']})
    visible = b.select(1880,-350,i['Show Stones'],None,row)
    join = b.node('GeometryNodeJoinGeometry',2300,0,{0:paint.outputs[0]})
    b.put(join.inputs[0],visible)
    ng = b.finish(2510,join.outputs[0])
    for key, help_text in {
        'List':'Round diameter x count. Largest stones in the center. Leave blank for a plain band.',
        'Gap':'Edge gap measured along the outer guide, not the chord.',
        'Offset':'Distance from the crown along the guide. The full row must fit.',
        'Prong Offset':'Lateral distance as a fraction of the local stone diameter.',
        'Show Stones':'Hide stone instances to inspect the cut metal without removing the seats.',
        'Cutter Scale':'Scale cutter width relative to the stone. Height follows the diameter.',
        'Top Width':'Zero inherits Width.', 'Top Thickness':'Zero inherits Thickness.',
    }.items():
        ng.interface.items_tree[key].description = help_text
    return ng


if __name__ == '__main__':
    build_setting()
    build_ring_row()
