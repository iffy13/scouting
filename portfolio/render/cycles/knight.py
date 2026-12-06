"""Ray traced hero render of the armoured knight sculpt (your model) in a dark museum-style set. python knight.py [draft|final]
MODEL=/path/to/knight.glb  (from the iffy-portfolio repo, site/assets/models)"""
import math
import os

import bpy

import common as C

MODEL = os.environ.get("MODEL", "/tmp/claude-0/-home-user-scouting/69baf1e0-3a67-5afe-a82f-d20d6f1361dc/scratchpad/glb/models/knight.glb")
s = C.reset()
C.world((0.05, 0.055, 0.07), (0.015, 0.015, 0.02), 0.6)
s.view_settings.exposure = -1.5
bpy.ops.import_scene.gltf(filepath=MODEL)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
# join and scale to 5 units tall, feet on z = 0
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
k = bpy.context.view_layer.objects.active
k.parent = None
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
dims = k.dimensions
sc = 5.0 / dims.z
k.scale = (sc, sc, sc)
bpy.ops.object.transform_apply(scale=True)
bb = [k.matrix_world @ v.co for v in k.data.vertices]
k.location.z = -min(v.z for v in bb)
cx = sum(v.x for v in bb) / len(bb)
cy = sum(v.y for v in bb) / len(bb)
k.location.x, k.location.y = -cx, -cy
k.rotation_euler.z = math.radians(-28)
bpy.ops.object.shade_smooth()
steel = C.mat("steel", (0.42, 0.44, 0.47), 0.42, 1.0)
k.data.materials.clear()
k.data.materials.append(steel)

# plinth and floor
stone = C.mat("stone", (0.10, 0.10, 0.11), 0.4, 0.0, **{"Coat Weight": 0.3})
C.lathe("plinth", [(0.0, -0.5), (2.6, -0.5), (2.65, -0.45), (2.65, -0.08), (2.5, -0.02), (0.0, -0.02)], 128, stone)
floor = C.mat("floor", (0.012, 0.012, 0.015), 0.92, 0.0)
C.cyc(80, 16, 5.0, "cyc", floor, z=-0.5)

C.area("key", (-6, -7, 8), (0, 0, 2.6), 4, 3600, (1.0, 0.9, 0.78), sy=6)
C.area("rimR", (7, 4, 5), (0, 0, 2.8), 1.2, 6500, (0.6, 0.78, 1.0), sy=9)
C.area("rimL", (-7, 3, 5), (0, 0, 2.8), 1.2, 3800, (1.0, 0.62, 0.35), sy=9)
C.area("top", (0, -1, 11), (0, 0, 2.5), 3, 900, (1, 1, 1), sy=3)
C.camera((3.8, -17.5, 3.0), (0, 0, 2.45), lens=56, fstop=7)
C.render("knight")
