# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent inner cutter for a centered, cylindrical ring bore (local Y axis)."""
from math import sin, cos, hypot, ceil, pi, sqrt
import json
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

CUT='Soul | Hollow'
OUTLINE='soul_opening_v1'


def solid(name,verts,faces):
    mesh=bpy.data.meshes.new(name)
    try:
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        bm=bmesh.new()
        try:
            bm.from_mesh(mesh)
            if not bm.faces or any(not e.is_manifold for e in bm.edges):
                raise ValueError('Expected a closed solid')
            bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
            if bm.calc_volume(signed=True)<0:
                bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()
        return mesh
    except Exception:
        bpy.data.meshes.remove(mesh)
        raise


def polar(x,y,z,r):
    return Vector(((r+z)*sin(x/r),y,(r+z)*cos(x/r)))


def shell(rows,cols):
    # Grid of two layers with sealed perimeter.
    stride=cols*rows
    for i in range(rows-1):
        for j in range(cols-1):
            a=i*cols+j
            for k in (a,a+stride):
                yield (k,k+1,k+cols+1,k+cols)
    loop=[*range(cols),*range(2*cols-1,stride,cols),
          *range(stride-2,stride-cols-1,-1),*range(stride-2*cols,0,-cols)]
    for a,b in zip(loop,loop[1:]+loop[:1]):
        yield (a,b,b+stride,a+stride)


def boundaries(mesh):
    mesh.calc_loop_triangles()
    verts=[v.co.copy() for v in mesh.vertices]
    if not verts:
        raise ValueError('Empty band')
    radii=[hypot(x,z) for x,y,z in verts]
    r=min(radii)
    if r<0.5:
        raise ValueError('Center the ring on local Y, with the top at +Z')
    outside=[]
    inside=[]
    for tri in mesh.loop_triangles:
        ids=tuple(tri.vertices)
        a=verts[ids[0]]
        inward=tri.normal.dot(Vector((a.x,0,a.z))) < -.95*r
        (inside if inward and max(radii[i] for i in ids)<r+.0005 else outside).append(ids)
    if not inside or not outside:
        raise ValueError('No cylindrical bore found on local Y')
    def tree(faces):
        return BVHTree.FromPolygons(verts,faces,all_triangles=True)
    return r,tree(inside),tree(outside),min(v.y for v in verts),max(v.y for v in verts)


def certify(mesh,tree,t):
    # For any point in a triangle, the barycentric variance is <= longest_edge^2/3.
    # Test the whole triangle against the protected surface. Refine uncertain cases.
    mesh.calc_loop_triangles()
    pts=[v.co.copy() for v in mesh.vertices]
    ds=[tree.find_nearest(p)[3] for p in pts]
    margin=t+.00005
    def verify(a,b,c,da,db,dc,level):
        d=min(da,db,dc)
        if d<margin or level>22:
            raise ValueError('Wall clearance cannot be certified. Reduce coverage or inspect the bore')
        ab=(a-b).length_squared
        bc=(b-c).length_squared
        ca=(c-a).length_squared
        largest=max(ab,bc,ca)
        if d*d-largest/3>=margin*margin:
            return
        if largest==bc:
            a,b,c,da,db,dc=b,c,a,db,dc,da
        elif largest==ca:
            a,b,c,da,db,dc=c,a,b,dc,da,db
        m=(a+b)*.5
        dm=tree.find_nearest(m)[3]
        verify(a,m,c,da,dm,dc,level+1)
        verify(m,b,c,dm,db,dc,level+1)
    for tri in mesh.loop_triangles:
        a,b,c=tri.vertices
        verify(pts[a],pts[b],pts[c],ds[a],ds[b],ds[c],0)
    return min(ds)


def carve(mesh,t,arc,taper):
    r,bore,outer,ymin,ymax=boundaries(mesh)
    pad=.026
    safe=t+pad
    half=arc*r/2
    n=max(8,ceil(half/.19))
    step=half/n
    dy=min(.15,t*.5)
    samples=ceil((ymax-ymin)/dy)
    if samples>3000 or n>2000:
        raise ValueError('Check millimeter units and dimensions')
    def station(i):
        x=i*step
        radial=Vector((sin(x/r),0,cos(x/r)))
        def clear(y):
            if bore.ray_cast((0,y,0),radial,r+.01)[0] is None:
                return False
            return outer.find_nearest(polar(x,y,0,r))[3]>safe+.012
        hits=[j for j in range(samples+1) if clear(ymin+(ymax-ymin)*j/samples)]
        if len(hits)<2:
            return None
        if hits[-1]-hits[0]+1!=len(hits):
            raise ValueError('Disjoint inner surface. Use a shorter continuous opening')
        def edge(idx,direction):
            a=ymin+(ymax-ymin)*idx/samples
            b=a+direction*dy
            for _ in range(11):
                m=(a+b)/2
                if clear(m): a=m
                else: b=m
            return a
        return (x,edge(hits[0],-1),edge(hits[-1],1))
    center=station(0)
    if not center:
        raise ValueError('Top is too thin or has no continuous cylindrical bore')
    def side(sign):
        rows=[]
        for i in range(1,n+1):
            row=station(sign*i)
            if not row:break
            rows.append(row)
        return rows
    rows=side(-1)[::-1]+[center]+side(1)
    if len(rows)<5:
        raise ValueError('Insufficient metal for this wall thickness')
    cols=max(3,ceil(max(b-a for x,a,b in rows)/.22)+1)
    top=[]
    bottom=[]
    depths=[]
    for x,lo,hi in rows:
        f=min(1.,min(x-rows[0][0],rows[-1][0]-x)/max(taper,.001)) if taper else 1.
        factor=f*f*(3-2*f)
        section=[]
        for j in range(cols):
            y=lo+(hi-lo)*j/(cols-1)
            z=0.
            for _ in range(350):
                advance=outer.find_nearest(polar(x,y,z,r))[3]-safe
                if advance<=.0004:break
                z+=advance
                if z>100:raise ValueError('Open surface or unsupported ring dimensions')
            z=z*factor-.015*(1-factor)
            section.append(z)
            top.append(polar(x,y,z,r))
            bottom.append(polar(x,y,-.15,r))
        depths.append(section)
    result=solid('Inner cutter',top+bottom,list(shell(len(rows),cols)))
    try:
        clearance=certify(result,outer,t)
    except Exception:
        bpy.data.meshes.remove(result)
        raise
    return result,dict(radius=r,rows=rows,depth=depths,wall=t,arc=arc,taper=taper,sampled=clearance)


def replace_mesh(obj,mesh):
    old=obj.data
    for mat in old.materials:
        mesh.materials.append(mat)
    obj.data=mesh
    if not old.users:
        bpy.data.meshes.remove(old)


def make(context,name,mesh,body):
    obj=bpy.data.objects.new(name,mesh)
    context.collection.objects.link(obj)
    obj.matrix_world=body.matrix_world.copy()
    return obj


def valid_body(obj,context):
    units=context.scene.unit_settings
    mm=1 if units.system=='NONE' else units.scale_length*1000
    if any(abs(abs(v)*mm-1)>.0001 for v in obj.matrix_world.to_scale()):
        raise ValueError('Use 1 mm per local unit. Apply any extra object scale')


def generate(context,body,wall,arc,taper):
    valid_body(body,context)
    mod=body.modifiers.get(CUT)
    if mod and (mod.type!='BOOLEAN' or (mod.object and OUTLINE not in mod.object)):
        raise ValueError('A different modifier has the same name')
    old=body.get('soul_tool')
    if old and OUTLINE not in old:
        raise ValueError('Invalid cutter link')
    if mod and mod.object!=old:
        raise ValueError('Restore the original cutter link first')
    enabled=mod and mod.show_viewport
    try:
        if mod:mod.show_viewport=False
        context.view_layer.update()
        evaluated=body.evaluated_get(context.evaluated_depsgraph_get())
        mesh=evaluated.to_mesh()
        try:
            bm=bmesh.new()
            bm.from_mesh(mesh)
            valid=bool(bm.faces) and all(e.is_manifold for e in bm.edges)
            bm.free()
            if not valid:raise ValueError('A closed manifold body is required')
            result,data=carve(mesh,wall,arc,taper)
        finally:
            evaluated.to_mesh_clear()
    finally:
        if mod:mod.show_viewport=enabled
    if old:
        replace_mesh(old,result)
        tool=old
        tool.matrix_world=body.matrix_world.copy()
    else:
        tool=make(context,'Inner cutter',result,body)
        body['soul_tool']=tool
    tool[OUTLINE]=json.dumps(data,separators=(',',':'))
    tool.hide_render=True
    tool.display_type='WIRE'
    tool.hide_set(True)
    context.view_layer.update()
    return tool


def cut(body):
    tool=body.get('soul_tool')
    if not tool or OUTLINE not in tool:raise ValueError('Create the inner cutter first')
    mod=body.modifiers.get(CUT) or body.modifiers.new(CUT,'BOOLEAN')
    if mod.type!='BOOLEAN':raise ValueError('Modifier name is in use')
    mod.operation='DIFFERENCE'
    mod.solver='MANIFOLD'
    mod.object=tool
    mod.show_viewport=True
    body.update_tag()
    return mod


def inset(data,gap,thickness):
    # In the developed bore, trim shallow ends and offset each side by a disk.
    rows=data['rows']
    dep=data['depth']
    mid=min(range(len(rows)),key=lambda i:abs(rows[i][0]))
    def viable(i):
        return min(dep[i])>=thickness+.002
    if not viable(mid):
        raise ValueError('The plate is deeper than the available pocket')
    left=right=mid
    while left>0 and viable(left-1):left-=1
    while right+1<len(rows) and viable(right+1):right+=1
    start=rows[left][0]+gap
    end=rows[right][0]-gap
    if end-start<.2:raise ValueError('Not enough room for the plate')
    result=[]
    for x in [start]+[a for a,b,c in rows if start+.001<a<end-.001]+[end]:
        lo=-1e10
        hi=1e10
        for (u,a,b),(v,c,d) in zip(rows[left:right],rows[left+1:right+1]):
            if v<x-gap or u>x+gap:continue
            for y0,y1,sign in ((a,c,1),(b,d,-1)):
                slope=(y1-y0)/(v-u)
                dx=max(u-x,min(v-x,sign*gap*slope/sqrt(1+slope*slope)))
                limit=y0+(x+dx-u)*slope+sign*sqrt(max(0.,gap*gap-dx*dx))
                if sign>0:lo=max(lo,limit)
                else:hi=min(hi,limit)
        if hi-lo<.1:raise ValueError('The requested gap leaves no plate')
        result.append((x,lo,hi))
    return result


def bend_group():
    key='Soul | Bend on bore'
    found=next((g for g in bpy.data.node_groups if g.get('soul_bend')==1),None)
    if found:return found
    g=bpy.data.node_groups.new(key,'GeometryNodeTree')
    g.is_modifier=True
    g['soul_bend']=1
    for mode in ('OUTPUT','INPUT'):
        g.interface.new_socket(name='Geometry',in_out=mode,socket_type='NodeSocketGeometry')
    radius=g.interface.new_socket(name='Radius',in_out='INPUT',socket_type='NodeSocketFloat')
    radius.min_value=.1
    radius.default_value=9.
    def node(kind,x,y,*values):
        n=g.nodes.new(kind)
        n.location=(x,y)
        for i,val in enumerate(values):
            if val is not None:g.links.new(val,n.inputs[i])
        return n
    def math(op,x,y,*values):
        n=node('ShaderNodeMath',x,y,*values)
        n.operation=op
        return n.outputs[0]
    inputs=node('NodeGroupInput',-1000,320).outputs
    p=node('GeometryNodeInputPosition',-1000,-40)
    x,y,z=node('ShaderNodeSeparateXYZ',-810,-40,p.outputs[0]).outputs
    angle=math('DIVIDE',-600,30,x,inputs[1])
    length=math('ADD',-600,-180,z,inputs[1])
    a=math('MULTIPLY',-200,30,math('SINE',-400,30,angle),length)
    b=math('MULTIPLY',-200,-180,math('COSINE',-400,-180,angle),length)
    co=node('ShaderNodeCombineXYZ',0,0,a,y,b)
    dest=node('GeometryNodeSetPosition',200,320,inputs[0],None,co.outputs[0])
    node('NodeGroupOutput',430,320,dest.outputs[0])
    return g


def plate(context,body,gap,thickness):
    from .design_panel import control
    tool=body.get('soul_tool')
    if not tool:raise ValueError('Create a cutter first')
    data=json.loads(tool[OUTLINE])
    rows=inset(data,gap,thickness)
    verts=[(x,y,z) for z in (0.,thickness) for x,lo,hi in rows for y in (lo,hi)]
    mesh=solid('Plate blank',verts,list(shell(len(rows),2)))
    ob=body.get('soul_plate')
    if ob:
        replace_mesh(ob,mesh)
        ob.matrix_world=body.matrix_world.copy()
    else:
        ob=make(context,'Biza',mesh,body)
        body['soul_plate']=ob
    md=next((m for m in ob.modifiers if m.type=='NODES' and m.node_group and m.node_group.get('soul_bend')),None)
    if not md:
        md=ob.modifiers.new('Bend on bore','NODES')
        md.node_group=bend_group()
    control(md,'Radius').value=data['radius']
    ob['soul_fit']=json.dumps([data['radius'],rows,thickness,gap])
    ob.update_tag()
    context.view_layer.update()
    return ob


def pattern(ob):
    from .design_panel import load_group
    if not ob or 'soul_fit' not in ob:raise ValueError('Create a plate first')
    mod=next((m for m in ob.modifiers if m.type=='NODES' and m.node_group and m.node_group.name.startswith('My_Openwork')),None)
    if not mod:
        group=load_group('My_Openwork')
        idx=next(i for i,m in enumerate(ob.modifiers) if m.type=='NODES' and m.node_group and m.node_group.get('soul_bend'))
        mod=ob.modifiers.new('Openwork','NODES')
        mod.node_group=group
        ob.modifiers.move(len(ob.modifiers)-1,idx)
    return mod


def supports(context,body,mode,size,pitch,guide=None):
    from math import atan2
    from bisect import bisect_right
    ob=body.get('soul_plate')
    if not ob or 'soul_fit' not in ob:raise ValueError('Build a plate before seating it')
    r,rows,z,gap=json.loads(ob['soul_fit'])
    x0,x1=rows[0][0],rows[-1][0]
    if size<=gap+.08 or size*2>=min(x1-x0,min(b-a for x,a,b in rows)):
        raise ValueError('Support width must reach under the plate and fit its perimeter')
    vertices=[]
    faces=[]
    overlap=gap+.08
    if mode=='STEP':
        # Continuous seat around the entire opening. Keep both long sides curved.
        rings=[]
        for inset_by in (-overlap,size-overlap):
            edge=[]
            for i,(x,a,b) in enumerate(rows):
                u=(x-x0)/(x1-x0)
                edge.append((x+(1-2*u)*inset_by,a+inset_by,b-inset_by))
            rings.append([(x,a) for x,a,b in edge]+[(x,b) for x,a,b in reversed(edge)])
        count=len(rings[0])
        for h in (z,z+size):
            for ring in rings:
                vertices.extend(polar(x,y,h,r) for x,y in ring)
        for a,b in ((0,1),(1,3),(3,2),(2,0)):
            for i in range(count):
                j=(i+1)%count
                faces.append((a*count+i,a*count+j,b*count+j,b*count+i))
    else:
        xs=[row[0] for row in rows]
        def point(x,side):
            i=max(1,min(len(rows)-1,bisect_right(xs,x)))
            u=(x-xs[i-1])/(xs[i]-xs[i-1])
            return (1-u)*rows[i-1][side]+u*rows[i][side]
        if mode=='MANUAL':
            if not guide or guide.type!='MESH':raise ValueError('Choose a mesh with guide vertices')
            mat=ob.matrix_world.inverted() @ guide.matrix_world
            spots=[]
            for v in guide.data.vertices:
                a,b,c=mat@v.co
                x=atan2(a,c)*r
                if x0+size/2<=x<=x1-size/2:
                    spots.append((x,min((1,2),key=lambda side:abs(point(x,side)-b))))
            if not spots:raise ValueError('No guide points along this opening')
        else:
            if pitch<=size:raise ValueError('Use a pitch larger than the pin')
            n=int((x1-x0-size)/pitch)+1
            spots=[((x0+x1)/2+(i-(n-1)/2)*pitch,side) for i in range(n) for side in (1,2)]
        for x,side in spots:
            sign=1 if side==1 else -1
            y=point(x,side)+sign*(size/2-overlap)
            start=len(vertices)
            vertices.extend(polar(x+i*size/2,y+j*size/2,h,r) for h in (z,z+size)
                            for i in (-1,1) for j in (-1,1))
            faces.extend(tuple(start+k for k in f) for f in shell(2,2))
    mesh=solid('Seat',vertices,faces)
    seat=body.get('soul_seat')
    if seat:
        replace_mesh(seat,mesh)
        seat.matrix_world=ob.matrix_world.copy()
    else:
        seat=make(context,'Seat',mesh,ob)
        body['soul_seat']=seat
    seat.name='Ledge' if mode=='STEP' else 'Square supports'
    return seat


class SoulHollowOptions(bpy.types.PropertyGroup):
    wall:bpy.props.FloatProperty(name='Min wall (mm)',default=.7,min=.1,soft_max=3,precision=3)
    arc:bpy.props.FloatProperty(name='Coverage',subtype='ANGLE',default=pi,min=.05,max=1.94*pi)
    taper:bpy.props.FloatProperty(name='Fade (mm)',description='Zero leaves a straight end wall',default=0,min=0,soft_max=8)
    thickness:bpy.props.FloatProperty(name='Plate (mm)',default=.45,min=.05,soft_max=2)
    gap:bpy.props.FloatProperty(name='Gap per side (mm)',default=.1,min=0,soft_max=1,precision=3)
    mode:bpy.props.EnumProperty(name='Seat',items=[('BUTT','Butt','No additional support'),('STEP','Ledge','Perimeter seat'),('PINS','Pins','Automatic square supports'),('MANUAL','Vertex pins','Project points onto nearest side')])
    size:bpy.props.FloatProperty(name='Support (mm)',default=.6,min=.05,soft_max=2)
    pitch:bpy.props.FloatProperty(name='Pitch (mm)',default=4,min=.1,soft_max=10)
    guide:bpy.props.PointerProperty(name='Points',type=bpy.types.Object)


class JEWEL_OT_hollow(bpy.types.Operator):
    bl_idname='jewel.hollow'
    bl_label='Inner pocket and plate'
    bl_options={'REGISTER','UNDO'}
    action:bpy.props.EnumProperty(items=[(v,v.title(),'') for v in ('BUILD','CUT','PLATE','PATTERN','SEAT')])
    @classmethod
    def poll(cls,context):
        ob=context.object
        return bool(ob and ob.type=='MESH' and ob.is_editable and context.mode=='OBJECT')
    def execute(self,context):
        body=context.object
        p=body.soul_hollow
        try:
            if self.action=='BUILD':
                obj=generate(context,body,p.wall,p.arc,p.taper)
                data=json.loads(obj[OUTLINE])
                x0,x1=data['rows'][0][0],data['rows'][-1][0]
                self.report({'INFO'},f"Coverage {(x1-x0)/data['radius']*180/pi:.1f} deg. Wall checked on cutter")
            elif self.action=='CUT':cut(body)
            elif self.action=='PLATE':plate(context,body,p.gap,p.thickness)
            elif self.action=='PATTERN':pattern(body.get('soul_plate'))
            elif self.action=='SEAT':
                if p.mode=='BUTT':
                    if body.get('soul_seat'):raise ValueError('Separate the existing support before butt fitting')
                else:supports(context,body,p.mode,p.size,p.pitch,p.guide)
        except (ValueError,RuntimeError) as err:
            self.report({'WARNING'},str(err))
            return {'CANCELLED'}
        return {'FINISHED'}


class VIEW3D_PT_soul_hollow(bpy.types.Panel):
    bl_label='Hollow & Biza'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Jewelry'
    bl_options={'DEFAULT_CLOSED'}
    bl_order=1
    @classmethod
    def poll(cls,context):
        return JEWEL_OT_hollow.poll(context)
    def draw(self,context):
        body=context.object
        p=body.soul_hollow
        box=self.layout
        box.label(text='Ring axis Y  /  Top +Z')
        for k in ('wall','arc','taper'):box.prop(p,k)
        row=box.row(align=True)
        row.operator('jewel.hollow',text='Rebuild Cutter' if body.get('soul_tool') else 'Build Cutter').action='BUILD'
        row.operator('jewel.hollow',text='Add Difference').action='CUT'
        if not body.get('soul_tool'):return
        box.separator()
        for k in ('thickness','gap'):box.prop(p,k)
        ob=body.get('soul_plate')
        box.operator('jewel.hollow',text='Update Biza' if ob else 'Create Biza').action='PLATE'
        if not ob:return
        box.operator('jewel.hollow',text='Add Openwork').action='PATTERN'
        box.prop(p,'mode')
        if p.mode!='BUTT':
            box.prop(p,'size')
            if p.mode=='MANUAL':box.prop(p,'guide')
            if p.mode=='PINS':box.prop(p,'pitch')
            box.operator('jewel.hollow',text='Build / Update Seat').action='SEAT'
        elif body.get('soul_seat'):
            box.label(text='Previous seat remains separate',icon='INFO')


classes=(SoulHollowOptions,JEWEL_OT_hollow,VIEW3D_PT_soul_hollow)
def register():
    for cls in classes:bpy.utils.register_class(cls)
    bpy.types.Object.soul_hollow=bpy.props.PointerProperty(type=SoulHollowOptions)
def unregister():
    del bpy.types.Object.soul_hollow
    for cls in reversed(classes):bpy.utils.unregister_class(cls)
