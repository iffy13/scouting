"""Renders the character layer of each thumbnail (transparent PNG) with Cycles.

   /tmp/bpyenv/bin/python subjects.py draft <scene> [fast]

Each scene builds its characters and lights, frames the camera exactly as the finished 1280x720 thumbnail will be framed, and writes
out/<scene>_subject.png. compose.js then adds the background, outline, words and graphics.
"""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "cycles"))
from rbxchar import make, make_mc, sword  # noqa: E402
import common  # noqa: E402
from common import reset, area, camera  # noqa: E402

FAST = "fast" in sys.argv


def setup(world_color=(0.25, 0.28, 0.4), strength=0.9, w=1920, h=1080, samples=72):
    s = reset()
    s.render.resolution_x, s.render.resolution_y = (960, 540) if FAST else (w, h)
    s.cycles.samples = 20 if FAST else samples
    s.render.film_transparent = True
    s.render.image_settings.color_mode = "RGBA"
    s.render.image_settings.color_depth = "8"
    wd = bpy.data.worlds.new("w"); s.world = wd; wd.use_nodes = True
    wd.node_tree.nodes["Background"].inputs[0].default_value = (*world_color, 1)
    wd.node_tree.nodes["Background"].inputs[1].default_value = strength
    return s


def finish(name, cam_loc, cam_target, lens=50):
    camera(cam_loc, cam_target, lens=lens)
    common.OUT = os.path.join(HERE, "out")
    common.MODE = "subject"
    p = common.render(name)
    final = os.path.join(HERE, "out", f"{name}_subject.png")
    if os.path.abspath(p) != os.path.abspath(final):
        os.replace(p, final)
    return final


def scene_vs():
    setup((0.3, 0.3, 0.5), 0.8)
    # NOOB (left, blue, plaid-less, shocked-angry) vs PRO (right, red, crown, smug)
    make("noob", loc=(-3.7, 0, 0), yaw=28, lean=-3, skin=(0.96, 0.8, 0.62), shirt=(0.15, 0.45, 0.95), pants=(0.12, 0.14, 0.3), hair="cap", hair_color=(0.35, 0.2, 0.08),
         face="angry", arm_r=(-95, 0, 30), arm_l=(-55, 0, -25), leg_l=(-10, 0, -8), leg_r=(12, 0, 8), gfx="bolt", gfx_color=(1, 0.9, 0.3), head_rot=(0, 0, 4))
    make("pro", loc=(3.7, 0, 0), yaw=-28, lean=-3, skin=(0.62, 0.42, 0.3), shirt=(0.95, 0.1, 0.18), pants=(0.1, 0.1, 0.14), hair="swoop", hair_color=(0.05, 0.05, 0.06),
         face="smug", arm_r=(-60, 0, -25), arm_l=(-95, 0, -30), leg_l=(12, 0, -8), leg_r=(-10, 0, 8), gfx="crown", gfx_color=(1, 0.8, 0.2), hat="crown", hat_color=(1.0, 0.78, 0.15), head_rot=(0, 0, -4))
    area("key", (-3, -16, 14), (0, 0, 4), 14, 9000, (1, 0.97, 0.92))
    area("rimL", (-14, 6, 9), (-3, 0, 4), 7, 5000, (0.35, 0.65, 1.0))
    area("rimR", (14, 6, 9), (3, 0, 4), 7, 5000, (1.0, 0.35, 0.4))
    area("fill", (0, -12, 2), (0, 0, 3), 14, 1500, (1, 1, 1))
    return finish("vs", (0, -23, 4.2), (0, 0, 4.1), lens=46)


def lights(key=(1, 0.97, 0.92), rim1=(0.35, 0.65, 1.0), rim2=(1.0, 0.35, 0.4), target=(0, 0, 4)):
    area("key", (-3, -16, 14), target, 14, 9000, key)
    area("rimL", (-14, 6, 9), target, 7, 5000, rim1)
    area("rimR", (14, 6, 9), target, 7, 5000, rim2)
    area("fill", (0, -12, 2), target, 14, 1500, (1, 1, 1))


def scene_loot():
    setup((0.35, 0.25, 0.5), 0.8)
    make("kid", loc=(-3.6, 0, 0), yaw=18, lean=-4, skin=(0.9, 0.68, 0.5), shirt=(0.2, 0.75, 0.55), pants=(0.12, 0.14, 0.3), hair="spiky", hair_color=(0.12, 0.08, 0.05), face="shock",
         arm_r=(-150, 0, 25), arm_l=(-135, 0, -25), leg_l=(-6, 0, -8), leg_r=(8, 0, 8), gfx="star", gfx_color=(1, 0.9, 0.2), head_rot=(0, 0, -5))
    sword("hero", loc=(5.0, 1.0, 2.7), rot=(0, -16, -9), color=(0.12, 0.72, 1.0), scale=0.82, gem=(1.0, 0.2, 0.6))
    lights(rim1=(1.0, 0.4, 0.9), rim2=(0.4, 0.8, 1.0))
    return finish("loot", (0, -19.5, 4.2), (0.4, 0, 5.2), lens=46)


def scene_escape():
    setup((0.45, 0.2, 0.12), 0.9)
    make("runner", loc=(2.3, 0, 0), yaw=-22, lean=-12, skin=(0.62, 0.42, 0.3), shirt=(0.15, 0.2, 0.9), pants=(0.1, 0.1, 0.12), hair="cap", hair_color=(0.05, 0.05, 0.06), face="scared",
         arm_l=(-140, 0, -30), arm_r=(50, 0, 25), leg_l=(-50, 0, -6), leg_r=(40, 0, 6), gfx="bolt", gfx_color=(1, 0.9, 0.2), head_rot=(-6, 0, 6))
    lights(rim1=(1.0, 0.55, 0.2), rim2=(1.0, 0.3, 0.1))
    return finish("escape", (0, -18, 3.6), (0, 0, 4.0), lens=46)


def scene_hacker():
    setup((0.12, 0.3, 0.2), 0.7)
    make("hacker", loc=(-3.8, 0, 0), yaw=26, lean=-2, skin=(0.8, 0.6, 0.45), shirt=(0.05, 0.05, 0.07), pants=(0.04, 0.04, 0.06), hair=None, hood=(0.04, 0.04, 0.06), face="angry",
         face_white=(120, 255, 150, 255), face_ink=(0, 40, 14, 255), arm_r=(-95, 0, 28), arm_l=(-75, 0, -20), leg_l=(-8, 0, -8), leg_r=(8, 0, 8), gfx="skull", gfx_color=(0.2, 1.0, 0.4), head_rot=(4, 0, 4))
    make("pro", loc=(3.8, 0, 0), yaw=-26, lean=-2, skin=(0.96, 0.78, 0.6), shirt=(0.95, 0.75, 0.15), pants=(0.12, 0.12, 0.3), hair="swoop", hair_color=(0.35, 0.2, 0.08), face="smug",
         arm_r=(-72, 0, 38), arm_l=(10, 0, 15), leg_l=(10, 0, -8), leg_r=(-8, 0, 8), gfx="crown", gfx_color=(0.5, 0.2, 0.1), hat="crown", hat_color=(1.0, 0.78, 0.15), prop="sword", prop_color=(0.4, 0.9, 1.0), head_rot=(0, 0, -4))
    area("key", (3, -16, 14), (0, 0, 4), 14, 8000, (1, 0.97, 0.9))
    area("rimL", (-14, 6, 9), (-3, 0, 4), 7, 7000, (0.2, 1.0, 0.45))
    area("rimR", (14, 6, 9), (3, 0, 4), 7, 5000, (1.0, 0.75, 0.3))
    area("fill", (0, -12, 2), (0, 0, 3), 14, 1200, (1, 1, 1))
    return finish("hacker", (0, -21.5, 4.2), (0, 0, 4.4), lens=46)


def scene_mc_hearts():
    setup((0.3, 0.12, 0.1), 0.8)
    make_mc("steve", loc=(-3.2, 0, 0), yaw=22, lean=-4, skin=(0.78, 0.55, 0.4), shirt=(0.55, 0.12, 0.14), pants=(0.12, 0.12, 0.3), hair=(0.2, 0.1, 0.05), face="scared",
           arm_l=(-130, 0, -25), arm_r=(-120, 0, 25), leg_l=(-12, 0, -6), leg_r=(14, 0, 6), head_rot=(-5, 0, 5))
    for i, (x, y, sc) in enumerate([(4.2, 2.5, 1.18), (7.8, 5.5, 1.0)]):
        make_mc(f"mob{i}", loc=(x, y, 0), yaw=-24, skin=(0.2, 0.55, 0.2), shirt=(0.14, 0.4, 0.15), pants=(0.1, 0.3, 0.12), hair=(0.1, 0.25, 0.1), face="angry",
                arm_l=(-90, 0, 0), arm_r=(-90, 0, 0), eye=(255, 40, 40), pupil=(120, 0, 0), leg_l=(6, 0, 0), leg_r=(-6, 0, 0))
        bpy.data.objects[f"mob{i}_root"].scale = (sc, sc, sc)
    lights(rim1=(1.0, 0.3, 0.2), rim2=(1.0, 0.25, 0.2))
    return finish("mc_hearts", (0, -23, 4.4), (1.5, 0, 4.3), lens=46)


def scene_mc_armor():
    setup((0.2, 0.15, 0.4), 0.8)
    make_mc("hero", loc=(-0.5, 0, 0), yaw=-14, lean=-2, skin=(0.78, 0.55, 0.4), shirt=(0.3, 0.3, 0.5), pants=(0.2, 0.2, 0.3), hair=(0.15, 0.08, 0.05), face="smile", armor="glow", armor_color=(0.15, 0.85, 0.85),
            arm_l=(-30, 0, -30), arm_r=(-160, 0, 12), leg_l=(-8, 0, -10), leg_r=(10, 0, 10), head_rot=(-4, 0, -4))
    lights(rim1=(0.6, 0.4, 1.0), rim2=(0.3, 0.9, 1.0))
    return finish("mc_armor", (0, -19, 3.9), (1.2, 0, 4.6), lens=46)


SCENES = {"vs": scene_vs, "loot": scene_loot, "escape": scene_escape, "hacker": scene_hacker, "mc_hearts": scene_mc_hearts, "mc_armor": scene_mc_armor}

if __name__ == "__main__":
    name = sys.argv[2]
    print(SCENES[name]())
