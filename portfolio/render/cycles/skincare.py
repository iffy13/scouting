"""A skincare line (pump bottle, tube and cream jar) in soft sage and frosted glass, for the 'whole product range' shot. python skincare.py [draft|final]"""
import math
import os

import bpy
from PIL import Image, ImageDraw, ImageFont

import common as C

s = C.reset()
C.world((0.9, 0.92, 0.9), (0.58, 0.62, 0.58), 0.45)
s.view_settings.exposure = -1.8
os.makedirs(C.OUT, exist_ok=True)
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
INK = (40, 64, 46, 255)


def print_png(path, name, sub, small, size=(1300, 760)):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = size[0] // 2, size[1] // 2
    d.text((cx, cy - 120), name, font=ImageFont.truetype(SERIF_B, 150), fill=INK, anchor="mm")
    d.line((cx - 200, cy - 20, cx + 200, cy - 20), fill=(110, 150, 110, 255), width=4)
    d.text((cx, cy + 50), sub, font=ImageFont.truetype(SERIF, 56), fill=INK, anchor="mm")
    d.text((cx, cy + 150), small, font=ImageFont.truetype(SERIF, 40), fill=(80, 110, 84, 255), anchor="mm")
    im.save(path)


p1 = os.path.join(C.OUT, "sk_pump.png")
p2 = os.path.join(C.OUT, "sk_tube.png")
p3 = os.path.join(C.OUT, "sk_jar.png")
print_png(p1, "LUMEN", "hydrating lotion", "150 ml  |  5 fl oz")
print_png(p2, "LUMEN", "hand cream", "50 ml  |  1.7 fl oz", (1000, 700))
print_png(p3, "LUMEN", "night cream", "50 g  |  1.7 oz", (1300, 520))

frost = C.mat("frost", (0.62, 0.77, 0.66), 0.34, 0.0, **{"Coat Weight": 0.25, "Coat Roughness": 0.25})   # soft-touch pastel plastic
cream = C.mat("cream", (0.96, 0.94, 0.9), 0.5)
white = C.mat("white", (0.93, 0.94, 0.92), 0.22, 0.0, **{"Coat Weight": 0.4, "Coat Roughness": 0.1})
sage = C.mat("sage", (0.55, 0.68, 0.56), 0.3, 0.0, **{"Coat Weight": 0.3})

# --- pump bottle at (-2.6, 0.5)
X, Y = -2.6, 0.5
prof = [(0.0, 0.0), (0.6, 0.0)] + C.rounded(0.88, 0.0, 0.28, 8)[1:] + [(0.88, 3.2)] + [(0.88 - 0.46 * (1 - math.cos(i / 10 * math.pi / 2)), 3.2 + 0.6 * math.sin(i / 10 * math.pi / 2)) for i in range(1, 11)] + [(0.42, 3.95), (0.34, 3.95)]
C.lathe("pump_body", prof, 128, frost, solidify=0.09, loc=(X, Y, 0))
C.lathe("pump_fill", [(0.0, 0.14), (0.7, 0.14), (0.79, 0.3), (0.79, 3.0), (0.4, 3.45), (0.0, 3.5)], 96, cream, loc=(X, Y, 0))
C.wrap_label("pump_print", p1, 0.905, 0.6, 2.9, 150, (X, Y, 0), alpha=True)
C.lathe("pump_collar", [(0.0, 3.95), (0.5, 3.95), (0.5, 4.5), (0.42, 4.56), (0.0, 4.56)], 96, white, loc=(X, Y, 0))
C.lathe("pump_stem", [(0.0, 4.56), (0.16, 4.56), (0.16, 5.05), (0.0, 5.05)], 32, white, loc=(X, Y, 0))
C.lathe("pump_head", [(0.0, 5.0), (0.34, 5.0), (0.34, 5.42), (0.3, 5.5), (0.0, 5.5)], 64, white, loc=(X, Y, 0))
bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=1.0, location=(X, Y - 0.62, 5.28), rotation=(math.radians(90), 0, 0), vertices=32)
noz = bpy.context.object
noz.data.materials.append(white)
bpy.ops.object.shade_smooth()

# --- tube standing on its cap at (2.7, 0.2)
X2, Y2 = 2.7, 0.2
tube = C.lathe("tube", [(0.0, 0.7), (0.3, 0.7), (0.5, 0.82), (0.78, 1.25), (0.8, 1.5), (0.8, 4.35), (0.0, 4.35)], 96, white, loc=(X2, Y2, 0))
tube.scale = (1.0, 0.42, 1.0)
tube.rotation_euler.z = math.radians(-12)
cap = C.lathe("tube_cap", [(0.0, 0.0), (0.58, 0.0), (0.58, 0.68), (0.52, 0.72), (0.0, 0.72)], 64, sage, loc=(X2, Y2, 0))
cap.scale = (1.0, 0.72, 1.0)
cap.rotation_euler.z = math.radians(-12)
# crimped top
bpy.ops.mesh.primitive_cube_add(size=1, location=(X2, Y2, 4.5))
cr = bpy.context.object
cr.scale = (1.62, 0.1, 0.3)
cr.rotation_euler.z = math.radians(-12)
cr.data.materials.append(white)
# printed decal (flat) on the front of the tube
dec = C.wrap_label("tube_print", p2, 0.0001, 1.7, 3.9, 1, (0, 0, 0), alpha=True)
bpy.data.objects.remove(dec)
ang = math.radians(-12)
off = 0.346   # just in front of the flattened tube's face
bpy.ops.mesh.primitive_plane_add(size=1, location=(X2 + off * math.sin(ang), Y2 - off * math.cos(ang), 2.9), rotation=(math.radians(90), 0, ang))
pl = bpy.context.object
pl.scale = (1.2, 0.84, 1)
pm = C.mat("tube_print", (1, 1, 1), 0.4)
tx = pm.node_tree.nodes.new("ShaderNodeTexImage")
tx.image = bpy.data.images.load(p2)
pm.node_tree.links.new(tx.outputs["Color"], pm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
pm.node_tree.links.new(tx.outputs["Alpha"], pm.node_tree.nodes["Principled BSDF"].inputs["Alpha"])
pl.data.materials.append(pm)

# --- cream jar in front at (0.2, -2.4)
X3, Y3 = 0.2, -2.4
C.lathe("jar_body", [(0.0, 0.0), (1.0, 0.0)] + C.rounded(1.42, 0.0, 0.3, 8)[1:] + [(1.42, 1.3), (1.34, 1.36), (0.0, 1.36)], 128, frost, solidify=0.09, loc=(X3, Y3, 0))
C.lathe("jar_fill", [(0.0, 0.14), (1.25, 0.14), (1.3, 0.3), (1.3, 1.2), (0.0, 1.2)], 96, cream, loc=(X3, Y3, 0))
C.lathe("jar_lid", [(0.0, 1.38), (1.46, 1.38), (1.5, 1.44), (1.5, 1.9), (1.44, 1.96), (0.0, 1.96)], 128, sage, loc=(X3, Y3, 0))
C.wrap_label("jar_print", p3, 1.435, 0.2, 1.2, 120, (X3, Y3, 0), alpha=True)

# set: low podium and sage backdrop
back = C.mat("backdrop", (0.52, 0.64, 0.52), 0.88)
C.cyc(80, 14, 4.0, "cyc", back, z=-0.5)
pod = C.mat("podium", (0.88, 0.9, 0.86), 0.38, 0.0, **{"Coat Weight": 0.12})
C.lathe("podium", [(0.0, -0.5), (6.2, -0.5), (6.25, -0.47), (6.25, -0.06), (6.2, -0.02), (0.0, -0.02)], 160, pod, loc=(0.1, -0.3, 0))

C.area("key", (-9, -10, 9), (0, 0, 2), 9, 6500, (1.0, 0.97, 0.92), sy=7)
C.area("strip_r", (11, 3, 5), (0, 0, 2.2), 1.2, 4600, (1.0, 0.92, 0.78), sy=9)
C.area("strip_l", (-11, 2, 5), (0, 0, 2.2), 1.0, 3200, (0.85, 0.95, 1.0), sy=8)
C.area("top", (0, -1, 11), (0, 0, 2), 6, 2400, (1, 1, 1), sy=5)
C.camera((0.0, -23, 4.0), (0.1, 0, 2.2), lens=60, fstop=10)
C.render("skincare")
