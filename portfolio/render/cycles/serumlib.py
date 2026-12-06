"""The dropper serum bottle as a function, so one bottle can be built in several colourways (colourways.py) or spun (serum_turn.py)."""
import math
import os

import bpy
import bmesh
from PIL import Image, ImageDraw, ImageFont

import common as C

SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"


def label_png(path, name="LUMEN", line="VITAMIN C  SERUM", paper=(244, 236, 222), ink=(38, 30, 22), accent=(176, 138, 70), small="30 ml  |  1 fl oz"):
    W, H = 1400, 330
    im = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(im)
    cx = W // 2
    d.text((cx, 95), name, font=ImageFont.truetype(SERIF_B, 120), fill=ink, anchor="mm")
    d.line((cx - 190, 165, cx + 190, 165), fill=accent, width=3)
    d.text((cx, 215), line, font=ImageFont.truetype(SERIF, 38), fill=tuple(int(c * 0.6 + 40) for c in ink), anchor="mm")
    d.text((cx, 275), small, font=ImageFont.truetype(SERIF, 30), fill=tuple(int(c * 0.5 + 90) for c in ink), anchor="mm")
    im.save(path)


def build(x=0.0, y=0.0, absorb=(1.0, 0.72, 0.12), density=3.2, label=None, tag="s", rot=0.0, collar=(1.0, 0.72, 0.30)):
    """label: path of a label png. Returns the list of objects."""
    objs = []
    prof = [(0.0, 0.0), (0.55, 0.0)] + C.rounded(0.95, 0.0, 0.4, 8)[1:] + [(0.95, 1.9)]
    prof += [(0.95 - 0.59 * (1 - math.cos(i / 10 * math.pi / 2)), 1.9 + 0.55 * math.sin(i / 10 * math.pi / 2)) for i in range(1, 11)]
    prof += [(0.36, 2.55), (0.36, 2.85), (0.42, 2.9), (0.42, 2.96), (0.34, 2.96)]
    loc = (x, y, 0)
    objs.append(C.lathe(f"bottle{tag}", prof, 128, C.glass(f"glass{tag}", color=(0.98, 1, 0.99), ior=1.5), solidify=0.07, loc=loc))
    objs.append(C.lathe(f"liquid{tag}", [(0.0, 0.2), (0.80, 0.2), (0.86, 0.35), (0.86, 1.72), (0.78, 1.9), (0.0, 1.95)], 128, C.glass(f"serum{tag}", color=(1, 0.9, 0.7), ior=1.36, absorb=absorb, density=density), loc=loc))
    objs.append(C.lathe(f"pip{tag}", [(0.0, 0.35), (0.06, 0.35), (0.06, 2.9), (0.0, 2.9)], 24, C.glass(f"pip{tag}", ior=1.5), loc=loc))
    gold = C.mat(f"gold{tag}", collar, 0.22, 1.0)
    objs.append(C.lathe(f"collar{tag}", [(0.0, 2.9), (0.52, 2.9), (0.52, 2.93), (0.50, 3.45), (0.46, 3.5), (0.0, 3.5)], 96, gold, loc=loc))
    for i in range(3):
        objs.append(C.lathe(f"ring{tag}{i}", [(0.0, 3.0 + i * 0.12), (0.535, 3.0 + i * 0.12), (0.535, 3.04 + i * 0.12), (0.0, 3.04 + i * 0.12)], 96, gold, loc=loc))
    rubber = C.mat(f"rubber{tag}", (0.015, 0.015, 0.017), 0.38, 0.0, **{"Coat Weight": 0.25, "Coat Roughness": 0.3})
    bulb = [(0.0, 3.5), (0.40, 3.5), (0.42, 3.62), (0.42, 3.95)] + [(0.42 * math.cos(t * math.pi / 2), 3.95 + 0.38 * math.sin(t * math.pi / 2)) for t in [i / 14 for i in range(1, 15)]]
    objs.append(C.lathe(f"bulb{tag}", bulb, 96, rubber, loc=loc))
    if label:
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        N, R, z0, z1, span = 40, 0.962, 0.55, 1.62, math.radians(200)
        cols = []
        for i in range(N + 1):
            th = -span / 2 + span * i / N
            cols.append((bm.verts.new((R * math.sin(th), -R * math.cos(th), z0)), bm.verts.new((R * math.sin(th), -R * math.cos(th), z1))))
        for i in range(N):
            f = bm.faces.new((cols[i][0], cols[i + 1][0], cols[i + 1][1], cols[i][1]))
            for lp, (u, v) in zip(f.loops, [(i / N, 0), ((i + 1) / N, 0), ((i + 1) / N, 1), (i / N, 1)]):
                lp[uv].uv = (u, v)
        me = bpy.data.meshes.new(f"label{tag}")
        bm.to_mesh(me)
        bm.free()
        lo = bpy.data.objects.new(f"label{tag}", me)
        bpy.context.scene.collection.objects.link(lo)
        for p in me.polygons:
            p.use_smooth = True
        lm = C.mat(f"label{tag}", (1, 1, 1), 0.55, 0.0)
        tex = lm.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(label)
        lm.node_tree.links.new(tex.outputs["Color"], lm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
        lo.data.materials.append(lm)
        lo.location = loc
        objs.append(lo)
    if rot:
        for o in objs:
            # spin about the bottle's own axis: rotate around world Z through (x, y)
            o.rotation_euler.z = rot
    return objs
