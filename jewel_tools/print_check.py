# SPDX-License-Identifier: GPL-3.0-or-later
"""Check and export evaluated metal. Never apply a modifier to the user's object."""
import math
import os
from pathlib import Path
from struct import pack
from tempfile import NamedTemporaryFile

import bpy
import bmesh
from bpy_extras.io_utils import ExportHelper
from mathutils.bvhtree import BVHTree


def inspect_metal(context, min_wall=0.3):
    ob = context.active_object
    if not ob or ob.type != 'MESH' or 'gem' in ob:
        raise ValueError("Select an active metal mesh")
    context.view_layer.update()
    dg = context.evaluated_depsgraph_get()
    evaluated = ob.evaluated_get(dg)
    units = context.scene.unit_settings
    scale = 1.0 if units.system == 'NONE' else units.scale_length * 1000.
    gems = other = 0
    for i in dg.object_instances:
        if not i.is_instance or not i.parent or i.parent.original != ob:
            continue
        if 'gem' in i.object.original:
            gems += 1
        elif i.object.type == 'MESH' and i.object.data.polygons and abs(i.matrix_world.determinant())>1e-12:
            other += 1
    bm = bmesh.new()
    try:
        bm.from_mesh(evaluated.data)
        if not bm.faces:
            raise ValueError("No top-level mesh. Use Build Metal Mesh first")
        bm.transform(evaluated.matrix_world)
        if evaluated.matrix_world.to_3x3().determinant()<0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        for v in bm.verts:
            v.co *= scale
            if not all(math.isfinite(x) for x in v.co):
                raise ValueError("Mesh has non-finite coordinates")
        # Remove numerical slivers on the export copy only (threshold in mm).
        bmesh.ops.dissolve_degenerate(bm,dist=1.e-5,edges=bm.edges[:])
        bm.verts.index_update()
        dims = tuple(max(v.co[k] for v in bm.verts)-min(v.co[k] for v in bm.verts) for k in range(3))
        bad = sum(not e.is_manifold or not e.is_contiguous for e in bm.edges)
        loose = sum(not v.is_manifold for v in bm.verts)
        bmesh.ops.triangulate(bm,faces=bm.faces[:])
        bm.normal_update()
        bm.faces.index_update()
        unseen = set(bm.faces)
        shells = inward = 0
        while unseen:
            shells += 1
            todo = [unseen.pop()]
            origin = todo[0].verts[0].co
            signed = 0.
            while todo:
                f = todo.pop()
                a,b,c = (v.co-origin for v in f.verts)
                signed += a.dot(b.cross(c))
                for e in f.edges:
                    for other_face in e.link_faces:
                        if other_face in unseen:
                            unseen.remove(other_face)
                            todo.append(other_face)
            inward += signed <= 0.
        coords = [v.co.copy() for v in bm.verts]
        triangles = [tuple(v.index for v in f.verts) for f in bm.faces]
        tree = BVHTree.FromPolygons(coords,triangles,all_triangles=True)
        clashes = sum(i<j and set(triangles[i]).isdisjoint(triangles[j]) for i,j in tree.overlap(tree))
        thin = 0
        if min_wall>0.0001:
            for f in bm.faces:
                direction = -f.normal
                if not direction.length_squared:
                    continue
                _, n, idx, dist = tree.ray_cast(f.calc_center_median()+direction*0.0001, direction, min_wall-0.0001)
                if idx is not None and idx!=f.index and n.dot(direction)>0.5 and dist+0.00011<min_wall:
                    thin += 1
        degenerate = sum(f.calc_area()<=1.e-12 for f in bm.faces)
        errors = [f"{n} {msg}" for n,msg in (
            (other,"unrealized mesh instances, use Build Metal Mesh"),
            (bad,"open or inconsistent edges"),(loose,"non-manifold vertices"),
            (inward,"inverted or zero-volume shells"),(degenerate,"degenerate triangles"),
            (clashes,"non-adjacent triangle intersections"),(thin,"thin wall samples")) if n]
        return dict(errors=errors,stones=gems,shells=shells,volume=bm.calc_volume(signed=True),
                    dimensions=dims,intersections=clashes,thin=thin,coords=coords,triangles=triangles)
    finally:
        bm.free()


def write_stl(filename, check):
    if check['errors']:
        raise ValueError(', '.join(check['errors']))
    path = Path(filename)
    if path.suffix.lower()!='.stl':
        raise ValueError("Use a .stl file")
    temp = None
    try:
        with NamedTemporaryFile(dir=path.parent,delete=False) as fh:
            temp = fh.name
            fh.write(pack('<80sI',b'Jewelry Suite | evaluated metal | mm',len(check['triangles'])))
            for face in check['triangles']:
                a,b,c = (check['coords'][i] for i in face)
                normal = (b-a).cross(c-a).normalized()
                fh.write(pack('<12fH',*normal,*a,*b,*c,0))
        os.replace(temp,path)
    finally:
        if temp:
            Path(temp).unlink(missing_ok=True)


class _Metal:
    min_wall: bpy.props.FloatProperty(name='Min Wall (mm)',min=0.,default=0.3,precision=3,
                                     description="Inward samples on triangles, zero disables wall checks")
    density: bpy.props.FloatProperty(name='Density (g/cm³)',min=0.,default=0.,
                                    description="Enter your alloy density to estimate metal mass")
    @classmethod
    def poll(cls,context):
        return context.mode=='OBJECT' and context.object and context.object.type=='MESH' and context.object.select_get()

    def run(self,context,export=False):
        try:
            result=inspect_metal(context,self.min_wall)
            summary = ' x '.join(f'{d:.2f}' for d in result['dimensions'])+' mm'
            summary+=f" | {result['volume']:.2f} mm³ | {result['shells']} shells | {result['stones']} gems"
            if self.density>0:
                summary+=f" | {result['volume']*self.density/1000:.3f} g"
            if result['errors']:
                self.report({'WARNING'},summary+' | '+', '.join(result['errors']))
                return {'CANCELLED'} if export else {'FINISHED'}
            if export:
                write_stl(bpy.path.abspath(self.filepath),result)
            self.report({'INFO'},('STL saved | ' if export else '')+summary)
            return {'FINISHED'}
        except (OSError,ValueError) as e:
            self.report({'ERROR'},str(e))
            return {'CANCELLED'}


class JEWEL_OT_check_metal(_Metal,bpy.types.Operator):
    """Inspect the active evaluated mesh and tagged stone instances without editing them"""
    bl_idname='jewel.check_metal'
    bl_label='Check Active Metal'

    def invoke(self,context,event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self,context):
        return self.run(context)


class JEWEL_OT_export_metal_stl(_Metal,bpy.types.Operator,ExportHelper):
    """Recheck and export only the active evaluated metal, in millimeters"""
    bl_idname='jewel.export_metal_stl'
    bl_label='Checked Metal STL'
    filename_ext='.stl'
    filter_glob: bpy.props.StringProperty(default='*.stl',options={'HIDDEN'})

    def execute(self,context):
        return self.run(context,True)


CLASSES=(JEWEL_OT_check_metal,JEWEL_OT_export_metal_stl)

def register():
    for cls in CLASSES:
        if not cls.is_registered:
            bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
