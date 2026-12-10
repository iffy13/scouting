"""Cinematic building blocks for the Roblox and Minecraft thumbnails: voxel worlds with pixel textures, Roblox-style studded bricks, fog, depth of field.
Everything is modelled here in Blender (Cycles); nothing is AI generated."""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cycles"))
import common  # noqa: E402
from common import mat, area, camera  # noqa: E402

TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)
FAST = "fast" in sys.argv

# ----------------------------------------------------------------------------- pixel textures (16 px tiles in a 4x4 atlas)
TILES = ["grass_top", "grass_side", "dirt", "stone", "sand", "snow", "log_side", "log_top", "leaves", "netherrack", "glow", "planks", "cobble", "obsidian", "basalt", "ember"]


def _noise_tile(rng, palette, weights=None):
    px = [[rng.choices(palette, weights)[0] for _ in range(16)] for _ in range(16)]
    return px


def make_atlas(seed=3):
    from PIL import Image
    rng = random.Random(seed)
    P = {
        "grass_top": [(76, 138, 52), (68, 124, 46), (88, 152, 60), (62, 112, 42)],
        "dirt": [(122, 86, 58), (110, 76, 50), (134, 96, 66), (98, 68, 44)],
        "stone": [(124, 124, 128), (112, 112, 116), (136, 136, 140), (100, 100, 104)],
        "sand": [(222, 207, 150), (212, 196, 140), (232, 218, 162), (204, 188, 132)],
        "snow": [(244, 247, 252), (232, 238, 247), (252, 253, 255)],
        "log_side": [(84, 62, 38), (72, 52, 32), (96, 72, 44), (62, 44, 28)],
        "leaves": [(46, 104, 38), (38, 88, 32), (58, 120, 44), (30, 76, 28)],
        "netherrack": [(112, 38, 40), (98, 30, 34), (126, 46, 46), (86, 26, 30)],
        "planks": [(168, 130, 78), (158, 120, 70), (178, 140, 86)],
        "cobble": [(112, 112, 116), (92, 92, 96), (128, 128, 132), (78, 78, 82)],
        "obsidian": [(24, 14, 40), (30, 18, 52), (18, 10, 32)],
        "basalt": [(40, 34, 42), (30, 26, 34), (50, 44, 54)],
        "glow": [(255, 214, 120), (255, 190, 80), (255, 232, 160)],
        "ember": [(255, 120, 30), (255, 90, 20), (255, 160, 50), (210, 50, 10)],
    }
    tiles = {}
    for k in ("grass_top", "dirt", "stone", "sand", "snow", "log_side", "leaves", "netherrack", "planks", "cobble", "obsidian", "basalt", "glow", "ember"):
        tiles[k] = _noise_tile(rng, P[k])
    gs = [[rng.choice(P["dirt"]) for _ in range(16)] for _ in range(16)]
    for y in range(4):
        for x in range(16):
            gs[y][x] = rng.choice(P["grass_top"]) if y < 3 or rng.random() < 0.5 else gs[y][x]
    tiles["grass_side"] = gs
    lt = [[rng.choice(P["log_side"]) for _ in range(16)] for _ in range(16)]
    for r in range(16):
        for c in range(16):
            d = max(abs(r - 7.5), abs(c - 7.5))
            if int(d) % 3 == 0:
                lt[r][c] = (110, 82, 50)
    tiles["log_top"] = lt
    im = Image.new("RGB", (64, 64))
    for i, name in enumerate(TILES):
        tx, ty = (i % 4) * 16, (i // 4) * 16
        for y in range(16):
            for x in range(16):
                im.putpixel((tx + x, ty + y), tiles[name][y][x])
    im = im.resize((256, 256), Image.NEAREST)
    p = os.path.join(TEX, "atlas.png"); im.save(p)
    return p


def atlas_material(name="vox", emissive=("glow", "ember"), strength=2.5, rough=0.95):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); b = n.new("ShaderNodeBsdfPrincipled"); t = n.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(make_atlas()); t.interpolation = "Closest"
    b.inputs["Roughness"].default_value = rough
    l.new(t.outputs["Color"], b.inputs["Base Color"])
    # emissive tiles: a second UV mask would be fancier; instead faces on the emissive tiles use their own material (see VoxelMesh.tile_mat)
    l.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def emissive_atlas_material(name="voxglow", strength=3.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); b = n.new("ShaderNodeEmission"); t = n.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(TEX, "atlas.png")); t.interpolation = "Closest"
    b.inputs["Strength"].default_value = strength
    l.new(t.outputs["Color"], b.inputs["Color"]); l.new(b.outputs["Emission"], out.inputs["Surface"])
    return m


class VoxelMesh:
    """Collects cube faces with atlas UVs. Faces on 'glow' and 'ember' tiles use an emissive material."""
    def __init__(self, name="voxels", glow=3.0):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UV")
        self.mi = {}
        self.glow = glow

    def _uv(self, tile):
        i = TILES.index(tile); tx, ty = i % 4, 3 - i // 4
        e = 0.002
        return [(tx / 4 + e, ty / 4 + e), ((tx + 1) / 4 - e, ty / 4 + e), ((tx + 1) / 4 - e, (ty + 1) / 4 - e), (tx / 4 + e, (ty + 1) / 4 - e)]

    def face(self, v, tile):
        f = self.bm.faces.new([self.bm.verts.new(p) for p in v])
        for lp, uv in zip(f.loops, self._uv(tile)):
            lp[self.uv].uv = uv
        f.material_index = 1 if tile in ("glow", "ember") else 0
        f.smooth = False
        return f

    def box(self, x, y, z, sx=1, sy=1, sz=1, tiles=None, skip=()):
        """A box with its min corner at (x, y, z). tiles: one name, or dict top/bottom/side."""
        t = tiles if isinstance(tiles, dict) else {"top": tiles, "bottom": tiles, "side": tiles}
        x1, y1, z1 = x + sx, y + sy, z + sz
        faces = {"top": [(x, y, z1), (x1, y, z1), (x1, y1, z1), (x, y1, z1)], "bottom": [(x, y1, z), (x1, y1, z), (x1, y, z), (x, y, z)],
                 "front": [(x, y, z), (x1, y, z), (x1, y, z1), (x, y, z1)], "back": [(x1, y1, z), (x, y1, z), (x, y1, z1), (x1, y1, z1)],
                 "left": [(x, y1, z), (x, y, z), (x, y, z1), (x, y1, z1)], "right": [(x1, y, z), (x1, y1, z), (x1, y1, z1), (x1, y, z1)]}
        for k, v in faces.items():
            if k in skip:
                continue
            self.face(v, t["top"] if k == "top" else t["bottom"] if k == "bottom" else t["side"])

    def build(self, materials=None):
        me = bpy.data.meshes.new(self.name); self.bm.to_mesh(me); self.bm.free()
        ob = bpy.data.objects.new(self.name, me); bpy.context.collection.objects.link(ob)
        base = atlas_material(self.name + "_m"); glow = emissive_atlas_material(self.name + "_g", self.glow)
        ob.data.materials.append(base); ob.data.materials.append(glow)
        return ob


def terrain(vm, heights, top=None, side="dirt", base_y=0, tilefn=None):
    """heights[x][z] columns; exposed sides get the side tile, tops the top tile. tilefn(x, z, h) can pick a different top."""
    W, D = len(heights), len(heights[0])
    for x in range(W):
        for z in range(D):
            h = heights[x][z]
            tp = tilefn(x, z, h) if tilefn else (top or "grass_top")
            sd = "grass_side" if tp == "grass_top" else ("snow" if tp == "snow" else ("sand" if tp == "sand" else side))
            vm.face([(x, z, h), (x + 1, z, h), (x + 1, z + 1, h), (x, z + 1, h)], tp)
            for dx, dz, f in ((1, 0, "r"), (-1, 0, "l"), (0, 1, "b"), (0, -1, "f")):
                nx, nz = x + dx, z + dz
                nh = heights[nx][nz] if 0 <= nx < W and 0 <= nz < D else base_y
                for y in range(nh, h):
                    t = sd if y >= h - 1 else ("dirt" if tp == "grass_top" and y >= h - 3 else ("stone" if tp in ("grass_top", "snow") else side))
                    if f == "r": vm.face([(x + 1, z, y), (x + 1, z + 1, y), (x + 1, z + 1, y + 1), (x + 1, z, y + 1)], t)
                    if f == "l": vm.face([(x, z + 1, y), (x, z, y), (x, z, y + 1), (x, z + 1, y + 1)], t)
                    if f == "b": vm.face([(x + 1, z + 1, y), (x, z + 1, y), (x, z + 1, y + 1), (x + 1, z + 1, y + 1)], t)
                    if f == "f": vm.face([(x, z, y), (x + 1, z, y), (x + 1, z, y + 1), (x, z, y + 1)], t)


def heightfield(w, d, seed=1, scale=0.09, amp=7.0, base=2, ridge=None):
    rng = random.Random(seed)
    ph = [(rng.random() * 6.28, rng.random() * 6.28) for _ in range(5)]
    out = []
    for x in range(w):
        col = []
        for z in range(d):
            v = 0.0
            for i, (a, b) in enumerate(ph):
                f = scale * (1 + i * 0.9)
                v += math.sin(x * f + a) * math.cos(z * f * 1.1 + b) / (1 + i * 0.8)
            col.append(max(1, int(base + amp * (v * 0.5 + 0.5) + (ridge(x, z) if ridge else 0))))
        out.append(col)
    return out


def tree(vm, x, y, z, h=5, leaf_r=2):
    for i in range(h):
        vm.box(x, z, y + i, 1, 1, 1, {"top": "log_top", "bottom": "log_top", "side": "log_side"})
    for dx in range(-leaf_r, leaf_r + 1):
        for dz in range(-leaf_r, leaf_r + 1):
            for dy in range(0, 3):
                r = leaf_r - (1 if dy == 2 else 0)
                if abs(dx) + abs(dz) <= r + 1 and not (dx == 0 and dz == 0 and dy < 2):
                    if (dx * 7 + dz * 3 + dy) % 5 != 0:
                        vm.box(x + dx, z + dz, y + h - 2 + dy, 1, 1, 1, "leaves")


def studs(x0, y0, z, nx, ny, pitch=1.0, r=0.28, h=0.14, material=None, name="studs"):
    """Roblox-style studs on a flat top at height z."""
    bm = bmesh.new()
    for i in range(nx):
        for j in range(ny):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=r, radius2=r * 0.92, depth=h, matrix=__import__("mathutils").Matrix.Translation((x0 + i * pitch, y0 + j * pitch, z + h / 2)))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    for p in me.polygons: p.use_smooth = True
    if material: ob.data.materials.append(material)
    return ob


# ----------------------------------------------------------------------------- scene helpers
def stage(w=1920, h=1080, samples=96, sky=((0.02, 0.03, 0.06), 0.5), fog=None, film_transparent=False):
    s = common.reset()
    s.render.resolution_x, s.render.resolution_y = (960, 540) if FAST else (w, h)
    s.cycles.samples = 24 if FAST else samples
    s.render.film_transparent = film_transparent
    s.cycles.volume_bounces = 1
    s.cycles.volume_step_rate = 2.0 if FAST else 1.0
    wd = bpy.data.worlds.new("w"); s.world = wd; wd.use_nodes = True
    nt = wd.node_tree
    nt.nodes["Background"].inputs[0].default_value = (*sky[0], 1); nt.nodes["Background"].inputs[1].default_value = sky[1]
    if False and fog:  # world fog turned the whole picture black in this Blender build; haze is added in finish.py from a depth pass instead
        sc = nt.nodes.new("ShaderNodeVolumeScatter"); sc.inputs["Color"].default_value = (*fog[0], 1); sc.inputs["Density"].default_value = fog[1]; sc.inputs["Anisotropy"].default_value = fog[2]
        nt.links.new(sc.outputs["Volume"], nt.nodes["World Output"].inputs["Volume"])
    return s


def sun(direction_from, target=(0, 0, 0), power=4.0, color=(1, 0.85, 0.65), angle=1.5):
    d = bpy.data.lights.new("sun", "SUN"); d.energy = power; d.color = color; d.angle = math.radians(angle)
    o = bpy.data.objects.new("sun", d); bpy.context.collection.objects.link(o)
    o.location = direction_from
    v = Vector(target) - Vector(direction_from)
    o.rotation_euler = v.to_track_quat("-Z", "Y").to_euler()
    return o


def point(loc, power=500, color=(1, 0.7, 0.4), radius=0.3):
    d = bpy.data.lights.new("p", "POINT"); d.energy = power; d.color = color; d.shadow_soft_size = radius
    o = bpy.data.objects.new("p", d); bpy.context.collection.objects.link(o); o.location = loc
    return o


def spot(loc, target, power=3000, color=(1, 1, 0.9), angle=40, blend=0.5, radius=0.2):
    d = bpy.data.lights.new("s", "SPOT"); d.energy = power; d.color = color; d.spot_size = math.radians(angle); d.spot_blend = blend; d.shadow_soft_size = radius
    o = bpy.data.objects.new("s", d); bpy.context.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def cam(loc, target, lens=35, fstop=None, focus=None):
    camera(loc, target, lens=lens, fstop=fstop, focus=focus)


def depth_pass(name, far=260.0):
    """Renders distance-from-camera as a grey picture (white = far or sky) so the finishing step can add haze and light shafts."""
    sc = bpy.context.scene
    m = bpy.data.materials.new("depthmat"); m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    for x in list(n): n.remove(x)
    out = n.new("ShaderNodeOutputMaterial"); em = n.new("ShaderNodeEmission"); cd = n.new("ShaderNodeCameraData"); mr = n.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0; mr.inputs["From Max"].default_value = far; mr.clamp = True
    l.new(cd.outputs["View Distance"], mr.inputs["Value"]); l.new(mr.outputs["Result"], em.inputs["Color"]); l.new(em.outputs["Emission"], out.inputs["Surface"])
    bpy.context.view_layer.material_override = m
    w = sc.world
    for x in list(w.node_tree.nodes):
        if x.type == "TEX_SKY": w.node_tree.nodes.remove(x)
    w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.view_settings.view_transform = "Standard"
    sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False
    sc.render.image_settings.color_depth = "16"; sc.render.image_settings.color_mode = "BW"
    sc.render.filepath = os.path.join(HERE, "out", f"{name}_depth.png")
    bpy.ops.render.render(write_still=True)
    return sc.render.filepath


def save(name, depth=True, far=160.0):
    common.OUT = os.path.join(HERE, "out"); common.MODE = "cine"
    p = common.render(name)
    final = os.path.join(HERE, "out", f"{name}_scene.png")
    os.replace(p, final)
    if depth:
        depth_pass(name, far)
    return final
