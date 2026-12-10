"""Face-led thumbnail scenes: a big expressive character, one glowing thing, saturated colour, dark enough background for contrast.
   /tmp/bpyenv/bin/python scenes_face.py draft <scene> [fast]"""
import math, os, random, sys
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cine
from cine import *  # noqa
from rbxchar import make, make_mc, sword, _box, _pivot  # noqa
from common import mat, area  # noqa


def bokeh(n=70, seed=3, colors=((1.0, 0.75, 0.2), (1.0, 0.3, 0.7), (0.3, 0.8, 1.0)), box=(-14, 14, 14, 30, 0, 14), size=(0.12, 0.4), strength=6.0):
    rng = random.Random(seed)
    for i in range(n):
        c = rng.choice(colors)
        m = mat("bk%d" % i, c, 0.3, 0.0, Emission_Color=c, Emission_Strength=strength * rng.uniform(0.5, 1.2))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rng.uniform(*size), location=(rng.uniform(box[0], box[1]), rng.uniform(box[2], box[3]), rng.uniform(box[4], box[5])), segments=16, ring_count=8)
        bpy.context.object.data.materials.append(m)


def scene_rare():
    s = stage(sky=((0.03, 0.0, 0.07), 0.6))
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 40, -0.01))
    bpy.context.object.data.materials.append(mat("floor", (0.03, 0.02, 0.06), 0.18, 0.0))
    hero = make("hero", loc=(0, 0, 0), skin=(0.98, 0.78, 0.58), shirt=(0.95, 0.12, 0.2), pants=(0.1, 0.12, 0.3), hair="spiky", hair_color=(0.12, 0.07, 0.03), face="shock", yaw=float(os.environ.get("YAW", "22")),
                head_rot=(-4, 0, 6), arm_l=(10, 0, 8), arm_r=(10, 0, -8))
    hero.scale = (1.0, 1.0, 1.0)
    sword("blade", loc=(4.1, -0.5, 0.2), rot=(0, 0, float(os.environ.get("SWR", "-16"))), color=(0.35, 0.95, 1.0), scale=1.15, gem=(1.0, 0.15, 0.6))
    point((4.0, -1.8, 4.2), float(os.environ.get("SWP", "900")), (0.35, 0.9, 1.0), 1.2)
    area("key", (-5, -8, 7), (0.5, 0, 4.4), 3.0, 2400, (1.0, 0.85, 0.7), sy=3)
    area("rimL", (-7, 5, 6), (0, 0, 4.2), 1.2, 4200, (1.0, 0.25, 0.7), sy=6)
    area("rimR", (7, 4, 6), (3, 0, 4.2), 1.2, 4200, (0.3, 0.85, 1.0), sy=6)
    bokeh(60, box=(-16, 16, 12, 34, 0.5, 15))
    cx, cy, cz = float(os.environ.get("CX", "1.4")), float(os.environ.get("CY", "-11.5")), float(os.environ.get("CZ", "4.3"))
    cam((cx, cy, cz), (float(os.environ.get("AX", "1.9")), 0, float(os.environ.get("AZ", "3.9"))), lens=float(os.environ.get("LENS", "62")), fstop=2.4 if not FAST else None, focus=math.dist((cx, cy, cz), (0, 0, 4.3)))
    return save("f_rare", far=60.0)


SCENES = {"rare": scene_rare}
if __name__ == "__main__":
    print(SCENES[sys.argv[2]]())
