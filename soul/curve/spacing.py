"""Run from factory startup in background. All objects are temporary test fixtures."""
from math import sin, cos, tau, hypot, atan2, dist
from pathlib import Path
import csv
import bpy

HERE = Path(__file__).resolve().parent
GROUPS = ["My_Gems_Curve", "My_Gems_On_Curve"]
LENGTH, RADIUS, SIZE = 12.35, 4.0, 1.5
N = 256


def new_object(data):
    obj = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def proxy():
    mesh = bpy.data.meshes.new("Synthetic round girdle")
    pts = [(cos(tau*i/N)/2, sin(tau*i/N)/2, 0) for i in range(N)]
    mesh.from_pydata(pts, [], [list(range(N))])
    mesh.update()
    return new_object(mesh)


def make_curve(arc):
    data = bpy.data.curves.new("Test arc" if arc else "Test line", "CURVE")
    data.dimensions = "3D"
    data.twist_mode = "Z_UP"
    poly = data.splines.new("POLY")
    poly.points.add(512)
    for i, p in enumerate(poly.points):
        u = i / 512
        t = LENGTH*u/RADIUS
        x, y = (RADIUS*sin(t), RADIUS*(1-cos(t))) if arc else (LENGTH*u, 0)
        p.co = (x,y,0,1)
        p.radius = 1 + 2*u
        p.tilt = tau/4  # Keep the round girdles in the XY plane.
    return new_object(data)


def measure(curve, group, gem, arc, auto, exact):
    mod = curve.modifiers.new("Test", "NODES")
    mod.node_group = group
    settings = {"Diam": gem, "Show Prongs": False, "Show Cast": False, "Show Cutter": False,
                "Realize": True, "Spacing": TARGET, "Gem Size": SIZE, "Auto Size": auto}
    if exact is not None:
        settings["Exact Spacing"] = exact
    ids = {s.name:s.identifier for s in group.interface.items_tree
           if s.item_type=="SOCKET" and s.in_out=="INPUT"}
    for k, v in settings.items():
        if k in ids:
            if hasattr(mod, "properties"):
                getattr(mod.properties.inputs, ids[k]).value = v
            else:
                mod[ids[k]] = v
        else:
            assert k.startswith("Show ")
    curve.update_tag()
    bpy.context.view_layer.update()
    obj = curve.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    assert mesh and len(mesh.polygons)>1, (group.name, arc, auto, exact, mod.execution_time)
    stones = []
    for face in mesh.polygons:
        assert len(face.vertices)==N
        points = [mesh.vertices[i].co[:] for i in face.vertices]
        x,y,z = (sum(ax)/N for ax in zip(*points))
        radii = [hypot(a-x,b-y) for a,b,c in points]
        assert max(radii)-min(radii)<1e-5 and abs(z)<1e-5, (min(radii), max(radii), z,face.normal[:],group.name)
        s = RADIUS*atan2(x,RADIUS-y) if arc else x
        stones.append((s,(x,y,z),sum(radii)/N))
    obj.to_mesh_clear()
    curve.modifiers.remove(mod)
    stones.sort()
    return stones


assert bpy.app.background and not bpy.data.filepath
with bpy.data.libraries.load(str(HERE.parents[1]/"tools/tests/fixtures/CurveSpacing.blend")) as (src, dst):
    dst.node_groups = GROUPS.copy()
gem = proxy()
rows = []
for TARGET in (0.10, 0.05):
    for arc in [False, True]:
        curve = make_curve(arc)
        for group in dst.node_groups:
            for auto in [False, True]:
                for exact in ([False,True] if group.name==GROUPS[1] else [None]):
                    stones = measure(curve, group, gem, arc, auto, exact)
                    gaps = []
                    for i, ((s,p,r),(t,q,u)) in enumerate(zip(stones,stones[1:])):
                        gap = dist(p,q)-r-u
                        gaps.append(gap)
                        rows.append((TARGET,group.name, "arc" if arc else "line",auto,exact,i,s,t,2*r,2*u,gap,t-s-r-u))
                    print(TARGET, group.name, "arc" if arc else "line", auto, exact, len(stones),
                          f"{min(gaps):.6f}..{max(gaps):.6f}", flush=True)

with (HERE / "pairs.csv").open("w", newline="") as file:
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow("target group path auto exact pair s1 s2 d1 d2 edge_gap path_gap".split())
    writer.writerows(rows)
