"""One serum bottle in three colourways, side by side (the 'one model, many looks' piece buyers ask for). python colourways.py [draft|final]"""
import os

import bpy

import common as C
import serumlib as L

s = C.reset()
C.world((0.9, 0.9, 0.9), (0.6, 0.58, 0.55), 0.45)
s.view_settings.exposure = -1.6
os.makedirs(C.OUT, exist_ok=True)

ways = [
    dict(x=-3.4, name="amber", absorb=(1.0, 0.72, 0.12), density=3.2, line="VITAMIN C  SERUM", paper=(244, 236, 222), ink=(38, 30, 22), accent=(176, 138, 70)),
    dict(x=0.0, name="green", absorb=(0.62, 0.88, 0.45), density=1.7, line="CALM  CICA  SERUM", paper=(226, 238, 224), ink=(30, 52, 34), accent=(96, 140, 90)),
    dict(x=3.4, name="rose", absorb=(1.0, 0.62, 0.70), density=1.5, line="GLOW  NIACINAMIDE", paper=(246, 228, 228), ink=(78, 30, 44), accent=(190, 110, 130)),
]
for w in ways:
    p = os.path.join(C.OUT, f"lumen_label_{w['name']}.png")
    L.label_png(p, "LUMEN", w["line"], w["paper"], w["ink"], w["accent"])
    L.build(w["x"], 0.0, w["absorb"], w["density"], p, w["name"])

back = C.mat("backdrop", (0.80, 0.74, 0.66), 0.85)
C.cyc(80, 14, 4.0, "cyc", back, z=-0.45)
plinth_m = C.mat("plinth", (0.93, 0.91, 0.88), 0.32, 0.0, **{"Coat Weight": 0.15})
C.lathe("plinth", [(0.0, -0.45), (6.6, -0.45), (6.65, -0.42), (6.65, -0.06), (6.6, -0.02), (0.0, -0.02)], 160, plinth_m)

C.area("key", (-9, -9, 9), (0, 0, 1.8), 9, 6500, (1.0, 0.96, 0.9), sy=7)
C.area("strip_r", (11, 3, 5), (0, 0, 1.9), 1.2, 4600, (1.0, 0.85, 0.65), sy=9)
C.area("strip_l", (-11, 2, 5), (0, 0, 1.9), 1.0, 2800, (0.85, 0.92, 1.0), sy=8)
C.area("top", (0, -1, 11), (0, 0, 1.8), 6, 2400, (1, 1, 1), sy=5)
C.camera((0.0, -23, 3.6), (0.0, 0, 1.95), lens=62, fstop=11)
C.render("colourways")
