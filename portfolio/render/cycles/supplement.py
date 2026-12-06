"""A supplement tub (matte black, orange lid) with a powder spill and scoop on a dark glossy set: the DTC fitness product shot. python supplement.py [draft|final]"""
import math
import os

import bpy
from PIL import Image, ImageDraw, ImageFont

import common as C

s = C.reset()
C.world((0.05, 0.05, 0.06), (0.02, 0.02, 0.025), 0.5)
s.view_settings.exposure = -1.5
os.makedirs(C.OUT, exist_ok=True)
F = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FD = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"

W, H = 1500, 900
im = Image.new("RGB", (W, H), (14, 14, 16))
d = ImageDraw.Draw(im)
d.rectangle((0, 0, W, 70), fill=(255, 98, 20))
d.rectangle((0, H - 70, W, H), fill=(255, 98, 20))
cx = W // 2
d.text((cx, 270), "VOLT", font=ImageFont.truetype(FD, 330), fill=(245, 245, 245), anchor="mm")
d.text((cx, 480), "WHEY ISOLATE", font=ImageFont.truetype(F, 96), fill=(255, 98, 20), anchor="mm")
d.text((cx, 600), "DOUBLE CHOCOLATE", font=ImageFont.truetype(F, 70), fill=(230, 230, 230), anchor="mm")
d.text((cx, 710), "25 g PROTEIN  |  5.5 g BCAA  |  0 g SUGAR", font=ImageFont.truetype(F, 44), fill=(170, 170, 175), anchor="mm")
d.text((cx, H - 36), "NET WT 2 LB (907 g)", font=ImageFont.truetype(F, 40), fill=(14, 14, 16), anchor="mm")
lab = os.path.join(C.OUT, "volt_label.png")
im.save(lab)

black = C.mat("tub", (0.03, 0.03, 0.035), 0.42, 0.0, **{"Coat Weight": 0.15, "Coat Roughness": 0.2})
orange = C.mat("lid", (1.0, 0.28, 0.03), 0.3, 0.0, **{"Coat Weight": 0.3, "Coat Roughness": 0.12})
TX, TY = -1.4, 0.4
C.lathe("tub", [(0.0, 0.0), (1.3, 0.0)] + C.rounded(1.68, 0.0, 0.25, 6)[1:] + [(1.68, 3.15), (1.62, 3.4), (1.5, 3.46), (0.0, 3.46)], 128, black, loc=(TX, TY, 0))
C.wrap_label("tub_print", lab, 1.688, 0.5, 3.0, 200, (TX, TY, 0), rough=0.4)
lid_prof = [(0.0, 3.46), (1.74, 3.46), (1.78, 3.52), (1.78, 4.15), (1.7, 4.22), (0.0, 4.22)]
C.lathe("lid", lid_prof, 128, orange, loc=(TX, TY, 0))
for i in range(14):   # grip ribs round the lid
    a = i * math.tau / 14
    bpy.ops.mesh.primitive_cube_add(size=1, location=(TX + 1.79 * math.cos(a), TY + 1.79 * math.sin(a), 3.84), rotation=(0, 0, a))
    r = bpy.context.object
    r.scale = (0.05, 0.13, 0.5)
    r.data.materials.append(orange)

# powder spill with a bumpy surface
bpy.ops.mesh.primitive_uv_sphere_add(radius=1.35, location=(2.0, -0.9, 0.02), segments=96, ring_count=48)
pw = bpy.context.object
pw.scale = (1.0, 0.82, 0.42)
bpy.ops.object.shade_smooth()
tex = bpy.data.textures.new("pnoise", "CLOUDS")
tex.noise_scale = 0.35
dm = pw.modifiers.new("disp", "DISPLACE")
dm.texture = tex
dm.strength = 0.3
sub = pw.modifiers.new("sub", "SUBSURF")
sub.levels = 1
pw.data.materials.append(C.mat("powder", (0.30, 0.16, 0.08), 0.95, 0.0, **{"Subsurface Weight": 0.15}))
# scoop resting on the powder
scoop_m = C.mat("scoop", (0.97, 0.97, 0.97), 0.3, 0.0, **{"Coat Weight": 0.4})
sc = C.lathe("scoop", [(0.0, 0.0), (0.42, 0.04), (0.6, 0.3), (0.62, 0.55), (0.55, 0.6), (0.52, 0.55), (0.52, 0.3), (0.38, 0.1), (0.0, 0.06)], 64, scoop_m, solidify=0.0)
sc.location = (2.15, -1.05, 0.5)
sc.rotation_euler = (math.radians(-14), math.radians(10), math.radians(25))
bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=1.9, location=(3.05, -1.55, 0.62), rotation=(math.radians(84), math.radians(-12), math.radians(25)), vertices=24)
hd = bpy.context.object
hd.data.materials.append(scoop_m)
bpy.ops.object.shade_smooth()

floor = C.mat("floor", (0.025, 0.025, 0.03), 0.42, 0.0)
C.cyc(80, 16, 5.0, "cyc", floor, z=0)
C.area("key", (-7, -9, 8), (0, 0, 2), 5, 5200, (1.0, 0.95, 0.88), sy=6)
C.area("rimR", (9, 5, 4), (0, 0, 2.2), 1.2, 7000, (1.0, 0.45, 0.12), sy=9)
C.area("rimL", (-9, 4, 5), (0, 0, 2.2), 1.2, 6500, (0.45, 0.7, 1.0), sy=9)
C.area("top", (0, -2, 10), (0, 0, 2), 3, 1300, (1, 1, 1), sy=3)
C.camera((1.6, -21, 4.4), (0.4, 0, 1.95), lens=60, fstop=8)
C.render("supplement")
