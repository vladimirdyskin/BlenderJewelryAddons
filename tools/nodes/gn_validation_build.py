"""Non-destructive checks on top-level mesh and tagged stone instances.

Thin-wall sampling casts inward from face centers. It assumes outward normals
and does not establish a global minimum wall thickness. Pair checks use
center distance and gem_r radii, so they are approximate for non-round cuts.
"""
from pathlib import Path
import runpy

import bpy

GROUP_NAME = "My_Validation"
LIMIT = 256
EPS = 0.0001
SOCKETS = [
    ("Geometry", "NodeSocketGeometry", None, None, None),
    ("Min Wall", "NodeSocketFloat", 0.3, 0.0, 100.0),
    ("Min Gap", "NodeSocketFloat", 0.05, 0.0, 100.0),
]

EDGE_WARNING = "Mesh edges have fewer or more than two adjacent faces."
WALL_WARNING = "Inward rays at face centers detected a wall below Min Wall."
GAP_WARNING = "Stone centers are closer than their combined gem_r radii plus Min Gap."
SKIP_WARNING = f"Stone gap check skipped: more than {LIMIT} tagged instances."


def build_group():
    helpers = runpy.run_path(str(Path(__file__).with_name("gn_facet_ring_build.py")))
    ng = helpers["new_group"](GROUP_NAME, SOCKETS)
    items = ng.interface.items_tree
    for name, kind in (("Non-Manifold Edges", "Int"), ("Thin Faces", "Int"),
                       ("Close Pairs", "Int"), ("Gap Skipped", "Bool")):
        if name not in items:
            ng.interface.new_socket(name=name, in_out="OUTPUT", socket_type="NodeSocket" + kind)
    items["Min Wall"].description = "Inward samples at face centers, opposing surfaces within 60 degrees. Zero disables the check."
    items["Min Gap"].description = f"Compare spherical bounds of up to {LIMIT} top-level gem_r instances."
    items["Gap Skipped"].description = "True when too many tagged stones prevent the gap check."

    b = helpers["Builder"](ng, "Top-level geometry")
    m = b.fmath
    gi = b.node("NodeGroupInput").outputs
    parts = b.chain(gi["Geometry"], "GeometryNodeSeparateComponents").outputs
    mesh = parts["Mesh"]

    def vector(op, a, v):
        n = b.node("ShaderNodeVectorMath", operation=op)
        b.put(n.inputs[0], a)
        b.put(n.inputs["Scale"] if op == "SCALE" else n.inputs[1], v)
        return n.outputs["Value" if op in {"DISTANCE", "DOT_PRODUCT"} else "Vector"]

    def total(geo, field, domain):
        stat = b.chain(geo, "GeometryNodeAttributeStatistic", domain=domain)
        b.link(field, stat.inputs["Attribute"])
        return stat.outputs["Sum"]

    def warning(condition, msg):
        w = b.node("GeometryNodeWarning", warning_type="WARNING")
        b.link(condition, w.inputs["Show"])
        w.inputs["Message"].default_value = msg

    b.section = "Edge adjacency"
    neighbors = b.node("GeometryNodeInputMeshEdgeNeighbors").outputs["Face Count"]
    bad = m("ABSOLUTE", m("SUBTRACT", neighbors, 2))
    edges = total(mesh, m("GREATER_THAN", bad, 0), "EDGE")
    warning(edges, EDGE_WARNING)

    b.section = "Face-center wall samples"
    pos = b.node("GeometryNodeInputPosition").outputs[0]
    normal = b.node("GeometryNodeInputNormal").outputs["Normal"]
    inward = vector("SCALE", normal, -1.)
    source = vector("ADD", pos, vector("SCALE", inward, EPS))
    ray = b.chain(mesh, "GeometryNodeRaycast", "Target Geometry")
    b.link(source, ray.inputs["Source Position"])
    b.link(inward, ray.inputs["Ray Direction"])
    b.link(m("MAXIMUM", 0, m("SUBTRACT", gi["Min Wall"], EPS * 1.1)), ray.inputs["Ray Length"])
    # Reject the source face and glancing hits on the side of a hole.
    opposing = m("GREATER_THAN", vector("DOT_PRODUCT", inward, ray.outputs["Hit Normal"]), 0.5)
    thin = m("MULTIPLY", ray.outputs["Is Hit"], opposing)
    faces = b.switch(m("GREATER_THAN", gi["Min Wall"], EPS), 0, total(mesh, thin, "FACE"))
    warning(faces, WALL_WARNING)

    b.section = "Tagged stone instances"
    radius = b.named("gem_r", "FLOAT")
    cloud = b.chain(parts["Instances"], "GeometryNodeInstancesToPoints", "Instances")
    b.link(m("GREATER_THAN", radius, 0), cloud.inputs["Selection"])
    data = cloud.outputs["Points"]
    count = b.chain(data, "GeometryNodeAttributeDomainSize", component="POINTCLOUD").outputs["Point Count"]
    skipped = m("GREATER_THAN", count, LIMIT)
    warning(skipped, SKIP_WARNING)

    # Allocate at most LIMIT squared points. The upper triangle counts each pair once.
    b.section = "Pairwise stone clearances"
    n = b.switch(skipped, count, 0)
    pairs = b.node("GeometryNodePoints")
    b.link(m("MULTIPLY", n, n), pairs.inputs["Count"])
    index = b.node("GeometryNodeInputIndex").outputs[0]
    i = b.imath("DIVIDE", index, n)
    j = b.imath("MODULO", index, n)

    def sample(field, k, kind):
        s = b.chain(data, "GeometryNodeSampleIndex", data_type=kind)
        b.link(field, s.inputs["Value"])
        b.link(k, s.inputs["Index"])
        return s.outputs["Value"]

    dist = vector("DISTANCE", sample(pos, i, "FLOAT_VECTOR"), sample(pos, j, "FLOAT_VECTOR"))
    radii = m("ADD", sample(radius, i, "FLOAT"), sample(radius, j, "FLOAT"))
    required = m("ADD", radii, gi["Min Gap"])
    clash = m("LESS_THAN", dist, m("SUBTRACT", required, EPS * 0.1))
    close = total(pairs.outputs[0], m("MULTIPLY", m("LESS_THAN", i, j), clash), "POINT")
    warning(close, GAP_WARNING)

    b.section = "Unchanged geometry and counts"
    out = b.node("NodeGroupOutput")
    for socket, value in (("Geometry", gi["Geometry"]), ("Non-Manifold Edges", edges),
                          ("Thin Faces", faces), ("Close Pairs", close), ("Gap Skipped", skipped)):
        b.link(value, out.inputs[socket])
    b.layout()
    return ng


if __name__ == "__main__":
    build_group()
