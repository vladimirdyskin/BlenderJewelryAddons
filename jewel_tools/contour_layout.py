# SPDX-License-Identifier: GPL-3.0-or-later
"""Editable rows of JewelCraft instances along a single guide.

Exact spacing uses distances between filled convex girdle outlines, not
faceted solids. The source table must face local +Z. Re-run after changes
to the guide, the source shape or its scale.
"""
from bisect import bisect_right
from itertools import combinations
from math import cos, sin, isfinite

import bpy
from mathutils import Matrix, Vector, geometry

KEY = "_jewel_contour_layout"
EPS = 1e-5
LIMIT = 512


def _guide(context, curve, mm):
    """Read Blender's evaluated spline and native tilt frames without editing the guide."""
    context.view_layer.update()
    dg = context.evaluated_depsgraph_get()
    evaluated = curve.evaluated_get(dg)
    geo = evaluated.evaluated_geometry()
    curves = geo.curves
    if curves is None or len(curves.curves) != 1:
        raise ValueError("Use one guide spline without a bevel or fill")
    cyclic = bool("cyclic" in curves.attributes and curves.attributes["cyclic"].data[0].value)
    world = evaluated.matrix_world.copy()
    if abs(world.determinant()) < 1e-12:
        raise ValueError("Guide scale cannot be zero")
    normal_matrix = world.to_3x3().inverted().transposed()
    mesh = bpy.data.meshes.new("Contour sampler")
    probe = bpy.data.objects.new("Contour sampler", mesh)
    graph = bpy.data.node_groups.new("Contour sampler", "GeometryNodeTree")
    try:
        context.scene.collection.objects.link(probe)
        graph.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        new, link = graph.nodes.new, graph.links.new
        info = new("GeometryNodeObjectInfo")
        info.transform_space = "ORIGINAL"
        info.inputs["Object"].default_value = curve
        points = new("GeometryNodeCurveToPoints")
        points.mode = "EVALUATED"
        link(info.outputs["Geometry"], points.inputs["Curve"])
        data = points.outputs["Points"]
        for name in ("Tangent", "Normal"):
            store = new("GeometryNodeStoreNamedAttribute")
            store.data_type = "FLOAT_VECTOR"
            store.inputs["Name"].default_value = name
            link(data, store.inputs["Geometry"])
            link(points.outputs[name], store.inputs["Value"])
            data = store.outputs[0]
        verts = new("GeometryNodePointsToVertices")
        link(data, verts.inputs["Points"])
        link(verts.outputs[0], new("NodeGroupOutput").inputs[0])
        probe.modifiers.new("Sample", "NODES").node_group = graph
        context.view_layer.update()
        data = probe.evaluated_get(context.evaluated_depsgraph_get()).data
        if len(data.vertices) < 2:
            raise ValueError("The guide needs at least two points")
        directions = data.attributes["Tangent"].data
        normals = data.attributes["Normal"].data
        frames = [((world @ v.co) * mm, (world.to_3x3() @ directions[v.index].vector).normalized(),
                   (normal_matrix @ normals[v.index].vector).normalized()) for v in data.vertices]
    finally:
        bpy.data.objects.remove(probe, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        bpy.data.node_groups.remove(graph)
    if cyclic:
        frames.append(frames[0])
    arc = [0.]
    for a, b in zip(frames, frames[1:]):
        arc.append(arc[-1] + (a[0] - b[0]).length)
    if arc[-1] < EPS:
        raise ValueError("The guide is too short")

    def at(s):
        i = min(bisect_right(arc, s) - 1, len(arc) - 2)
        t = (s - arc[i]) / max(arc[i+1] - arc[i], 1e-12)
        p, tangent, normal = (a.lerp(b, t) for a, b in zip(frames[i], frames[i+1]))
        tangent.normalize()
        across = normal.cross(tangent).normalized()
        if across.length < 0.9:
            raise ValueError("Degenerate guide frame. Check for a reversed segment or duplicate point")
        return p, tangent, across, tangent.cross(across).normalized()

    return arc[-1], cyclic, at


def _shape(context, gem, rotation):
    e = gem.evaluated_get(context.evaluated_depsgraph_get())
    scale = e.matrix_world.to_scale()
    if min(scale) < EPS or e.matrix_world.determinant() < 0:
        raise ValueError("Use a positively scaled stone")
    mesh = e.data
    if len(mesh.vertices) < 3:
        raise ValueError("Select a JewelCraft stone with a mesh")
    points = [Vector((v.co.x * scale.x, v.co.y * scale.y)) for v in mesh.vertices]
    hull = [points[i] for i in geometry.convex_hull_2d(points)]
    if len(hull) < 3:
        raise ValueError("Degenerate girdle contour")
    c, s = cos(rotation), sin(rotation)
    outline = [(x*c - y*s, x*s + y*c) for x, y in hull]
    if min(max(axis)-min(axis) for axis in zip(*outline)) < EPS:
        raise ValueError("The stone must have a nonzero XY outline")
    return scale, outline


def _closest(simplex):
    """Closest point of a simplex to the origin and its supporting feature."""
    origin = Vector((0., 0., 0.))
    best = simplex[0]
    feature = [best]
    for a, b in combinations(simplex, 2):
        ab = b - a
        if ab.length_squared < 1e-16:
            continue
        t = max(0., min(1., -a.dot(ab) / ab.length_squared))
        p = a.lerp(b, t)
        if p.length_squared <= best.length_squared:
            best, feature = p, [a, b] if 0. < t < 1. else [a if t == 0. else b]
    for a, b, c in combinations(simplex, 3):
        if (b-a).cross(c-a).length_squared < 1e-16:
            continue
        p = geometry.closest_point_on_tri(origin, a, b, c)
        if p.length_squared + 1e-14 < best.length_squared:
            best, feature = p, [a, b, c]
    if len(simplex) == 4:
        a, b, c, d = simplex
        matrix = Matrix((b-a, c-a, d-a)).transposed()
        if abs(matrix.determinant()) > 1e-12:
            bary = matrix.inverted() @ -a
            if min(bary) >= 0 and sum(bary) <= 1:
                return origin, []
    return best, feature


def girdle_distance(a, b):
    """GJK distance between two convex polygons in 3D, zero on overlap."""
    nearest = a[0] - b[0]
    simplex = [nearest]
    for _ in range(48):
        distance = nearest.length
        if distance <= EPS * 0.1:
            return 0.
        axis = nearest / distance
        support = min(a, key=axis.dot) - max(b, key=axis.dot)
        if distance - axis.dot(support) < EPS * 0.1:
            return distance
        nearest, simplex = _closest([*simplex, support])
    return nearest.length


def _place(length, cyclic, frame, outline, gap, rotation, exact):
    xs, ys = zip(*outline)
    span = max(xs) - min(xs)
    radius = max((x*x + y*y)**0.5 for x, y in outline)
    scan = min(span, max(ys)-min(ys))*0.25 + gap*0.25
    target = max(gap, EPS)
    c, s = cos(rotation), sin(rotation)
    rows = []

    def candidate(u):
        pos, x, y, z = frame(u)
        contour = [pos + x*a + y*b for a, b in outline]
        return pos, x, z, x*c + y*s, contour

    def fits(row):
        for prev in reversed(rows):
            if (prev[0]-row[0]).length < 2*radius+target:
                if girdle_distance(prev[-1], row[-1]) < target:
                    return False
        return True

    u = 0. if cyclic else max(0., -min(xs))
    end = length - (0. if cyclic else max(0., max(xs)))
    if cyclic and span + gap > length:
        raise ValueError("The stone is too large for this closed guide")
    while u <= end + EPS:
        if len(rows) >= LIMIT:
            raise ValueError(f"More than {LIMIT} stones. Use a shorter guide or larger spacing")
        rows.append(candidate(min(u, length)))
        if not exact:
            u += span + gap
            if cyclic and u + span + gap > length+EPS:
                break
            continue
        lo = u
        while lo < end - EPS:
            hi = min(lo + scan, end)
            if fits(candidate(hi)):
                for _ in range(28):
                    if hi - lo < EPS:
                        break
                    mid = (lo + hi)/2
                    if fits(candidate(mid)):
                        hi = mid
                    else:
                        lo = mid
                u = hi
                break
            lo = hi
        else:
            break
    if not rows:
        raise ValueError("The stone is longer than the guide")
    return rows, span


def _group():
    group = next((g for g in bpy.data.node_groups if g.get(KEY) == 1 and not g.library), None)
    if group:
        return group
    group = bpy.data.node_groups.new("Contour Layout", "GeometryNodeTree")
    group.is_modifier = True
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Stone", in_out="INPUT", socket_type="NodeSocketObject")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    link = group.links.new

    def node(kind, x, y):
        n = group.nodes.new(kind)
        n.location = x,y
        return n

    def field(name, y):
        n = node("GeometryNodeInputNamedAttribute", -520, y)
        n.data_type = "FLOAT_VECTOR"
        n.inputs["Name"].default_value = name
        return n.outputs[0]

    inputs = node("NodeGroupInput", -720, 320)
    source = node("GeometryNodeObjectInfo", -450, 240)
    source.transform_space = "ORIGINAL"
    source.inputs["As Instance"].default_value = True
    link(inputs.outputs["Stone"], source.inputs["Object"])
    rot = node("FunctionNodeAxesToRotation", -250, -120)
    rot.primary_axis, rot.secondary_axis = "Z", "X"
    link(field("gem_up", -100),rot.inputs["Primary Axis"])
    link(field("_contour_x", -300),rot.inputs["Secondary Axis"])
    inst = node("GeometryNodeInstanceOnPoints", 0, 300)
    link(inputs.outputs["Geometry"], inst.inputs["Points"])
    link(source.outputs["Geometry"], inst.inputs["Instance"])
    link(rot.outputs[0], inst.inputs["Rotation"])
    link(field("_contour_scale", -500), inst.inputs["Scale"])
    link(inst.outputs[0], node("NodeGroupOutput", 240, 300).inputs[0])
    group[KEY] = 1
    return group


def _sources(context, curve_name="", gem_name=""):
    selected = context.selected_objects
    if curve_name or gem_name:
        curve, gem = (context.scene.objects.get(n) for n in (curve_name, gem_name))
    elif len(selected)==1 and selected[0].get(KEY)==1:
        obj = selected[0]
        return obj.get("_contour_curve"), obj.get("_contour_stone"), obj
    elif len(selected)==2:
        curve = next((o for o in selected if o.type=="CURVE"), None)
        gem = next((o for o in selected if o.type=="MESH" and "gem" in o), None)
    else:
        return None, None, None
    if curve is None or gem is None:
        return None, None, None
    output = next((o for o in context.scene.objects if o.get(KEY)==1 and
                   o.get("_contour_curve")==curve and o.get("_contour_stone")==gem), None)
    return curve, gem, output


def rebuild(context, curve, gem, output=None, *, gap=0.1, rotation=0., spacing="EXACT"):
    if not curve or not gem or curve.type!="CURVE" or gem.type!="MESH" or "gem" not in gem:
        raise ValueError("Select a curve and one JewelCraft stone, or select a generated row")
    if output and (output.library or output.get(KEY)!=1 or output.type!="MESH" or output.data.shape_keys):
        raise ValueError("Choose an editable Contour Layout result without shape keys")
    if not isfinite(gap) or gap < 0 or not isfinite(rotation) or spacing not in {"EXACT","ARC"}:
        raise ValueError("Invalid spacing parameters")
    units = context.scene.unit_settings
    mm = 1. if units.system == 'NONE' else units.scale_length * 1000.
    length, cyclic, frame = _guide(context,curve,mm)
    scale, outline = _shape(context,gem,rotation)
    outline = [(x*mm, y*mm) for x, y in outline]
    rows, span = _place(length,cyclic,frame,outline,gap,rotation,spacing=="EXACT")
    group = _group()
    md = next((m for m in output.modifiers if m.type=="NODES" and m.node_group==group),None) if output else None
    carrier = bpy.data.meshes.new("Contour points")
    span /= mm
    carrier.from_pydata([r[0]/mm for r in rows], [], [])
    def attr(name, kind, values):
        field = carrier.attributes.new(name, kind, "POINT")
        prop = "vector" if kind == "FLOAT_VECTOR" else "value"
        for item, value in zip(field.data, values):
            setattr(item, prop, value)
    attr("gem_order", "INT", range(len(rows)))
    attr("gem_r", "FLOAT", [span/2]*len(rows))
    attr("gem_size", "FLOAT", [span]*len(rows))
    attr("gem_mirror", "FLOAT", [1.]*len(rows))
    attr("gem_along", "FLOAT_VECTOR", (r[1] for r in rows))
    attr("gem_up", "FLOAT_VECTOR", (r[2] for r in rows))
    attr("_contour_x", "FLOAT_VECTOR", (r[3] for r in rows))
    attr("_contour_scale", "FLOAT_VECTOR", [scale]*len(rows))
    carrier.update()
    if output is None:
        output = bpy.data.objects.new("Contour Layout", carrier)
        context.collection.objects.link(output)
        output[KEY] = 1
    else:
        old = output.data
        output.data = carrier
        if old.users == 0:
            bpy.data.meshes.remove(old)
    output.parent = curve
    output.matrix_parent_inverse = curve.matrix_world.inverted()
    output.matrix_basis = Matrix.Identity(4)
    output["_contour_curve"], output["_contour_stone"] = curve,gem
    output["_contour_gap"], output["_contour_rotation"], output["_contour_spacing"] = gap,rotation,spacing
    if not md:
        md = output.modifiers.new("Contour Layout", "NODES")
        md.node_group = group
    getattr(md.properties.inputs,group.interface.items_tree["Stone"].identifier).value = gem
    output.update_tag()
    context.view_layer.update()
    return output


class JEWEL_OT_contour_layout(bpy.types.Operator):
    """Select a guide curve and one JewelCraft stone. Re-run on the result after editing the inputs"""
    bl_idname = "jewel.contour_layout"
    bl_label = "Contour Layout"
    bl_options = {"REGISTER", "UNDO"}

    curve_name: bpy.props.StringProperty(options={"HIDDEN","SKIP_SAVE"})
    gem_name: bpy.props.StringProperty(options={"HIDDEN","SKIP_SAVE"})
    gap: bpy.props.FloatProperty(name="Gap (mm)",default=0.1,min=0.,precision=3)
    rotation: bpy.props.FloatProperty(name="Rotation",default=0.,subtype="ANGLE")
    spacing: bpy.props.EnumProperty(name="Spacing",items=[
        ("EXACT","3D Girdle","Minimum distance between convex girdle contours in space"),
        ("ARC","Arc Length","Projected stone width plus gap along the guide")],default="EXACT")

    @classmethod
    def poll(cls, context):
        return context.mode=="OBJECT"

    def _inputs(self, context):
        curve,gem,output = _sources(context,self.curve_name,self.gem_name)
        if output:
            for key in ("gap","rotation","spacing"):
                if not self.properties.is_property_set(key):
                    setattr(self,key,output["_contour_"+key])
        return curve,gem,output

    def invoke(self,context,event):
        curve,gem,output = self._inputs(context)
        if not curve or not gem:
            self.report({"WARNING"},"Select one curve and a JewelCraft stone, or select a generated row")
            return {"CANCELLED"}
        return context.window_manager.invoke_props_dialog(self)

    def execute(self,context):
        try:
            row = rebuild(context,*self._inputs(context),gap=self.gap,rotation=self.rotation,spacing=self.spacing)
        except ValueError as exc:
            self.report({"WARNING"},str(exc))
            return {"CANCELLED"}
        if row.visible_get() and not row.hide_select:
            for obj in context.selected_objects:
                obj.select_set(False)
            row.select_set(True)
            context.view_layer.objects.active = row
        self.report({"INFO"},f"Contour Layout: {len(row.data.vertices)} stones")
        return {"FINISHED"}


def register():
    if not JEWEL_OT_contour_layout.is_registered:
        bpy.utils.register_class(JEWEL_OT_contour_layout)


def unregister():
    if JEWEL_OT_contour_layout.is_registered:
        bpy.utils.unregister_class(JEWEL_OT_contour_layout)
