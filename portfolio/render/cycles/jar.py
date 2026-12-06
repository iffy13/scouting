"""Ray traced lifestyle render of a soy candle in a ceramic jar (invented brand 'Cedar & Sage'). python jar.py [draft|final]"""
import math
import os

import bpy
import bmesh
from PIL import Image, ImageDraw, ImageFont

import common as C

s = C.reset()
C.world((0.86, 0.88, 0.9), (0.55, 0.52, 0.5), 0.5)
s.view_settings.exposure = -0.9
os.makedirs(C.OUT, exist_ok=True)


def label_png(path):
    W, H = 1400, 420
    im = Image.new("RGB", (W, H), (236, 226, 206))
    d = ImageDraw.Draw(im)
    fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 92)
    fs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 40)
    fi = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 34)
    cx = W // 2
    d.text((cx, 110), "CEDAR & SAGE", font=fb, fill=(44, 58, 44), anchor="mm")
    d.line((cx - 220, 185, cx + 220, 185), fill=(120, 140, 110), width=3)
    d.text((cx, 245), "hand poured soy candle", font=fs, fill=(70, 84, 62), anchor="mm")
    d.text((cx, 330), "SMOKY CEDAR  |  GARDEN SAGE", font=fi, fill=(90, 104, 82), anchor="mm")
    im.save(path)


lab = os.path.join(C.OUT, "cedar_label.png")
label_png(lab)

ceramic = C.mat("ceramic", (0.34, 0.45, 0.34), 0.28, 0.0, **{"Coat Weight": 0.6, "Coat Roughness": 0.08})


def wood_mat(name, tint=(0.52, 0.33, 0.17)):
    m = C.mat(name, tint, 0.5)
    n, l = m.node_tree.nodes, m.node_tree.links
    coord = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 22.0, 1.0)
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.6
    noise.inputs["Detail"].default_value = 9.0
    noise.inputs["Roughness"].default_value = 0.62
    noise.inputs["Distortion"].default_value = 0.35
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.38
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[0].color = (tint[0] * 0.6, tint[1] * 0.55, tint[2] * 0.55, 1)
    ramp.color_ramp.elements[1].color = (min(1, tint[0] * 1.15), min(1, tint[1] * 1.15), min(1, tint[2] * 1.12), 1)
    l.new(coord.outputs["Object"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], noise.inputs["Vector"])
    l.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    b = n["Principled BSDF"]
    l.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.1
    bump.inputs["Distance"].default_value = 0.02
    l.new(noise.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def jar_at(x, y, with_lid, rot=0):
    prof = [(0.0, 0.0), (1.05, 0.0)] + C.rounded(1.3, 0.0, 0.25, 8)[1:] + [(1.3, 1.55), (1.27, 1.62), (1.22, 1.66), (1.12, 1.66), (1.12, 1.55)]
    j = C.lathe("jar", prof, 128, ceramic, solidify=0.0, loc=(x, y, 0))
    # label
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    N, R, z0, z1, span = 40, 1.312, 0.35, 1.2, math.radians(130)
    cols = []
    for i in range(N + 1):
        th = -span / 2 + span * i / N
        cols.append((bm.verts.new((R * math.sin(th), -R * math.cos(th), z0)), bm.verts.new((R * math.sin(th), -R * math.cos(th), z1))))
    for i in range(N):
        f = bm.faces.new((cols[i][0], cols[i + 1][0], cols[i + 1][1], cols[i][1]))
        for lp, (u, v) in zip(f.loops, [(i / N, 0), ((i + 1) / N, 0), ((i + 1) / N, 1), (i / N, 1)]):
            lp[uv].uv = (u, v)
    me = bpy.data.meshes.new("label")
    bm.to_mesh(me)
    bm.free()
    lo = bpy.data.objects.new("label", me)
    bpy.context.scene.collection.objects.link(lo)
    for p in me.polygons:
        p.use_smooth = True
    lm = C.mat("label", (1, 1, 1), 0.6)
    tex = lm.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(lab)
    lm.node_tree.links.new(tex.outputs["Color"], lm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    lo.data.materials.append(lm)
    lo.location = (x, y, 0)
    for o in (j, lo):
        o.rotation_euler.z = rot
    wax = C.mat("wax", (0.93, 0.88, 0.76), 0.45, 0.0, **{"Subsurface Weight": 0.5, "Subsurface Radius": (1.0, 0.7, 0.4)})
    if with_lid:
        lid = C.lathe("lid", [(0.0, 1.68), (1.3, 1.68), (1.33, 1.72), (1.33, 2.0), (1.28, 2.05), (0.0, 2.05)], 96, wood_mat("lidwood"), loc=(x, y, 0))
        lid.rotation_euler.z = rot
    else:
        C.lathe("wax", [(0.0, 1.0), (1.1, 1.0), (1.1, 1.02), (0.0, 1.02)], 64, wax, loc=(x, y, 0))
        C.lathe("wick", [(0.0, 1.0), (0.03, 1.0), (0.03, 1.32), (0.0, 1.32)], 12, C.mat("wick", (0.08, 0.07, 0.06), 0.8), loc=(x, y, 0))
    return j


jar_at(0.9, -0.2, True, 0.25)
jar_at(-2.6, 1.6, False, -0.4)
# the loose lid lying on the board in front of the open jar
lid = C.lathe("lid2", [(0.0, 0.0), (1.3, 0.0), (1.33, 0.04), (1.33, 0.32), (1.28, 0.37), (0.0, 0.37)], 96, wood_mat("lidwood2", (0.5, 0.31, 0.16)))
lid.location = (-1.4, -1.9, 0.0)
lid.rotation_euler.z = 0.3

# set: a wooden board on a pale wall
back = C.mat("wall", (0.78, 0.75, 0.70), 0.9)
C.cyc(60, 14, 3.0, "cyc", back, z=-0.05)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.6, -0.1))
board = bpy.context.object
board.scale = (11.0, 6.4, 0.18)
bpy.ops.object.modifier_add(type="BEVEL")
board.modifiers["Bevel"].width = 0.03
board.data.materials.append(wood_mat("board", (0.45, 0.3, 0.18)))

C.area("key", (-8, -9, 8), (0, 0.5, 1), 7, 6500, (1.0, 0.95, 0.86), sy=6)
C.area("rim", (7, 6, 5), (0, 0.5, 1), 1.5, 4800, (1.0, 0.82, 0.62), sy=8)
C.area("fill", (6, -9, 3), (0, 0.5, 1), 6, 1500, (0.9, 0.95, 1.0), sy=6)
C.camera((2.6, -13.5, 5.0), (-0.3, 0.2, 0.7), lens=60, fstop=6.3)
C.render("jar")
