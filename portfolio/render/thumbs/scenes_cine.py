"""Cinematic scenes for the new Roblox and Minecraft thumbnails. /tmp/bpyenv/bin/python scenes_cine.py draft <scene> [fast]"""
import math
import os
import random
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cine  # noqa: E402
from cine import *  # noqa: E402,F401
from rbxchar import make_mc, make, _box, _pivot  # noqa: E402
from common import mat  # noqa: E402,F811


def nishita(elev=5.0, rot=0.0, air=1.0, dust=2.0, strength=1.0, sun_size=2.0, sun_intensity=1.0):
    s = bpy.context.scene
    nt = s.world.node_tree
    for n in list(nt.nodes):
        if n.type == "TEX_SKY":
            nt.nodes.remove(n)
    sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(elev); sky.sun_rotation = math.radians(rot); sky.air_density = air; sky.aerosol_density = dust
    sky.sun_size = math.radians(sun_size); sky.sun_intensity = sun_intensity
    nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value = strength


def water(level, size=400, color=(0.04, 0.2, 0.28), rough=0.04):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(size / 2 - 40, size / 2 - 40, level))
    o = bpy.context.object
    o.data.materials.append(mat("water", color, rough, 0.0, Specular_IOR_Level=1.0, Coat_Weight=0.0))
    return o


def mc_player_back(name, loc, yaw=0, torch=True):
    """A Minecraft-style player seen from behind, in dark, matte clothes, one arm raised with a torch."""
    r = make_mc(name, loc=loc, yaw=yaw + 180, skin=(0.55, 0.38, 0.28), shirt=(0.16, 0.2, 0.3), pants=(0.1, 0.1, 0.16), hair=(0.09, 0.05, 0.03), face="smile",
                arm_l=(-8, 0, -6), arm_r=(-150, 0, 4) if torch else (4, 0, 6), leg_l=(-6, 0, -3), leg_r=(7, 0, 3), head_rot=(-4, 0, 6))
    r.scale = (0.28, 0.28, 0.28)
    return r


def scene_days():
    s = stage(sky=((0.05, 0.05, 0.08), 1.0), fog=((0.95, 0.72, 0.5), float(os.environ.get("FOG", "0.0012")), 0.55))
    nishita(elev=float(os.environ.get("ELEV", "6")), rot=float(os.environ.get("ROT", "0")), air=1.0, dust=float(os.environ.get("DUST","4")), strength=float(os.environ.get("STR","0.55")), sun_size=3.0, sun_intensity=float(os.environ.get("SUNI","1.0")))
    vm = VoxelMesh("land", glow=3.0)
    W = D = 110
    rng = random.Random(7)
    hf = heightfield(W, D, seed=11, scale=0.07, amp=9, base=3,
                     ridge=lambda x, z: int(max(0, 6 - ((x - 30) ** 2 + (z - 16) ** 2) ** 0.5 * 0.35)))
    px, pz = 30, 20
    ph = hf[px][pz]
    for i in range(px - 9, px + 10):
        for j in range(pz - 11, pz + 6):
            hf[i][j] = ph if (i - px) ** 2 / 81 + (j - pz) ** 2 / 121 < 1.3 else hf[i][j]
    terrain(vm, hf, top="grass_top", tilefn=lambda x, z, h: "sand" if h <= 4 else ("snow" if h >= 14 else "grass_top"))
    for _ in range(70):
        x, z = rng.randint(4, W - 6), rng.randint(30, D - 6)
        if hf[x][z] > 5 and hf[x][z] < 13:
            tree(vm, x, hf[x][z], z, h=rng.randint(4, 6), leaf_r=2)
    # the base: a cobble house with a plank roof, lit windows and torches
    bx, bz = 52, 46
    bh = max(hf[bx + i][bz + j] for i in range(8) for j in range(6))
    for i in range(8):
        for j in range(6):
            hf_h = hf[bx + i][bz + j]
            for y in range(hf_h, bh):
                vm.box(bx + i, bz + j, y, 1, 1, 1, "cobble")
    for i in range(8):
        for j in range(6):
            for y in range(bh, bh + 4):
                edge = i in (0, 7) or j in (0, 5)
                if edge and not (j == 0 and i in (3, 4) and y < bh + 2):
                    vm.box(bx + i, bz + j, y, 1, 1, 1, "glow" if (y == bh + 2 and (i in (2, 5) or j == 3) and (i in (0, 7) or j in (0, 5))) else "cobble")
    for i in range(-1, 9):
        for j in range(-1, 7):
            vm.box(bx + i, bz + j, bh + 4, 1, 1, 1, "planks")
    for tx, tz in ((bx - 2, bz - 1), (bx + 9, bz - 1), (bx + 3, bz - 3)):
        th = hf[max(0, min(W - 1, tx))][max(0, min(D - 1, tz))]
        vm.box(tx, tz, th, 1, 1, 3, "log_side"); vm.box(tx, tz, th + 3, 1, 1, 1, "ember")
        point((tx + 0.5, tz + 0.5, th + 3.6), 900, (1.0, 0.55, 0.2), 0.4)
    point((bx + 4, bz + 3, bh + 2.2), 2200, (1.0, 0.6, 0.25), 1.0)
    # a few clouds
    for cx, cz, cy in ((20, 100, 55), (70, 105, 60), (95, 90, 50)):
        for i in range(10):
            vm.box(cx + rng.randint(-5, 5), cz + rng.randint(-2, 2), cy + rng.randint(0, 1), rng.randint(3, 6), rng.randint(2, 3), 1, "snow")
    ob = vm.build()
    water(3.4, size=600, color=(0.06, 0.22, 0.3))
    # the player, from behind, on the high ground at the left
    mc_player_back("hero", loc=(px + 0.5, pz + 0.5, ph), yaw=0, torch=False)
    point((px + 1.0, pz + 0.9, ph + 2.2), 120, (1.0, 0.6, 0.25), 0.2)       # the torch in their hand lights their shoulder
    cx, cy = px + 0.4, pz - 5.2
    cz = ph + 1.6
    cam((cx, cy, cz), (cx + float(os.environ.get('AIM','-16')), pz + 60, ph + 3.6), lens=30, fstop=2.0 if not FAST else None, focus=math.dist((cx, cy, cz), (px, pz, ph + 1)))
    return save("m_days")


def emit_plane(name, loc, size, rot=(0, 0, 0), kind="lava", strength=6.0):
    """Glowing lava / portal surface built from noise, so it flickers with believable hot and cool patches."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = (size[0], size[1], 1)
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); em = n.new("ShaderNodeEmission"); ramp = n.new("ShaderNodeValToRGB")
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); no = n.new("ShaderNodeTexNoise"); no2 = n.new("ShaderNodeTexNoise"); mix = n.new("ShaderNodeMath")
    l.new(tc.outputs["Object"], mp.inputs["Vector"]); l.new(mp.outputs["Vector"], no.inputs["Vector"]); l.new(mp.outputs["Vector"], no2.inputs["Vector"])
    mp.inputs["Scale"].default_value = (size[0] / 7, size[1] / 7, 1) if kind == "lava" else (1, 1, 1)
    no.inputs["Scale"].default_value = 1.6 if kind == "lava" else 3.0; no.inputs["Detail"].default_value = 8; no.inputs["Roughness"].default_value = 0.6
    no2.inputs["Scale"].default_value = 9.0 if kind == "lava" else 22.0; no2.inputs["Detail"].default_value = 2
    mix.operation = "MULTIPLY_ADD"; l.new(no.outputs["Fac"], mix.inputs[0]); mix.inputs[1].default_value = (0.55 if kind == "lava" else 1.4); l.new(no2.outputs["Fac"], mix.inputs[2])
    l.new(mix.outputs["Value"], ramp.inputs["Fac"])
    cr = ramp.color_ramp
    if kind == "lava":
        cr.elements[0].position = 0.22; cr.elements[0].color = (0.2, 0.01, 0.0, 1)
        e = cr.elements.new(0.5); e.color = (1.0, 0.2, 0.02, 1)
        cr.elements[2].position = 0.85; cr.elements[2].color = (1.0, 0.7, 0.18, 1)
    else:
        cr.elements[0].position = 0.35; cr.elements[0].color = (0.12, 0.0, 0.35, 1)
        e = cr.elements.new(0.65); e.color = (0.32, 0.05, 0.8, 1)
        cr.elements[2].position = 1.0; cr.elements[2].color = (0.62, 0.3, 1.0, 1)
    em.inputs["Strength"].default_value = strength
    l.new(ramp.outputs["Color"], em.inputs["Color"]); l.new(em.outputs["Emission"], out.inputs["Surface"])
    o.data.materials.append(m)
    return o


def scene_nether():
    s = stage(sky=((0.04, 0.008, 0.004), 0.5))
    W = D = 110
    rng = random.Random(21)
    px, pz = 40, 22
    ph = 9
    def ridge(x, z):
        return int(max(0, (z - 70) * 0.55)) + int(max(0, 10 - abs(x - 52) * 0.5) if z > 40 else 0)
    hf = heightfield(W, D, seed=5, scale=0.055, amp=3.5, base=1, ridge=ridge)
    for i in range(px - 14, px + 16):
        for j in range(pz - 12, pz + 12):
            if (i - px) ** 2 / 190 + (j - pz) ** 2 / 45 < 1:
                hf[i][j] = ph
    vm = VoxelMesh("nether", glow=4.0)
    terrain(vm, hf, top="netherrack", side="netherrack", tilefn=lambda x, z, h: "basalt" if h >= 14 else "netherrack")
    # basalt pillars standing in the lava
    for _ in range(26):
        x, z = rng.randint(6, W - 8), rng.randint(36, 80)
        if hf[x][z] <= 5:
            h = rng.randint(6, 22); r = rng.choice((1, 2))
            vm.box(x, z, hf[x][z] - 1, r, r, h, "basalt")
    # the portal: obsidian frame, 4 wide, 5 tall
    qx, qz = px + 8, pz + 7
    for i in range(4):
        vm.box(qx + i, qz, ph, 1, 1, 1, "obsidian"); vm.box(qx + i, qz, ph + 4, 1, 1, 1, "obsidian")
    for k in range(1, 4):
        vm.box(qx, qz, ph + k, 1, 1, 1, "obsidian"); vm.box(qx + 3, qz, ph + k, 1, 1, 1, "obsidian")
    # embers drifting up
    for _ in range(160):
        vm.box(px + rng.uniform(-18, 22), pz + rng.uniform(-8, 40), ph + rng.uniform(0.5, 14), 0.09, 0.09, 0.09, "ember")
    vm.build()
    emit_plane("lava", (W / 2, D / 2 + 20, 5.2), (400, 400), kind="lava", strength=1.5)
    emit_plane("portal", (qx + 2, qz + 0.5, ph + 3.0), (2, 3), rot=(math.radians(90), 0, 0), kind="portal", strength=0.7)
    point((qx + 2, qz - 2.5, ph + 3), 380, (0.7, 0.3, 1.0), 1.0)
    area("lavaglow", (px + 5, pz + 34, ph + 7), (px, pz, ph + 1), 40, 30000, (1.0, 0.3, 0.06))
    area("fill", (px - 10, pz - 20, ph + 14), (px + 2, pz, ph + 1), 14, 5000, (1.0, 0.42, 0.18))
    mc_player_back("hero", loc=(px + 2.3, pz + 0.5, ph), yaw=-14, torch=False)
    cx, cy = px - 1.6, pz - 6.4
    cam((cx, cy, ph + 3.0), (cx + 17, pz + 60, ph + 2.6), lens=26, fstop=2.2 if not FAST else None, focus=math.dist((cx, cy, ph), (px + 2, pz, ph + 1)))
    return save("m_nether", far=170.0)


def golem(base=(0, 34, 0), crack=(1.0, 0.45, 0.1), seed=4):
    """A towering stone guardian assembled from bevelled blocks with glowing cracks and eyes (original model)."""
    rng = random.Random(seed)
    stone = mat("gstone", (0.075, 0.07, 0.085), 0.78, 0.05)
    stone2 = mat("gstone2", (0.12, 0.105, 0.11), 0.7, 0.05)
    glow = mat("gglow", crack, 0.3, 0.0, Emission_Color=crack, Emission_Strength=9.0)
    eye = mat("geye", (1, 0.8, 0.5), 0.2, 0.0, Emission_Color=(1, 0.7, 0.3), Emission_Strength=40.0)
    bx, by, bz = base
    root = _pivot("golem", (bx, by, bz))
    def B(n, sz, loc, m=stone, bev=0.55): return _box("g_" + n, sz, loc, m, bev, 3, root)
    B("legl", (6.5, 6.5, 15), (-5.5, 0, 7.5)); B("legr", (6.5, 6.5, 15), (5.5, 0, 7.5))
    B("kneel", (7.4, 7.4, 3), (-5.5, 0, 9), stone2); B("kneer", (7.4, 7.4, 3), (5.5, 0, 9), stone2)
    B("hip", (17, 9, 5), (0, 0, 16.5), stone2)
    B("torso", (17.5, 10, 14), (0, 0, 25), stone)
    B("chest", (13, 3, 9), (0, -5.2, 26), stone2, 0.4)
    B("neck", (5, 5, 3), (0, 0, 33.5))
    B("head", (8.5, 8, 7.5), (0, 0, 37.5), stone2, 0.5)
    B("brow", (9.5, 3, 1.6), (0, -3.6, 39.6), stone, 0.3)
    B("crest", (2.2, 6, 5), (0, 0.5, 42.8), stone, 0.3)
    for sx in (-1, 1):
        B("sh%d" % sx, (8.5, 8.5, 8.5), (sx * 13.5, 0, 31.2), stone2, 0.7)
        B("spike%d" % sx, (2.2, 2.2, 6), (sx * 14.5, 0, 37.5), stone, 0.3)
        B("arm%d" % sx, (6, 6, 15), (sx * 14.5, -1.0, 19.5), stone)
        B("fist%d" % sx, (9, 9, 8.5), (sx * 14.8, -2.0, 7.8), stone2, 0.7)
    # glowing core, eyes and cracks
    B("core", (5.2, 0.8, 5.2), (0, -6.9, 27), glow, 0.4)
    B("eyel", (2.2, 0.8, 0.9), (-2.2, -4.4, 38.4), eye, 0.2); B("eyer", (2.2, 0.8, 0.9), (2.2, -4.4, 38.4), eye, 0.2)
    for _ in range(46):
        sx = rng.choice((-1, 1)); part = rng.choice(("torso", "leg", "arm", "head"))
        if part == "torso": x, z, y = rng.uniform(-8, 8), rng.uniform(19, 31), -5.2
        elif part == "leg": x, z, y = sx * 5.5 + rng.uniform(-2.5, 2.5), rng.uniform(1, 13), -3.4
        elif part == "arm": x, z, y = sx * 14.5 + rng.uniform(-2.3, 2.3), rng.uniform(13, 27), -4.1
        else: x, z, y = rng.uniform(-3, 3), rng.uniform(35, 40), -4.3
        w, h = rng.choice(((0.35, rng.uniform(1.2, 3.8)), (rng.uniform(1.2, 3.4), 0.35)))
        B("crack", (w, 0.5, h), (x, y, z), glow, 0.08)
    return root


def scene_arena():
    s = stage(sky=((0.02, 0.03, 0.05), 0.5))
    nishita(elev=float(os.environ.get("ELEV", "7")), rot=float(os.environ.get("ROT", "6")), air=1.0, dust=float(os.environ.get("DUST", "5")),
            strength=float(os.environ.get("STR", "0.3")), sun_size=3.5, sun_intensity=float(os.environ.get("SUNI", "1.0")))
    slab = mat("slab", (0.09, 0.095, 0.11), 0.55, 0.1)
    rim = mat("slabrim", (0.16, 0.15, 0.17), 0.5, 0.1)
    _box("slab", (72, 72, 4), (0, 8, -2), slab, 0.7, 4)
    _box("slabrim", (74, 74, 1.4), (0, 8, -0.7), rim, 0.5, 3)
    studs(-30, -30, 0.0, 61, 70, pitch=1.0, r=0.3, h=0.2, material=slab)
    # glowing seams in the floor and a ring leading to the boss
    glowm = mat("seam", (1.0, 0.4, 0.08), 0.3, 0.0, Emission_Color=(1.0, 0.4, 0.08), Emission_Strength=5.0)
    for i in range(-3, 4):
        _box("seam%d" % i, (0.35, 62, 0.12), (i * 10 + 0.0, 8, 0.07), glowm, 0.04, 2)
    emit_plane("lava", (0, 8, -9), (600, 600), kind="lava", strength=0.8)
    # ruins in the distance
    rng = random.Random(9)
    for i in range(16):
        x = rng.choice((-1, 1)) * rng.uniform(46, 120); y = rng.uniform(10, 150); w = rng.uniform(4, 11); h = rng.uniform(10, 38)
        _box("ruin%d" % i, (w, w, h), (x, y, h / 2 - 12), rim, 0.8, 3)
    golem(base=(2, 38, 0))
    hero = make("hero", loc=(-4.2, -7.5, 0), skin=(0.42, 0.28, 0.2), shirt=(0.1, 0.16, 0.26), pants=(0.1, 0.1, 0.13), hair="cap", hair_color=(0.07, 0.04, 0.03), face="smile", yaw=173,
                arm_r=(-105, 0, float(os.environ.get("ARZ", "40"))), arm_l=(3, 0, 4), leg_l=(10, 0, 2), leg_r=(-14, 0, -2), head_rot=(-6, 0, 8), prop="sword", prop_color=(0.7, 0.9, 1.0))
    hero.scale = (0.8, 0.8, 0.8)
    area("fillc", (-16, -30, 10), (-4, -7, 2), 14, 1300, (0.4, 0.7, 1.0))
    cx, cy, cz = float(os.environ.get("CX", "0.0")), float(os.environ.get("CY", "-17.0")), float(os.environ.get("CZ", "2.4"))
    cam((cx, cy, cz), (cx + float(os.environ.get("AIM", "1")), 60, float(os.environ.get("AIMZ", "19"))), lens=float(os.environ.get("LENS", "20")), fstop=2.8 if not FAST else None, focus=math.dist((cx, cy, cz), (-4.2, -7.5, 3)))
    return save("r_arena", far=200.0)


def beam(name, loc, target, length=40, spread=7.0, color=(0.9, 0.95, 1.0), strength=0.5):
    """A faint see-through cone that makes a torch beam visible in the night air (no volumetrics needed)."""
    d = Vector(target) - Vector(loc); d.normalize()
    bm = cine.bmesh.new()
    cine.bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=64, radius1=0.0, radius2=math.tan(math.radians(spread)) * length, depth=length)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for pg in me.polygons: pg.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.location = Vector(loc) + d * (length / 2)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); mx = n.new("ShaderNodeMixShader"); tr = n.new("ShaderNodeBsdfTransparent"); em = n.new("ShaderNodeEmission")
    lw = n.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = strength
    l.new(lw.outputs["Facing"], mx.inputs["Fac"]); l.new(tr.outputs["BSDF"], mx.inputs[1]); l.new(em.outputs["Emission"], mx.inputs[2]); l.new(mx.outputs["Shader"], out.inputs["Surface"])
    o.data.materials.append(m)
    o.visible_shadow = False
    return o


def long_figure(base, height=1.0, seed=2):
    """A tall, faceless pale figure with hanging arms and two glowing eyes (original design)."""
    skin = mat("fig", (0.55, 0.57, 0.6), 0.9, 0.0)
    dark = mat("figd", (0.05, 0.05, 0.07), 0.95, 0.0)
    eye = mat("figeye", (1, 1, 1), 0.2, 0.0, Emission_Color=(0.9, 1.0, 1.0), Emission_Strength=60.0)
    root = _pivot("figure", base)
    def B(n, sz, loc, m, bev=0.12): return _box("f_" + n, sz, loc, m, bev, 3, root)
    B("legl", (0.9, 0.9, 5.6), (-0.7, 0, 2.8), dark); B("legr", (0.9, 0.9, 5.6), (0.7, 0, 2.8), dark)
    B("torso", (2.4, 1.3, 5.2), (0, 0, 8.2), dark, 0.2)
    B("shirt", (2.5, 1.4, 3.1), (0, 0, 9.3), skin, 0.2)
    B("neck", (0.8, 0.8, 0.9), (0, 0, 11.2), skin)
    B("head", (2.1, 2.0, 2.0), (0, 0, 12.5), skin, 0.2)
    B("eyel", (0.55, 0.3, 0.32), (-0.55, -1.0, 12.8), eye, 0.05); B("eyer", (0.55, 0.3, 0.32), (0.55, -1.0, 12.8), eye, 0.05)
    B("arml", (0.65, 0.65, 8.6), (-1.7, 0, 6.4), skin, 0.15); B("armr", (0.65, 0.65, 8.6), (1.7, 0, 6.4), skin, 0.15)
    root.scale = (height, height, height)
    return root


def scene_horror():
    s = stage(sky=((0.01, 0.02, 0.04), 0.5))
    ground = mat("ground", (0.04, 0.06, 0.05), 0.95, 0.0)
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 120, 0)); bpy.context.object.data.materials.append(ground)
    bark = mat("bark", (0.06, 0.045, 0.04), 0.9, 0.0)
    leaf = mat("pine", (0.02, 0.05, 0.04), 0.95, 0.0)
    rng = random.Random(13)
    for i in range(230):
        x = rng.uniform(-80, 80); y = rng.uniform(-6, 150)
        if abs(x - (y * 0.04)) < 5.0 and y < 70:
            continue
        h = rng.uniform(14, 30); w = rng.uniform(0.9, 1.6)
        _box("t%d" % i, (w, w, h), (x, y, h / 2), bark, 0.1, 2)
        for k in range(4):
            sz = (7.5 - k * 1.7) * rng.uniform(0.85, 1.15)
            _box("c%d_%d" % (i, k), (sz, sz, 3.2), (x, y, h * 0.55 + k * 3.4), leaf, 0.3, 2)
    long_figure((4.0, 40.0, 0), height=1.15)
    hero = make("hero", loc=(-0.6, -3.5, 0), skin=(0.42, 0.28, 0.2), shirt=(0.12, 0.13, 0.18), pants=(0.07, 0.08, 0.1), hair="cap", hair_color=(0.05, 0.03, 0.02), face="scared", yaw=float(os.environ.get("HYAW", "196")),
                arm_l=(-84, 0, float(os.environ.get("ARMZ", "-6"))), arm_r=(2, 0, -3), leg_l=(8, 0, 2), leg_r=(-10, 0, -2), head_rot=(-4, 0, 6))
    hero.scale = (0.95, 0.95, 0.95)
    area("hrimL", (-6, 6, 6), (-0.6, -3.5, 3), 1.6, 3800, (0.5, 0.8, 1.0), sy=6)
    area("hrimR", (5, 7, 6), (-0.6, -3.5, 3), 1.2, 2600, (1.0, 0.8, 0.55), sy=5)
    tl = (0.75, -2.4, 3.15)
    spot(tl, (3.0, 38.0, 2.8), power=420000, color=(1.0, 0.96, 0.85), angle=20, blend=0.7, radius=0.15)
    beam("beam", tl, (3.0, 38.0, 2.8), length=140, spread=4.2, strength=0.5)
    sun((-40, -60, 60), (0, 20, 0), power=2.2, color=(0.45, 0.62, 1.0), angle=3.0)
    cx, cy, cz = 2.2, -15.5, 3.4
    cam((cx, cy, cz), (cx + 1.5, 40, 4.2), lens=24, fstop=2.4 if not FAST else None, focus=math.dist((cx, cy, cz), (-0.6, -3.5, 3)))
    return save("r_horror", far=170.0)


def scene_alley():
    s = stage(sky=((0.035, 0.012, 0.07), 0.9))
    wet = mat("wet", (0.015, 0.018, 0.03), 0.07, 0.0, Specular_IOR_Level=1.0)
    bpy.ops.mesh.primitive_plane_add(size=500, location=(0, 120, 0)); bpy.context.object.data.materials.append(wet)
    wall = mat("wall", (0.03, 0.032, 0.05), 0.55, 0.15)
    rng = random.Random(5)
    cols = [(1.0, 0.1, 0.55), (0.1, 0.9, 1.0), (0.55, 0.2, 1.0), (1.0, 0.45, 0.1)]
    def neon(n, sz, loc, c, st=6.0): return _box(n, sz, loc, mat("n" + n, c, 0.3, 0.0, Emission_Color=c, Emission_Strength=st), 0.04, 2)
    for side in (-1, 1):
        y = 2.0
        i = 0
        while y < 190:
            d = rng.uniform(9, 16); h = rng.uniform(22, 70); w = d
            x = side * (15.0 + w / 2)
            _box("b%d_%d" % (side, i), (w, d, h), (x, y + d / 2, h / 2), wall, 0.2, 2)
            face = side * 15.0
            # lit windows
            for _ in range(int(h * d / 22)):
                wy = y + rng.uniform(1, d - 1); wz = rng.uniform(3, h - 2)
                c = rng.choice(((1.0, 0.75, 0.4), (0.4, 0.8, 1.0), (1.0, 0.3, 0.6)))
                if rng.random() < 0.33:
                    neon("w", (0.12, 0.9, 1.2), (face - side * 0.06, wy, wz), c, 2.5)
            # neon signs
            if rng.random() < 0.8:
                c = rng.choice(cols); sh = rng.uniform(5, 14); sz = rng.uniform(8, min(40, h - 3))
                neon("sv", (0.5, 0.45, sh), (face - side * 0.35, y + d / 2, sz), c, 7.0)
                if rng.random() < 0.5:
                    c2 = rng.choice(cols); neon("sh", (0.45, rng.uniform(3, 7), 0.45), (face - side * 0.35, y + d / 2, sz + sh / 2 + 0.5), c2, 7.0)
            y += d + rng.uniform(0.0, 1.5); i += 1
    for k, (sx_, sz_, c_) in enumerate(((34, 3, (1.0, 0.1, 0.55)), (3, 34, (1.0, 0.1, 0.55)), (24, 2, (0.1, 0.9, 1.0)))):
        neon("bigsign%d" % k, (sx_, 0.8, sz_), (0, 175 + k * 2, 30), c_, 10.0)
    # a hovering sign across the alley
    neon("span", (28, 0.5, 0.7), (0, 78, 26), (0.1, 0.9, 1.0), 8.0)
    hero = make("hero", loc=(0.5, 22.0, 0), skin=(0.42, 0.28, 0.2), shirt=(0.04, 0.04, 0.06), pants=(0.03, 0.03, 0.05), hair=None, hood=(0.03, 0.03, 0.05), face="smile", yaw=181,
                arm_l=(14, 0, 5), arm_r=(-10, 0, -5), leg_l=(18, 0, 2), leg_r=(-20, 0, -2), head_rot=(0, 0, 0))
    hero.scale = (0.95, 0.95, 0.95)
    # coloured rim lights from the signs onto the character
    point((-6.0, 19.0, 5.0), 2600, (0.1, 0.9, 1.0), 0.5)
    point((7.0, 17.0, 4.0), 2600, (1.0, 0.1, 0.55), 0.5)
    cx, cy, cz = 0.4, -6.0, 2.0
    cam((cx, cy, cz), (cx, 60, 12.5), lens=24, fstop=2.2 if not FAST else None, focus=math.dist((cx, cy, cz), (0.5, 22.0, 3)))
    return save("r_alley", far=190.0)


SCENES = {"days": scene_days, "nether": scene_nether, "arena": scene_arena, "horror": scene_horror, "alley": scene_alley}
if __name__ == "__main__":
    print(SCENES[sys.argv[2]]())
