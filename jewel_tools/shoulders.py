# SPDX-License-Identifier: GPL-3.0-or-later
"""Editable Bezier controls for the two optional shoulder constructions."""
import bpy
from math import sqrt
from .design_panel import modifier,control


def setup(context,ob,outlines,independent=False,turn=False):
    md=modifier(ob,{'My_Profile_Band'})
    if not md or not md.node_group.get('soul_shoulders'):
        raise ValueError('Use a new Band with manual shoulder inputs')
    def value(k):return control(md,k).value
    def put(k,v):control(md,k).value=v
    r=value('Inner Diameter')/2
    t=value('Top Thickness') or value('Thickness')
    if value('Opening')<.0001:put('Opening',r*1.2)
    half=min(value('Opening')/2,r*.99)
    if half<.2:raise ValueError('Increase the opening to make room for the shoulders')
    previous=value('Two outlines')
    for side,sign in [('Right',1),('Left',-1)]:
        if sign<0 and not independent:continue
        for key,level in ([(' path',0.),(' outer',1.)] if outlines else [(' path',.5)]):
            label=side+key
            existing=value(label)
            if existing and (previous==outlines or key==' outer'):continue
            slot='soul_'+label+('_edges' if outlines else '_axis')
            obj=ob.get(slot)
            if not obj:
                data=bpy.data.curves.new(label,'CURVE')
                data.dimensions='3D'
                data.resolution_u=24
                spline=data.splines.new('BEZIER')
                spline.bezier_points.add(2)
                for i,(x,y,h) in enumerate([(half,0,sqrt((r+t*level)**2-half**2)),
                                               (half*.61,.22,r+.2+(1.15*t if outlines else t)*level),
                                               (half*.26,.4,r+.9+(1.38*t if outlines else t)*level)]):
                    pt=spline.bezier_points[i]
                    pt.co=(sign*x,y,h)
                    pt.handle_left_type=pt.handle_right_type='AUTO'
                obj=bpy.data.objects.new('Shoulder | '+side+(' axis' if not outlines else ' inner' if not level else ' outer'),data)
                context.collection.objects.link(obj)
                obj.matrix_world=ob.matrix_world.copy()
                obj.show_in_front=True
                obj.hide_render=True
                ob[slot]=obj
            put(label,obj)
    for key,v in (('Two outlines',outlines),('Independent',independent),('Turn Z 180',turn),('Shoulders',True)):
        put(key,v)
    md.node_group=md.node_group
    ob.update_tag()
    context.view_layer.update()


class JEWEL_OT_shoulders(bpy.types.Operator):
    bl_idname='jewel.shoulders'
    bl_label='Create shoulder guides'
    bl_options={'REGISTER','UNDO'}
    outlines:bpy.props.BoolProperty(name='Inner and outer',default=False)
    relation:bpy.props.EnumProperty(name='Opposite side',items=[('MIRROR','Mirror','Reflect across local X'),('TURN','Turn 180 degrees','Rotate around local Z'),('FREE','Independent','Use separate left curves')])
    def execute(self,context):
        try:
            setup(context,context.object,self.outlines,self.relation=='FREE',self.relation=='TURN')
        except ValueError as err:
            self.report({'WARNING'},str(err))
            return {'CANCELLED'}
        return {'FINISHED'}


def register():bpy.utils.register_class(JEWEL_OT_shoulders)
def unregister():bpy.utils.unregister_class(JEWEL_OT_shoulders)
