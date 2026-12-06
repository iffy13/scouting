"""Ray traced studio render of a dropper serum bottle (invented brand 'Lumen'). python serum.py [draft|final]"""
import math
import os

import bpy
import bmesh
from PIL import Image, ImageDraw, ImageFont

import common as C

s = C.reset()
C.world((0.9, 0.9, 0.9), (0.6, 0.58, 0.55), 0.45)


def label_png(path):
    W, H = 1400, 330
    im = Image.new("RGB", (W, H), (244, 236, 222))
    d = ImageDraw.Draw(im)
    F = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    f1 = ImageFont.truetype(F, 120)
    f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 38)
    f3 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 30)
    # the label wraps 200 degrees; the front 60 degrees is the middle third, so centre the text there
    cx = W // 2
    d.text((cx, 95), "LUMEN", font=f1, fill=(38, 30, 22), anchor="mm")
    d.line((cx - 190, 165, cx + 190, 165), fill=(176, 138, 70), width=3)
    d.text((cx, 215), "VITAMIN C  SERUM", font=f2, fill=(70, 56, 40), anchor="mm")
    d.text((cx, 275), "30 ml  |  1 fl oz", font=f3, fill=(120, 100, 76), anchor="mm")
    im.save(path)


lab = os.path.join(C.OUT, "lumen_label.png")
os.makedirs(C.OUT, exist_ok=True)
label_png(lab)

# glass bottle: base, body, shoulder, neck, lip
prof = [(0.0, 0.0), (0.55, 0.0)] + C.rounded(0.95, 0.0, 0.4, 8)[1:] + [(0.95, 1.9)]
prof += [(0.95 - 0.59 * (1 - math.cos(i / 10 * math.pi / 2)) * 1.0, 1.9 + 0.55 * math.sin(i / 10 * math.pi / 2)) for i in range(1, 11)]
prof += [(0.36, 2.55), (0.36, 2.85), (0.42, 2.9), (0.42, 2.96), (0.34, 2.96)]
glass_m = C.glass("glass", color=(0.98, 1, 0.99), ior=1.5)
bottle = C.lathe("bottle", prof, 128, glass_m, solidify=0.07)
bpy.context.view_layer.objects.active = bottle

liq_prof = [(0.0, 0.2), (0.78, 0.2)] + [(0.88, 0.45), (0.88, 1.75)] + [(0.80, 1.95), (0.6, 2.1), (0.0, 2.1)]
liquid_m = C.glass("serum", color=(1, 0.9, 0.7), ior=1.36, absorb=(1.0, 0.72, 0.12), density=3.2)
liquid = C.lathe("liquid", [(0.0, 0.2), (0.80, 0.2), (0.86, 0.35), (0.86, 1.72), (0.78, 1.9), (0.0, 1.95)], 128, liquid_m)

# pipette in the liquid
pip = C.lathe("pipette", [(0.0, 0.35), (0.06, 0.35), (0.06, 2.9), (0.0, 2.9)], 24, C.glass("pip", ior=1.5))

# collar and bulb
gold = C.mat("gold", (1.0, 0.72, 0.30), 0.22, 1.0)
collar = C.lathe("collar", [(0.0, 2.9), (0.52, 2.9), (0.52, 2.93), (0.50, 3.45), (0.46, 3.5), (0.0, 3.5)], 96, gold)
for i in range(3):
    C.lathe(f"ring{i}", [(0.0, 3.0 + i * 0.12), (0.535, 3.0 + i * 0.12), (0.535, 3.04 + i * 0.12), (0.0, 3.04 + i * 0.12)], 96, gold)
rubber = C.mat("rubber", (0.015, 0.015, 0.017), 0.38, 0.0, **{"Coat Weight": 0.25, "Coat Roughness": 0.3})
bulb = [(0.0, 3.5), (0.40, 3.5), (0.42, 3.62), (0.42, 3.95)] + [(0.42 * math.cos(t * math.pi / 2), 3.95 + 0.38 * math.sin(t * math.pi / 2)) for t in [i / 14 for i in range(1, 15)]]
C.lathe("bulb", bulb, 96, rubber)

# label: a 200 degree wrap, with UVs
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
N, R, z0, z1, span = 40, 0.962, 0.55, 1.62, math.radians(200)
cols = []
for i in range(N + 1):
    th = -span / 2 + span * i / N
    cols.append((bm.verts.new((R * math.sin(th), -R * math.cos(th), z0)), bm.verts.new((R * math.sin(th), -R * math.cos(th), z1))))
for i in range(N):
    f = bm.faces.new((cols[i][0], cols[i + 1][0], cols[i + 1][1], cols[i][1]))
    for l, (u, v) in zip(f.loops, [(i / N, 0), ((i + 1) / N, 0), ((i + 1) / N, 1), (i / N, 1)]):
        l[uv].uv = (u, v)
me = bpy.data.meshes.new("label")
bm.to_mesh(me)
bm.free()
lo = bpy.data.objects.new("label", me)
bpy.context.scene.collection.objects.link(lo)
for p in me.polygons:
    p.use_smooth = True
lm = C.mat("label", (1, 1, 1), 0.55, 0.0)
nt = lm.node_tree
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(lab)
nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
lo.data.materials.append(lm)

# set
back = C.mat("backdrop", (0.80, 0.74, 0.66), 0.85)
C.cyc(60, 14, 4.0, "cyc", back, z=-0.45)
plinth_m = C.mat("plinth", (0.93, 0.91, 0.88), 0.32, 0.0, **{"Coat Weight": 0.15})
plinth = C.lathe("plinth", [(0.0, -0.45), (2.45, -0.45), (2.5, -0.42), (2.5, -0.06), (2.46, -0.02), (0.0, -0.02)], 128, plinth_m)
plinth.location = (0, 0, 0.0)
for ob in (bottle, liquid, pip, collar):
    pass
# light
C.area("key", (-7, -8, 9), (0, 0, 1.8), 7, 5200, (1.0, 0.96, 0.9), sy=7)
C.area("strip_r", (8, 3, 5), (0, 0, 1.9), 1.2, 4200, (1.0, 0.85, 0.65), sy=8)
C.area("strip_l", (-8, 2, 5), (0, 0, 1.9), 1.0, 2600, (0.85, 0.92, 1.0), sy=7)
C.area("top", (0, -1, 10), (0, 0, 1.8), 4, 1800, (1, 1, 1), sy=4)
s.view_settings.exposure = -1.6
C.camera((1.0, -21, 3.7), (0.7, 0, 1.75), lens=78, fstop=9)
C.render("serum")
