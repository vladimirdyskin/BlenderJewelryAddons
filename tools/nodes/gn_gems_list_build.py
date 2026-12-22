"""Graded round stones on one spline, using a live diameter x count list.

The list is evaluated entirely in Geometry Nodes. Invalid entries or a row
outside the spline suppress the whole layout. Gap is measured along the arc.
SampleGem must be an unscaled stone of diameter 1 with its table facing +Z.
"""

import bpy

GROUP_NAME = "Gems List on Curve"
DEFAULT_LIST = "1.2x6, 1.6x2"


def build_group():
    gem = bpy.data.objects["SampleGem"]
    ng = bpy.data.node_groups.get(GROUP_NAME) or bpy.data.node_groups.new(GROUP_NAME, "GeometryNodeTree")
    ng.is_modifier = True
    for name, kind, default, direction, tip in (
        ("Geometry", "Geometry", None, "INPUT", "Single guide spline"),
        ("List", "String", DEFAULT_LIST, "INPUT", "Diameter x count, e.g. 1.2x6, 1.6x2. Up to 128 entries and 512 stones total"),
        ("Gap", "Float", 0.1, "INPUT", "Edge gap measured along the spline"),
        ("Offset", "Float", 0.0, "INPUT", "Shift from the spline midpoint. The entire row must fit"),
        ("Geometry", "Geometry", None, "OUTPUT", "Stone instances"),
    ):
        if any(i.item_type == "SOCKET" and i.in_out == direction and i.name == name
               for i in ng.interface.items_tree):
            continue
        s = ng.interface.new_socket(name=name, in_out=direction, socket_type="NodeSocket" + kind)
        s.description = tip
        if default is not None:
            s.default_value = default
        if name == "Gap":
            s.min_value = 0.0

    ng.nodes.clear()

    def link(value, target):
        if isinstance(value, bpy.types.NodeSocket):
            ng.links.new(value, target)
        else:
            target.default_value = value

    def node(kind, x, y, inputs=None, **settings):
        n = ng.nodes.new(kind)
        n.location = (210 * x, 230 * y)
        for k, v in settings.items():
            setattr(n, k, v)
        for key, value in (inputs or {}).items():
            link(value, n.inputs[key])
        return n

    def math(op, a, b, x, y):
        args = {0: a}
        if b is not None:
            args[1] = b
        return node("ShaderNodeMath", x, y, args, operation=op).outputs[0]

    def both(a, b, x, y):
        return node("FunctionNodeBooleanMath", x, y, {0: a, 1: b}, operation="AND").outputs[0]

    def compare(a, op, b, x, y):
        n = node("FunctionNodeCompare", x, y, data_type="INT", operation=op)
        first, second = [s for s in n.inputs if s.enabled]
        link(a, first)
        link(b, second)
        return n.outputs[0]

    def store(geo, name, value, x, y=0, dtype="FLOAT"):
        return node("GeometryNodeStoreNamedAttribute", x, y,
                    {"Geometry": geo, "Name": name, "Value": value}, data_type=dtype).outputs[0]

    def fields(x, y):
        return node("NodeGroupInput", x, y).outputs

    def split(text, sep, x, y):
        return node("FunctionNodeSplitString", x, y, {0: text, 1: sep}).outputs[0]

    def item(seq, index, x, y):
        return node("GeometryNodeListGetItem", x, y, {0: seq, 1: index}, socket_type="STRING").outputs[0]

    def length(seq, x, y):
        return node("GeometryNodeListLength", x, y, {0: seq}, data_type="STRING").outputs[0]

    # One iteration per group, not per stone. Avoid unbounded repeat/point counts.
    text = node("FunctionNodeReplaceString", 1, 0, {0: fields(0, 0)["List"], 1: "X", 2: "x"}).outputs[0]
    entries = split(text, ",", 2, 0)
    count = length(entries, 3, 0)
    bounded = compare(count, "LESS_EQUAL", 128, 4, 0)
    times = node("GeometryNodeSwitch", 5, 0, {"Switch": bounded, "True": count}, input_type="INT")
    start = node("GeometryNodeRepeatInput", 6, 0)
    end = node("GeometryNodeRepeatOutput", 18, 0)
    start.pair_with_output(end)
    end.repeat_items.new("BOOLEAN", "Valid")
    link(times.outputs[0], start.inputs["Iterations"])
    start.inputs["Valid"].default_value = True
    pair = split(item(entries, start.outputs["Iteration"], 7, -1), "x", 8, -1)

    def parse(idx, dtype, y):
        token = item(pair, idx, 9, y)
        trimmed = node("FunctionNodeTrimString", 10, y, {0: token}).outputs[0]
        number = node("FunctionNodeStringToValue", 11, y, {0: trimmed}, data_type=dtype)
        chars = node("FunctionNodeStringLength", 11, y - 1, {0: trimmed}).outputs[0]
        whole = compare(number.outputs["Length"], "EQUAL", chars, 12, y - 1)
        positive = math("GREATER_THAN", number.outputs[0], 0, 12, y)
        return number.outputs[0], both(whole, positive, 13, y)

    size, size_ok = parse(0, "FLOAT", 0)
    qty, qty_ok = parse(1, "INT", -2)
    valid = both(start.outputs["Valid"], compare(length(pair, 9, -4), "EQUAL", 2, 10, -4), 11, -4)
    previous = node("GeometryNodeAttributeDomainSize", 9, -5, {0: start.outputs["Geometry"]}, component="POINTCLOUD")
    remaining = math("SUBTRACT", 512, previous.outputs["Point Count"], 10, -5)
    valid = both(valid, compare(qty, "LESS_EQUAL", remaining, 12, -4), 13, -4)
    valid = both(valid, both(size_ok, qty_ok, 14, -1), 15, -3)
    link(valid, end.inputs["Valid"])
    safe_count = node("GeometryNodeSwitch", 15, -1, {"Switch": valid, "True": qty}, input_type="INT")
    points = node("GeometryNodePoints", 16, -1, {"Count": safe_count.outputs[0]})
    batch = store(points.outputs[0], "gem_size", size, 17, -1)
    join = node("GeometryNodeJoinGeometry", 17, 0, {0: start.outputs["Geometry"]})
    link(batch, join.inputs[0])
    link(join.outputs[0], end.inputs["Geometry"])

    # Rank by descending size, then distribute ranks 0,1,2,3,... to 0,+1,-2,+3,...
    diameter = node("GeometryNodeInputNamedAttribute", 19, -1, {"Name": "gem_size"}, data_type="FLOAT").outputs[0]
    rank = node("GeometryNodeSortElements", 21, 0, {0: end.outputs["Geometry"],
                "Sort Weight": math("MULTIPLY", diameter, -1, 20, -1)})
    index = node("GeometryNodeInputIndex", 19, -2).outputs[0]
    odd = math("MODULO", index, 2, 20, -2)
    direction = node("GeometryNodeSwitch", 21, -2, {"Switch": odd, "True": 1., "False": -1.}, input_type="FLOAT")
    row = node("GeometryNodeSortElements", 23, 0, {0: rank.outputs[0],
               "Sort Weight": math("MULTIPLY", index, direction.outputs[0], 22, -2)})
    row.label = "Largest at center"

    # Distances are fields on the sorted points. An overflowing row must not
    # pile up on the endpoints of Sample Curve.
    inputs = fields(23, -3)
    gap = math("MAXIMUM", inputs["Gap"], 0., 24, -3)
    step = math("ADD", diameter, gap, 25, -1)
    acc = node("GeometryNodeAccumulateField", 26, -1, {"Value": step}).outputs
    span = math("SUBTRACT", acc["Total"], gap, 27, -1)
    curve = inputs["Geometry"]
    arc = node("GeometryNodeCurveLength", 26, -3, {0: curve}).outputs[0]
    splines = node("GeometryNodeAttributeDomainSize", 24, -4, {0: curve}, component="CURVE")
    single = compare(splines.outputs["Spline Count"], "EQUAL", 1, 25, -4)
    valid = both(end.outputs["Valid"], single, 26, -4)
    half = math("MULTIPLY", math("SUBTRACT", arc, span, 28, -1), 0.5, 29, -1)
    offset = inputs["Offset"]
    overflow = math("LESS_THAN", half, math("ABSOLUTE", offset, None, 28, -3), 30, -3)
    hide = math("MAXIMUM", overflow, math("SUBTRACT", 1., valid, 28, -4), 31, -3)
    visible = node("GeometryNodeDeleteGeometry", 32, 0, {0: row.outputs[0], "Selection": hide}, domain="POINT")
    origin = math("ADD", half, offset, 30, -1)
    radius = math("MULTIPLY", diameter, 0.5, 29, -2)
    center = math("ADD", acc["Trailing"], radius, 30, -2)
    distance = math("ADD", origin, center, 31, -1)
    sample = node("GeometryNodeSampleCurve", 32, -1, {"Curves": curve, "Length": distance}, mode="LENGTH")
    placed = node("GeometryNodeSetPosition", 33, 0, {0: visible.outputs[0], "Position": sample.outputs["Position"]})
    geo = store(placed.outputs[0], "gem_order", index, 34)
    geo = store(geo, "gem_r", radius, 35)
    geo = store(geo, "gem_mirror", 1., 36)
    geo = store(geo, "gem_up", sample.outputs["Normal"], 37, dtype="FLOAT_VECTOR")
    geo = store(geo, "gem_along", sample.outputs["Tangent"], 38, dtype="FLOAT_VECTOR")
    axes = node("FunctionNodeAxesToRotation", 38, -2,
                {"Primary Axis": sample.outputs["Normal"], "Secondary Axis": sample.outputs["Tangent"]},
                primary_axis="Z", secondary_axis="X")
    source = node("GeometryNodeObjectInfo", 37, -2, {"Object": gem, "As Instance": True}, transform_space="ORIGINAL")
    instances = node("GeometryNodeInstanceOnPoints", 39, 0,
                     {"Points": geo, "Instance": source.outputs["Geometry"], "Rotation": axes.outputs[0],
                      "Scale": diameter})
    node("NodeGroupOutput", 40, 0, {0: instances.outputs[0]})
    output_size = node("GeometryNodeAttributeDomainSize", 40, -2,
                       {0: instances.outputs[0]}, component="INSTANCES")
    empty = compare(output_size.outputs["Instance Count"], "EQUAL", 0, 41, -2)
    supplied = node("FunctionNodeStringLength", 40, -4, {0: fields(39, -4)["List"]}).outputs[0]
    node("GeometryNodeWarning", 43, -2,
         {"Show": both(empty, supplied, 42, -2),
          "Message": "No row. Check diameter x count, one spline, length, offset and list limits."},
         warning_type="WARNING")
    for n in ng.nodes:
        if n.type == "GROUP_INPUT":
            for s in n.outputs:
                s.hide = not s.is_linked
    return ng


if __name__ == "__main__":
    build_group()
