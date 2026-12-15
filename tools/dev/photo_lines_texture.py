"""
Портрет для лазерной гравировки поверх металла: от чёрно-белой картинки остаются только тёмные
линии, белое становится прозрачным — сквозь него виден сам металл изделия. Золото под портретом
то же, что у подвески, в любом виде Blender и в iJewel: цвет подбирать не нужно.

Почему не перекраска белого в золотой: материал портрета уходит в iJewel обычным неметаллом,
и золотистая картинка под светом выглядит кремовой, а не металлом.

Исходная картинка не трогается: создаётся упакованная копия `<имя>_lines` (цвет чёрный,
альфа = альфа исходника x темнота пикселя), и узел Image Texture материала переключается на неё.
Темнота считается в линейном цвете — полутона ложатся на металл так же, как при умножении.
Материал должен пропускать альфу (Image Texture Alpha -> Principled Alpha).

Вернуть как было: в узле Image Texture выбрать исходную картинку.
Повторный запуск пересчитывает копию от исходной.

    lines("Empty.002")
"""

import bpy
import numpy as np

SUFFIX = "_lines"
SOURCE_PROP = "lines_source"   # имя исходной картинки, хранится на копии


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))


def image_node(obj):
    for slot in obj.material_slots:
        mat = slot.material
        if mat is None or mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.bl_idname == "ShaderNodeTexImage" and node.image is not None:
                return node
    raise RuntimeError(f"{obj.name}: no Image Texture node with an image")


def lines(obj_name):
    obj = bpy.data.objects[obj_name]
    node = image_node(obj)
    # повторный запуск: узел уже смотрит на копию — берём её исходник
    src = bpy.data.images.get(node.image.get(SOURCE_PROP, "")) or node.image

    w, h = src.size
    px = np.empty(w * h * 4, dtype=np.float32)
    src.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    # пиксели 8-битной картинки лежат в sRGB
    px[:, 3] *= 1.0 - srgb_to_linear(px[:, :3].mean(axis=1))
    px[:, :3] = 0.0

    name = src.name.rsplit(".", 1)[0] + SUFFIX
    dst = bpy.data.images.get(name)
    if dst is None or tuple(dst.size) != (w, h):
        if dst is not None:
            bpy.data.images.remove(dst)
        dst = bpy.data.images.new(name, w, h, alpha=True)
    dst.alpha_mode = "STRAIGHT"
    dst.colorspace_settings.name = src.colorspace_settings.name
    dst[SOURCE_PROP] = src.name
    dst.pixels.foreach_set(px.ravel())
    dst.update()
    dst.pack()   # копия живёт внутри .blend, файла на диске нет

    node.image = dst
    print(f"lines: {obj.name}: {src.name} -> {dst.name}")
    return dst
