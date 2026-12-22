"""Editable studs, pendants, articulated round tennis links and a toggle clasp.

Run in the master library containing My_Setting. All dimensions are in local
model units. Each group produces metal mesh and preserves the gem instances.
"""
from pathlib import Path
from math import pi
import runpy

import bpy

_HELPERS = runpy.run_path(str(Path(__file__).resolve().with_name("gn_facet_ring_build.py")))
MATERIAL = ("Material", "NodeSocketMaterial", None, None, None)
SETTING = [
    ("Cut", "NodeSocketMenu", None, None, None),
    ("Width", "NodeSocketFloat", 4., 1.5, 24.),
    ("Length", "NodeSocketFloat", 6., 1.5, 30.),
    ("Wall", "NodeSocketFloat", .45, .25, 1.5),
]


class Accessory(_HELPERS["Builder"]):
    def __init__(self, name, specs):
        previous = bpy.data.node_groups.get(name)
        self.cuts = []
        if previous and previous.interface.items_tree.get("Cut"):
            key = previous.interface.items_tree["Cut"].identifier
            for obj in bpy.data.objects:
                for md in obj.modifiers:
                    if md.type == 'NODES' and md.node_group == previous:
                        self.cuts.append((md, getattr(md.properties.inputs, key).value))
        super().__init__(_HELPERS["new_group"](name, [*specs, MATERIAL]), "Parameters")
        self.g = self.node("NodeGroupInput").outputs

    def make(self, kind, args, **props):
        nd = self.node(kind, **props)
        for key, val in args.items():
            self.put(nd.inputs[key], val)
        return nd.outputs

    def add(self, a, b):
        return self.fmath("ADD", a, b)

    def sub(self, a, b):
        return self.fmath("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.fmath("MULTIPLY", a, b)

    def div(self, a, b):
        return self.fmath("DIVIDE", a, b)

    def move(self, geo, xyz, rotation=(0, 0, 0)):
        return self.make("GeometryNodeTransform", {0: geo, "Translation": self.vec(*xyz),
                                                    "Rotation": rotation})[0]

    def union(self, *parts):
        union = self.node("GeometryNodeMeshBoolean", operation="UNION", solver="MANIFOLD")
        for geo in parts:
            self.link(geo, union.inputs["Mesh 2"])
        return union.outputs[0]

    def loop(self, radius, wire):
        path = self.make("GeometryNodeCurvePrimitiveCircle", {"Resolution": 48, "Radius": radius})[0]
        section = self.make("GeometryNodeCurvePrimitiveCircle",
                            {"Resolution": 16, "Radius": self.mul(wire, .5)})[0]
        return self.make("GeometryNodeCurveToMesh", {"Curve": path, "Profile Curve": section})[0]

    def bar(self, width, length, xyz):
        stem = self.make("GeometryNodeMeshCylinder", {"Radius": self.mul(width, .5), "Depth": length})[0]
        return self.move(stem, xyz, (0, pi/2, 0))

    def bezel(self, diameter=None):
        self.section = "Stone and closed bezel"
        args = {"Type":"Bezel", "Prongs":False, "Material":self.g["Material"], "Below Culet":.7}
        if diameter is None:
            args.update({k:self.g[k] for k, *_ in SETTING})
        else:
            args.update({"Width":diameter, "Wall":.4, "Below Culet":.4})
        setting = self.node("GeometryNodeGroup", node_tree=bpy.data.node_groups["My_Setting"])
        for k, v in args.items():
            self.put(setting.inputs[k], v)
        for s in setting.inputs:
            s.hide = s.name not in args
        parts = self.make("GeometryNodeSeparateComponents", {0:setting.outputs[0]})
        bbox = self.make("GeometryNodeBoundBox", {0:parts["Mesh"]})
        floor = self.make("ShaderNodeSeparateXYZ", {0:bbox["Min"]})["Z"]
        return parts["Mesh"], parts["Instances"], floor

    def rim(self, metal, z, axis):
        # Anchor against the evaluated side at the actual attachment height.
        start = self.vec(50 if axis=="X" else 0, 50 if axis=="Y" else 0, z)
        direction = (-1,0,0) if axis=="X" else (0,-1,0)
        ray = self.make("GeometryNodeRaycast", {"Target Geometry":metal, "Source Position":start,
                                                 "Ray Direction":direction, "Ray Length":100.})
        sample = self.make("GeometryNodeSampleIndex", {0:metal, "Value":ray["Hit Position"], "Index":0},
                           data_type="FLOAT_VECTOR", domain="POINT")
        return self.make("ShaderNodeSeparateXYZ", {0:sample[0]})[axis]

    def paint(self, metal):
        return self.make("GeometryNodeSetMaterial", {0:metal, "Material":self.g["Material"]})[0]

    def finish(self, geo):
        self.section = "Output"
        self.link(geo, self.node("NodeGroupOutput").inputs[0])
        self.layout()
        for md, cut in self.cuts:
            getattr(md.properties.inputs, self.ng.interface.items_tree["Cut"].identifier).value = cut
        return self.ng


def build_earring():
    b = Accessory("My_Earring", [*SETTING,
        ("Post Length","NodeSocketFloat",10.,5.,22.),
        ("Post Diameter","NodeSocketFloat",.85,.55,1.6),
        ("Groove Depth","NodeSocketFloat",.09,0.,.3),
        ("Groove Offset","NodeSocketFloat",1.6,1.,3.),
    ])
    metal, gems, floor = b.bezel()
    g = b.g
    b.section = "Bridge below culet"
    z = b.sub(floor, .15)
    # Sample slightly above the rounded lower edge, then inset the bridge ends.
    rim = b.rim(metal,b.add(floor,.25),"X")
    bridge = b.bar(.85,b.mul(2,b.sub(rim,.12)),(0,0,z))

    b.section = "Post with lathed groove"
    post = b.make("GeometryNodeMeshCylinder", {"Radius":1., "Depth":6., "Side Segments":6})[0]
    pos = b.make("ShaderNodeSeparateXYZ", {0:b.node("GeometryNodeInputPosition").outputs[0]})
    idx = b.add(pos["Z"],3.)
    r = b.mul(.5,g["Post Diameter"])
    neck = b.sub(r,b.fmath("MINIMUM",b.mul(r,.4),g["Groove Depth"]))
    radius = b.pick(idx, [b.mul(r,.6),r,r,neck,neck,r,r])
    off = g["Groove Offset"]
    length = g["Post Length"]
    level = b.pick(idx, [0.,.24,b.sub(off,.34),b.sub(off,.15),b.add(off,.15),b.add(off,.34),b.add(length,.42)])
    tip = b.sub(b.sub(z,.425),length)
    post = b.set_position(post, b.vec(b.mul(pos["X"],radius),b.mul(pos["Y"],radius),b.add(tip,level)))
    b.ng.interface.items_tree["Post Length"].description = "Free length from the back of the bridge to the tip."
    b.ng.interface.items_tree["Groove Depth"].description = "Radial recess limited to 40 percent of the post radius."
    return b.finish(b.join(b.paint(b.union(metal,bridge,post)),gems))


def build_pendant():
    b = Accessory("My_Pendant", [*SETTING,
        ("Bail Diameter","NodeSocketFloat",3.,1.,12.),
        ("Wire Diameter","NodeSocketFloat",.85,.4,2.),
        ("Flat Bail","NodeSocketBool",False,None,None),
    ])
    metal, gems, floor = b.bezel()
    b.section = "Bail at upper rim"
    wire = b.g["Wire Diameter"]
    radius = b.mul(.5,b.add(b.g["Bail Diameter"],wire))
    z = b.mul(.5,floor)
    rim = b.rim(metal,z,"Y")
    y = b.add(b.add(rim,radius),b.mul(.16,wire))
    loop = b.loop(radius,wire)
    angle = b.switch(b.g["Flat Bail"],pi/2,0.)
    loop = b.move(loop,(0,y,z),b.vec(0,angle,0))
    b.ng.interface.items_tree["Bail Diameter"].description = "Clear inner diameter of the eye."
    b.ng.interface.items_tree["Flat Bail"].description = "Hole along Z for a jump ring. Off: hole along X for the chain."
    return b.finish(b.join(b.paint(b.union(metal,loop)),gems))


def build_clasp():
    b = Accessory("My_Clasp", [
        ("Ring Diameter","NodeSocketFloat",8.,5.,25.),
        ("Wire Diameter","NodeSocketFloat",1.,.6,1.8),
        ("Bar Diameter","NodeSocketFloat",1.4,.7,2.5),
        ("Overhang","NodeSocketFloat",2.,1.,6.),
        ("Eye Diameter","NodeSocketFloat",2.2,1.,5.),
    ])
    g = b.g
    b.section = "Receiver and chain eye"
    wire = g["Wire Diameter"]
    radius = b.mul(.5,b.add(g["Ring Diameter"],wire))
    # Reserve clearance for threading the narrow end of the bar and its eye.
    eye = b.fmath("MINIMUM",g["Eye Diameter"], b.mul(.35,g["Ring Diameter"]))
    eye_wire = b.fmath("MINIMUM",b.mul(.72,wire),b.mul(.12,g["Ring Diameter"]))
    er = b.mul(.5,b.add(eye,eye_wire))
    lug = b.loop(er,eye_wire)
    ring = b.loop(radius,wire)
    lug_y = b.add(b.add(radius,er),b.mul(.46,wire))
    receiver = b.union(ring,b.move(lug,(0,lug_y,0)))

    b.section = "Toggle bar and center eye"
    length = b.mul(2,b.add(b.add(radius,b.mul(.5,wire)),g["Overhang"]))
    dia = b.fmath("MINIMUM",g["Bar Diameter"],b.mul(.32,g["Ring Diameter"]))
    bar = b.bar(dia,length,(0,0,0))
    lug_y = b.add(b.mul(.5,dia),er)
    toggle = b.union(bar,b.move(lug,(0,lug_y,0)))
    y = b.add(b.add(radius,wire),b.add(b.add(lug_y,er),b.add(eye_wire,1.)))
    separated = b.move(toggle,(0,b.mul(-1.,y),0))
    b.ng.interface.items_tree["Ring Diameter"].description = "Clear opening. Bar and eye diameters are capped to fit."
    b.ng.interface.items_tree["Overhang"].description = "Bar projection beyond the receiver on each side."
    return b.finish(b.paint(b.join(receiver,separated)))


def build_bracelet():
    b = Accessory("My_Tennis_Bracelet", [
        ("Wrist Diameter","NodeSocketFloat",54.,35.,100.),
        ("Count","NodeSocketInt",0,0,100),
        ("Gem Size","NodeSocketFloat",3.,2.,6.),
        ("Wire Diameter","NodeSocketFloat",.38,.30,.55),
    ])
    g = b.g
    metal, gems, floor = b.bezel(g["Gem Size"])
    b.section = "Articulated pitch"
    # Neighboring tangent lines meet halfway around a joint. Place the eye
    # centers half a major radius back from their intersection on either side.
    wire = g["Wire Diameter"]
    stand = b.add(b.mul(3.4,wire),.16)
    radius = b.add(b.mul(.5,g["Wrist Diameter"]),stand)
    z = b.add(floor,b.fmath("MINIMUM",stand,b.mul(-.56,floor)))
    outer = b.rim(metal,z,"X")
    reach = b.sub(outer,b.mul(.33,wire))

    def estimate(factor):
        tangent = b.add(reach,b.mul(factor,wire))
        return b.div(pi,b.fmath("ARCTANGENT",b.div(tangent,radius)))

    lo = b.fmath("CEIL",estimate(5.0))
    hi = b.fmath("FLOOR",estimate(3.65))
    target = b.switch(b.fmath("GREATER_THAN",g["Count"],0),b.fmath("ROUND",estimate(4.25)),g["Count"])
    n = b.fmath("MAXIMUM",lo,b.fmath("MINIMUM",hi,target))
    half_pitch = b.mul(radius,b.fmath("TANGENT",b.div(pi,n)))
    major = b.div(b.sub(half_pitch,reach),1.5)
    dx = b.add(major,reach)
    b.section = "Interlocking eyes"
    loop = b.loop(major,wire)
    right = b.move(loop,(dx,0,z))
    left = b.move(loop,(b.mul(dx,-1.),0,z),(pi/2,0,0))
    link = b.paint(b.union(metal,right,left))

    b.section = "Tangent-local links around Z"
    circle = b.make("GeometryNodeMeshCircle", {"Vertices":n,"Radius":b.sub(radius,z)})[0]
    pos = b.node("GeometryNodeInputPosition").outputs[0]
    rot = b.make("FunctionNodeAxesToRotation", {"Primary Axis":pos,"Secondary Axis":(0,0,1)},
                 primary_axis="Z",secondary_axis="Y")[0]
    copies = b.make("GeometryNodeInstanceOnPoints",
                    {"Points":circle,"Instance":b.join(link,gems),"Rotation":rot})[0]
    result = b.make("GeometryNodeRealizeInstances", {0:copies,"Realize All":False,"Depth":1})[0]
    b.ng.interface.items_tree["Count"].description = "Zero: automatic. Manual counts are bounded by eye clearance."
    b.ng.interface.items_tree["Wrist Diameter"].description = "Nominal wrist cylinder, with extra space for moving links."
    if "Link Count" not in b.ng.interface.items_tree:
        b.ng.interface.new_socket(name="Link Count", in_out="OUTPUT", socket_type="NodeSocketInt")
    group = b.finish(result)
    b.link(n,next(nd for nd in group.nodes if nd.type=='GROUP_OUTPUT').inputs["Link Count"])
    return group


def build_groups():
    if "My_Setting" not in bpy.data.node_groups:
        raise RuntimeError("Load the My_Setting master first")
    return [build_earring(),build_pendant(),build_bracelet(),build_clasp()]


if __name__ == "__main__":
    build_groups()
