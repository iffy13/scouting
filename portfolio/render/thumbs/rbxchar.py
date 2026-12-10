"""Original blocky 'Roblox-style' characters for thumbnails, built in Blender (Cycles). Not Roblox assets and not AI: every part is modelled here.

   from rbxchar import make, face_png
   make("hero", skin=(0.96,0.78,0.6), shirt=(0.9,0.1,0.15), pants=(0.1,0.1,0.15), hair="spiky", hair_color=(0.2,0.1,0.05), face="angry")
Parts are bevelled boxes (plastic, soft edges), the face is a decal drawn with Pillow, and arms and legs hang from pivots so a pose is a few angles.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cycles"))
from common import mat  # noqa: E402

TEX = os.path.join(HERE, "tex")
os.makedirs(TEX, exist_ok=True)


# ----------------------------------------------------------------------------- face decals
def face_png(kind, white=(255, 255, 255, 255), ink=(22, 18, 20, 255)):
    """Draws a face on a transparent 512 px square. kinds: smile grin shock angry smug scared cry wink."""
    from PIL import Image, ImageDraw, ImageFilter
    S = 1024
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = ink

    def eye(cx, cy, rx, ry, pupil=0.55, look=(0, 0)):
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=white, outline=k, width=14)
        px, py = cx + look[0] * rx * 0.35, cy + look[1] * ry * 0.35
        pr = rx * pupil
        d.ellipse((px - pr, py - pr * 1.15, px + pr, py + pr * 1.15), fill=k)
        d.ellipse((px - pr * 0.45, py - pr * 0.75, px + pr * 0.05, py - pr * 0.2), fill=white)

    def dot_eye(cx, cy, r):
        d.ellipse((cx - r, cy - r * 1.35, cx + r, cy + r * 1.35), fill=k)
        d.ellipse((cx - r * 0.35, cy - r * 0.95, cx + r * 0.15, cy - r * 0.35), fill=white)

    def brow(x0, y0, x1, y1, w=40):
        d.line((x0, y0, x1, y1), fill=k, width=w)
        d.ellipse((x0 - w / 2, y0 - w / 2, x0 + w / 2, y0 + w / 2), fill=k)
        d.ellipse((x1 - w / 2, y1 - w / 2, x1 + w / 2, y1 + w / 2), fill=k)

    L, R, Y = 330, 694, 470
    if kind == "smile":
        dot_eye(L, Y, 46); dot_eye(R, Y, 46)
        d.arc((330, 560, 694, 800), 20, 160, fill=k, width=34)
    elif kind == "grin":
        dot_eye(L, Y, 50); dot_eye(R, Y, 50)
        d.pieslice((300, 560, 724, 860), 0, 180, fill=(40, 12, 18, 255), outline=k, width=16)
        d.rectangle((345, 700, 679, 748), fill=white)
        d.pieslice((420, 740, 604, 860), 0, 180, fill=(220, 70, 90, 255))
        d.arc((300, 560, 724, 860), 0, 180, fill=k, width=16)
    elif kind == "shock":
        eye(L, Y, 96, 118, pupil=0.32); eye(R, Y, 96, 118, pupil=0.32)
        brow(220, 290, 400, 250); brow(624, 250, 804, 290)
        d.ellipse((445, 640, 579, 800), fill=(40, 12, 18, 255), outline=k, width=16)
    elif kind == "angry":
        eye(L, Y + 10, 78, 70, pupil=0.5, look=(1, 0)); eye(R, Y + 10, 78, 70, pupil=0.5, look=(-1, 0))
        brow(210, 330, 420, 410, 52); brow(814, 330, 604, 410, 52)
        d.pieslice((330, 620, 694, 860), 180, 360, fill=(40, 12, 18, 255), outline=k, width=16)
        d.rectangle((370, 705, 654, 745), fill=white)
    elif kind == "smug":
        d.chord((L - 90, Y - 40, L + 90, Y + 100), 180, 360, fill=white, outline=k, width=14)
        d.chord((R - 90, Y - 40, R + 90, Y + 100), 180, 360, fill=white, outline=k, width=14)
        d.ellipse((L - 28, Y + 10, L + 40, Y + 78), fill=k); d.ellipse((R - 28, Y + 10, R + 40, Y + 78), fill=k)
        d.rectangle((L - 100, Y - 52, L + 100, Y - 22), fill=(0, 0, 0, 0))
        d.line((L - 100, Y - 40, L + 100, Y - 40), fill=k, width=26); d.line((R - 100, Y - 40, R + 100, Y - 40), fill=k, width=26)
        d.arc((360, 600, 760, 820), 10, 120, fill=k, width=34)
        brow(214, 340, 410, 352, 36); brow(614, 300, 810, 270, 36)
    elif kind == "scared":
        eye(L, Y, 90, 112, pupil=0.3, look=(0, 1)); eye(R, Y, 90, 112, pupil=0.3, look=(0, 1))
        brow(230, 300, 410, 270); brow(614, 270, 794, 300)
        pts = [(330 + i * 46, 740 + (20 if i % 2 else -20)) for i in range(9)]
        d.line(pts, fill=k, width=30)
        d.polygon([(780, 330), (830, 410), (730, 410)], fill=(120, 190, 255, 255), outline=k)
    elif kind == "cry":
        dot_eye(L, Y, 44); dot_eye(R, Y, 44)
        brow(230, 340, 410, 300, 34); brow(614, 300, 794, 340, 34)
        d.arc((380, 650, 644, 840), 200, 340, fill=k, width=32)
        for cx in (L, R):
            d.polygon([(cx, Y + 80), (cx + 36, Y + 180), (cx - 36, Y + 180)], fill=(120, 190, 255, 255))
    elif kind == "wink":
        dot_eye(L, Y, 48)
        d.arc((R - 80, Y - 30, R + 80, Y + 60), 200, 340, fill=k, width=30)
        d.pieslice((300, 560, 724, 860), 0, 180, fill=(40, 12, 18, 255), outline=k, width=16)
        d.rectangle((345, 700, 679, 748), fill=white)
    im = im.resize((512, 512), Image.LANCZOS)
    p = os.path.join(TEX, f"face_{kind}_{abs(hash((white, ink))) % 10000}.png")
    im.save(p)
    return p


def plaid_png(c1, c2, name="plaid"):
    from PIL import Image, ImageDraw
    S = 512
    im = Image.new("RGB", (S, S), tuple(int(v * 255) for v in c1))
    d = ImageDraw.Draw(im, "RGBA")
    c = tuple(int(v * 255) for v in c2)
    for i in range(0, S, 64):
        d.rectangle((i, 0, i + 28, S), fill=(*c, 170))
        d.rectangle((0, i, S, i + 28), fill=(*c, 170))
    p = os.path.join(TEX, f"{name}.png"); im.save(p); return p


def stripes_png(c1, c2, name="stripes", n=4):
    from PIL import Image, ImageDraw
    S = 512
    im = Image.new("RGB", (S, S), tuple(int(v * 255) for v in c1))
    d = ImageDraw.Draw(im)
    c = tuple(int(v * 255) for v in c2)
    h = S // (n * 2)
    for i in range(n):
        d.rectangle((0, i * h * 2 + h // 2, S, i * h * 2 + h // 2 + h), fill=c)
    p = os.path.join(TEX, f"{name}.png"); im.save(p); return p


def graphic_png(base, accent, kind="bolt", name="gfx"):
    """A chest graphic on a transparent square: bolt, star, skull, crown, heart."""
    from PIL import Image, ImageDraw
    S = 512
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a = tuple(int(v * 255) for v in accent) + (255,)
    if kind == "bolt":
        d.polygon([(290, 40), (120, 290), (240, 290), (200, 480), (390, 210), (270, 210)], fill=a)
    elif kind == "star":
        import math as m
        pts = []
        for i in range(10):
            r = 220 if i % 2 == 0 else 95
            pts.append((256 + r * m.sin(i * m.pi / 5), 270 - r * m.cos(i * m.pi / 5)))
        d.polygon(pts, fill=a)
    elif kind == "skull":
        d.ellipse((96, 60, 416, 340), fill=a); d.rectangle((166, 300, 346, 430), fill=a)
        d.ellipse((150, 150, 240, 250), fill=(0, 0, 0, 255)); d.ellipse((272, 150, 362, 250), fill=(0, 0, 0, 255))
        d.polygon([(256, 250), (230, 310), (282, 310)], fill=(0, 0, 0, 255))
    elif kind == "crown":
        d.polygon([(60, 400), (60, 150), (170, 270), (256, 90), (342, 270), (452, 150), (452, 400)], fill=a)
    elif kind == "heart":
        d.ellipse((60, 80, 270, 290), fill=a); d.ellipse((242, 80, 452, 290), fill=a); d.polygon([(70, 230), (442, 230), (256, 450)], fill=a)
    p = os.path.join(TEX, f"{name}.png"); im.save(p); return p


# ----------------------------------------------------------------------------- parts
def _box(name, size, loc, material, bevel=0.1, segs=4, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new("bevel", "BEVEL")
    b.width = bevel; b.segments = segs; b.limit_method = "ANGLE"
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def _pivot(name, loc, parent=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.location = loc
    if parent:
        e.parent = parent
    return e


def _decal(name, path, size, loc, parent, rough=0.45, emit=0.0, interp="Cubic"):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=(math.pi / 2, 0, 0))
    o = bpy.context.object
    o.name = name
    o.scale = (size[0], size[1], 1)
    o.parent = parent
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes; l = m.node_tree.links
    for x in list(n):
        n.remove(x)
    out = n.new("ShaderNodeOutputMaterial")
    mix = n.new("ShaderNodeMixShader")
    tr = n.new("ShaderNodeBsdfTransparent")
    pr = n.new("ShaderNodeBsdfPrincipled")
    tx = n.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(path)
    tx.interpolation = interp
    pr.inputs["Roughness"].default_value = rough
    l.new(tx.outputs["Color"], pr.inputs["Base Color"])
    if emit:
        l.new(tx.outputs["Color"], pr.inputs["Emission Color"]); pr.inputs["Emission Strength"].default_value = emit
    l.new(tx.outputs["Alpha"], mix.inputs[0])
    l.new(tr.outputs["BSDF"], mix.inputs[1]); l.new(pr.outputs["BSDF"], mix.inputs[2])
    l.new(mix.outputs["Shader"], out.inputs["Surface"])
    o.data.materials.append(m)
    o.visible_shadow = False
    return o


def make(name, loc=(0, 0, 0), skin=(0.96, 0.78, 0.6), shirt=(0.8, 0.1, 0.15), pants=(0.1, 0.12, 0.2), shoes=None,
         hair="cap", hair_color=(0.15, 0.08, 0.04), face="smile", pattern=None, pattern2=(0, 0, 0), gfx=None, gfx_color=(1, 1, 1),
         hat=None, hat_color=(1, 0.8, 0.1), hood=None, face_white=(255, 255, 255, 255), face_ink=(22, 18, 20, 255), yaw=0, lean=0, head_scale=1.0,
         arm_l=(0, 0, 0), arm_r=(0, 0, 0), leg_l=(0, 0, 0), leg_r=(0, 0, 0), head_rot=(0, 0, 0), prop=None, prop_color=(0.6, 0.85, 1)):
    """Returns the root empty. arm_*/leg_* are (x, y, z) rotations in degrees at the shoulder / hip; x swings forward (+) or back (-)."""
    shoes = shoes or tuple(v * 0.55 for v in pants)
    root = _pivot(name + "_root", loc)
    plastic = lambda n, c, r=0.38: mat(f"{name}_{n}", c, r, Specular_IOR_Level=0.6, Coat_Weight=0.35, Coat_Roughness=0.15)
    skin_m, hair_m, pants_m, shoe_m = plastic("skin", skin, 0.42), plastic("hair", hair_color, 0.45), plastic("pants", pants), plastic("shoe", shoes, 0.35)
    # torso: texture for pattern shirts
    if pattern == "plaid":
        t = plaid_png(shirt, pattern2, f"{name}_plaid")
    elif pattern == "stripes":
        t = stripes_png(shirt, pattern2, f"{name}_stripes")
    else:
        t = None
    if t:
        shirt_m = bpy.data.materials.new(f"{name}_shirt"); shirt_m.use_nodes = True
        b = shirt_m.node_tree.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.5
        tx = shirt_m.node_tree.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(t)
        shirt_m.node_tree.links.new(tx.outputs["Color"], b.inputs["Base Color"])
        mp = shirt_m.node_tree.nodes.new("ShaderNodeMapping"); co = shirt_m.node_tree.nodes.new("ShaderNodeTexCoord")
        mp.inputs["Scale"].default_value = (2, 2, 2)
        shirt_m.node_tree.links.new(co.outputs["Object"], mp.inputs["Vector"]); shirt_m.node_tree.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    else:
        shirt_m = plastic("shirt", shirt, 0.5)
    body = _pivot(name + "_body", (0, 0, 0), root)
    body.rotation_euler = (math.radians(lean), 0, math.radians(yaw))
    torso = _box(name + "_torso", (2.0, 1.1, 2.0), (0, 0, 3.0), shirt_m, 0.14, 5, body)
    # legs
    for side, rot in ((-1, leg_l), (1, leg_r)):
        hp = _pivot(f"{name}_hip{side}", (0.52 * side, 0, 2.0), body)
        hp.rotation_euler = tuple(math.radians(v) for v in rot)
        _box(f"{name}_leg{side}", (0.96, 1.0, 2.0), (0, 0, -1.0), pants_m, 0.12, 4, hp)
        _box(f"{name}_shoe{side}", (1.0, 1.25, 0.42), (0, -0.12, -1.8), shoe_m, 0.1, 4, hp)
    # arms
    for side, rot in ((-1, arm_l), (1, arm_r)):
        sh = _pivot(f"{name}_shoulder{side}", (1.5 * side, 0, 3.95), body)
        sh.rotation_euler = tuple(math.radians(v) for v in rot)
        _box(f"{name}_sleeve{side}", (0.98, 1.0, 1.15), (0, 0, -0.62), shirt_m, 0.12, 4, sh)
        _box(f"{name}_arm{side}", (0.98, 1.0, 0.95), (0, 0, -1.65), skin_m, 0.12, 4, sh)
        if prop and side == 1:
            _prop(f"{name}_prop", prop, prop_color, sh)
    # chest graphic
    if gfx:
        g = graphic_png(shirt, gfx_color, gfx, f"{name}_gfx")
        _decal(name + "_gfxd", g, (1.15, 1.15), (0, -0.565, 3.05), body)
    # head
    hd = _pivot(name + "_head", (0, 0, 4.0), body)
    hd.rotation_euler = tuple(math.radians(v) for v in head_rot)
    hs = 1.0 * head_scale
    _box(name + "_skull", (2.3 * hs, 2.1 * hs, 2.2 * hs), (0, 0, 1.1 * hs), skin_m, 0.5 * hs, 7, hd)
    _decal(name + "_face", face_png(face, face_white, face_ink), (2.0 * hs, 2.0 * hs), (0, -1.06 * hs - 0.01, 1.1 * hs), hd)
    # hair, hats and hoods
    if hair == "cap":
        _box(name + "_hair", (2.45 * hs, 2.25 * hs, 1.0 * hs), (0, 0.1 * hs, 2.05 * hs), hair_m, 0.35 * hs, 6, hd)
        _box(name + "_fringe", (2.45 * hs, 0.5 * hs, 0.55 * hs), (0, -1.05 * hs, 1.95 * hs), hair_m, 0.2 * hs, 5, hd)
    elif hair == "spiky":
        _box(name + "_hair", (2.4 * hs, 2.2 * hs, 0.8 * hs), (0, 0.05 * hs, 2.0 * hs), hair_m, 0.3 * hs, 5, hd)
        for i, (x, ry) in enumerate([(-0.85, -25), (-0.3, -8), (0.3, 8), (0.85, 25)]):
            bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.45 * hs, depth=1.5 * hs, location=(x * hs, -0.1 * hs, 2.75 * hs))
            c = bpy.context.object; c.rotation_euler = (math.radians(-12), math.radians(ry), 0); c.parent = hd
            c.data.materials.append(hair_m)
            for p in c.data.polygons: p.use_smooth = True
    elif hair == "swoop":
        _box(name + "_hair", (2.45 * hs, 2.25 * hs, 0.95 * hs), (0, 0.08 * hs, 2.05 * hs), hair_m, 0.35 * hs, 6, hd)
        s = _box(name + "_sweep", (1.7 * hs, 0.7 * hs, 0.7 * hs), (-0.5 * hs, -1.05 * hs, 2.0 * hs), hair_m, 0.25 * hs, 5, hd)
        s.rotation_euler = (0, math.radians(22), 0)
    elif hair == "bun":
        _box(name + "_hair", (2.45 * hs, 2.25 * hs, 0.9 * hs), (0, 0.1 * hs, 2.05 * hs), hair_m, 0.35 * hs, 6, hd)
        _box(name + "_bun", (1.0 * hs, 1.0 * hs, 0.9 * hs), (0, 0.4 * hs, 2.9 * hs), hair_m, 0.4 * hs, 6, hd)
    if hood:
        hood_m = plastic("hood", hood, 0.7)
        _box(name + "_hoodback", (2.75 * hs, 0.75 * hs, 2.6 * hs), (0, 1.05 * hs, 1.2 * hs), hood_m, 0.3 * hs, 5, hd)
        _box(name + "_hoodtop", (2.75 * hs, 2.7 * hs, 0.75 * hs), (0, 0.05 * hs, 2.4 * hs), hood_m, 0.35 * hs, 5, hd)
        for sx in (-1, 1):
            _box(f"{name}_hoodside{sx}", (0.55 * hs, 2.5 * hs, 2.5 * hs), (1.3 * sx * hs, 0.1 * hs, 1.2 * hs), hood_m, 0.22 * hs, 5, hd)
    hat_m = plastic("hat", hat_color, 0.25) if hat else None
    if hat == "crown":
        hat_m = mat(f"{name}_gold", hat_color, 0.22, 1.0)
        _box(name + "_crownbase", (2.2 * hs, 2.0 * hs, 0.55 * hs), (0, 0, 2.5 * hs), hat_m, 0.12, 4, hd)
        for x in (-0.8, -0.27, 0.27, 0.8):
            bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.38 * hs, depth=0.85 * hs, location=(x * hs, 0, 3.2 * hs))
            c = bpy.context.object; c.parent = hd; c.data.materials.append(hat_m)
            for p in c.data.polygons: p.use_smooth = True
    elif hat == "cap":
        _box(name + "_capdome", (2.45 * hs, 2.3 * hs, 0.9 * hs), (0, 0.05 * hs, 2.15 * hs), hat_m, 0.35 * hs, 6, hd)
        _box(name + "_capbill", (2.0 * hs, 1.0 * hs, 0.18 * hs), (0, -1.45 * hs, 1.98 * hs), hat_m, 0.06, 3, hd)
    root.rotation_euler = (0, 0, 0)
    return root


def _prop(name, kind, color, parent):
    """A sword held upright when the arm points forward (rotation x = -90): the blade runs along the arm's local -Y."""
    if kind == "sword":
        m = mat(name + "_blade", color, 0.15, 0.9, Emission_Color=color, Emission_Strength=0.45)
        g = mat(name + "_guard", (0.35, 0.22, 0.06), 0.35, 0.5)
        _box(name + "_blade", (0.5, 2.8, 0.16), (0, -2.15, -1.85), m, 0.05, 3, parent)
        _box(name + "_tip", (0.32, 0.55, 0.12), (0, -3.78, -1.85), m, 0.05, 3, parent)
        _box(name + "_guardb", (1.5, 0.28, 0.34), (0, -0.7, -1.85), g, 0.06, 3, parent)
        _box(name + "_hilt", (0.3, 0.95, 0.3), (0, 0.05, -1.85), g, 0.06, 3, parent)


# ----------------------------------------------------------------------------- Minecraft-style voxel character (original design, pixel textures)
def mc_face_png(kind, eye=(255, 255, 255), pupil=(70, 50, 140), mouth=(120, 60, 50)):
    from PIL import Image
    im = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    px = im.load()
    def put(x, y, c): px[x, y] = (*c, 255)
    for x in (1, 2, 5, 6):
        put(x, 3, eye)
    put(2, 3, pupil); put(5, 3, pupil)
    if kind == "angry":
        for x, y in ((1, 2), (2, 2), (5, 2), (6, 2)): put(x, y, (40, 25, 20))
        for x in (2, 3, 4, 5): put(x, 6, mouth)
    elif kind == "scared":
        for x in (1, 2, 5, 6): put(x, 2, eye)
        put(3, 6, mouth); put(4, 6, mouth); put(3, 5, mouth); put(4, 5, mouth)
    elif kind == "smile":
        for x, y in ((2, 5), (3, 6), (4, 6), (5, 5)): put(x, y, mouth)
    elif kind == "shock":
        for x in (1, 2, 5, 6): put(x, 2, eye)
        for x, y in ((3, 5), (4, 5), (3, 6), (4, 6)): put(x, y, mouth)
    p = os.path.join(TEX, f"mcface_{kind}.png")
    im.resize((256, 256), Image.NEAREST).save(p)
    return p


def make_mc(name, loc=(0, 0, 0), skin=(0.78, 0.55, 0.4), shirt=(0.2, 0.55, 0.85), pants=(0.15, 0.15, 0.4), hair=(0.18, 0.1, 0.06), face="smile", yaw=0, lean=0,
            arm_l=(0, 0, 0), arm_r=(0, 0, 0), leg_l=(0, 0, 0), leg_r=(0, 0, 0), armor=None, armor_color=(0.3, 0.9, 1.0), head_rot=(0, 0, 0), eye=(255, 255, 255), pupil=(70, 50, 140)):
    """Blocky 8x8x8 head, 8x12x4 body, 4x12x4 limbs (1 pixel = 0.25). armor: None or 'glow' adds a bright enchanted shell over every part."""
    root = _pivot(name + "_root", loc)
    flat = lambda n, c, r=0.85: mat(f"{name}_{n}", c, r)
    skin_m, shirt_m, pants_m, hair_m = flat("skin", skin), flat("shirt", shirt), flat("pants", pants), flat("hair", hair)
    body = _pivot(name + "_body", (0, 0, 0), root)
    body.rotation_euler = (math.radians(lean), 0, math.radians(yaw))
    def part(n, size, loc_, m, parent, shell=False):
        o = _box(n, size, loc_, m, 0.0, 1, parent)
        for mod in list(o.modifiers):
            o.modifiers.remove(mod)
        for p_ in o.data.polygons:
            p_.use_smooth = False
        return o
    shell_m = mat(name + "_shell", armor_color, 0.22, 0.55, Emission_Color=armor_color, Emission_Strength=0.18) if armor else None
    trim_m = mat(name + "_trim", tuple(min(1, v * 1.3 + 0.1) for v in armor_color), 0.15, 0.7, Emission_Color=armor_color, Emission_Strength=0.5) if armor else None
    part(name + "_torso", (2.0, 1.0, 3.0), (0, 0, 3.0), shirt_m, body)
    for side, rot in ((-1, leg_l), (1, leg_r)):
        hp = _pivot(f"{name}_hip{side}", (0.5 * side, 0, 1.5), body)
        hp.rotation_euler = tuple(math.radians(v) for v in rot)
        part(f"{name}_leg{side}", (1.0, 1.0, 3.0), (0, 0, -1.5), pants_m, hp)
        if shell_m:
            part(f"{name}_boot{side}", (1.12, 1.12, 1.0), (0, 0, -2.5), shell_m, hp)
            part(f"{name}_greave{side}", (1.1, 1.1, 1.4), (0, 0, -0.7), shell_m, hp)
    for side, rot in ((-1, arm_l), (1, arm_r)):
        sh = _pivot(f"{name}_shoulder{side}", (1.5 * side, 0, 4.5), body)
        sh.rotation_euler = tuple(math.radians(v) for v in rot)
        part(f"{name}_sleeve{side}", (1.0, 1.0, 1.5), (0, 0, -0.75), shirt_m, sh)
        part(f"{name}_arm{side}", (1.0, 1.0, 1.5), (0, 0, -2.25), skin_m, sh)
        if shell_m:
            part(f"{name}_pad{side}", (1.35, 1.35, 0.7), (0.12 * side, 0, 0.05), shell_m, sh)
            part(f"{name}_padtrim{side}", (1.25, 1.25, 0.15), (0.12 * side, 0, 0.45), trim_m, sh)
            part(f"{name}_gaunt{side}", (1.12, 1.12, 1.0), (0, 0, -2.5), shell_m, sh)
    if shell_m:
        part(name + "_chestsh", (2.16, 1.16, 2.1), (0, 0, 3.6), shell_m, body)
        part(name + "_chesttrim", (0.5, 1.2, 1.7), (0, 0, 3.6), trim_m, body)
        part(name + "_belt", (2.2, 1.2, 0.35), (0, 0, 2.2), trim_m, body)
    hd = _pivot(name + "_head", (0, 0, 4.5), body)
    hd.rotation_euler = tuple(math.radians(v) for v in head_rot)
    part(name + "_skull", (2.0, 2.0, 2.0), (0, 0, 1.0), skin_m, hd)
    part(name + "_hairtop", (2.1, 2.1, 0.6), (0, 0.05, 1.95), hair_m, hd)
    part(name + "_hairback", (2.1, 0.5, 1.3), (0, 0.95, 1.2), hair_m, hd)
    _decal(name + "_face", mc_face_png(face, eye, pupil), (2.0, 2.0), (0, -1.01, 1.0), hd, rough=0.9, interp="Closest")
    if shell_m:
        part(name + "_helmtop", (2.24, 2.24, 0.75), (0, 0, 2.05), shell_m, hd)
        part(name + "_helmband", (2.28, 2.28, 0.18), (0, 0, 1.62), trim_m, hd)
        part(name + "_helmback", (2.24, 0.6, 1.8), (0, 0.85, 1.1), shell_m, hd)
        for sx in (-1, 1):
            part(f"{name}_helmside{sx}", (0.3, 2.0, 1.55), (1.05 * sx, 0, 1.2), shell_m, hd)
        part(name + "_crest", (0.35, 1.8, 0.55), (0, 0, 2.55), trim_m, hd)
    return root


def sword(name, loc=(0, 0, 0), rot=(0, 0, 0), color=(0.55, 0.9, 1.0), scale=1.0, gem=(1.0, 0.2, 0.5)):
    """A big hero sword standing on its own (for loot reveals)."""
    root = _pivot(name + "_root", loc)
    root.rotation_euler = tuple(math.radians(v) for v in rot)
    root.scale = (scale, scale, scale)
    blade = mat(name + "_blade", color, 0.12, 0.9, Emission_Color=color, Emission_Strength=0.6)
    gold = mat(name + "_gold", (1.0, 0.72, 0.15), 0.22, 1.0)
    gemm = mat(name + "_gem", gem, 0.1, 0.0, Emission_Color=gem, Emission_Strength=1.2)
    _box(name + "_blade", (1.0, 0.3, 5.0), (0, 0, 3.0), blade, 0.08, 4, root)
    _box(name + "_tip", (0.7, 0.26, 0.9), (0, 0, 5.75), blade, 0.1, 4, root)
    _box(name + "_fuller", (0.22, 0.34, 4.2), (0, -0.02, 2.9), mat(name + "_f", tuple(v * 0.55 for v in color), 0.3, 0.6), 0.03, 3, root)
    _box(name + "_guard", (2.6, 0.55, 0.5), (0, 0, 0.45), gold, 0.12, 4, root)
    _box(name + "_hilt", (0.5, 0.5, 1.6), (0, 0, -0.5), mat(name + "_wrap", (0.25, 0.1, 0.35), 0.5), 0.1, 4, root)
    _box(name + "_pommel", (0.9, 0.9, 0.5), (0, 0, -1.5), gold, 0.18, 4, root)
    _box(name + "_gem", (0.5, 0.18, 0.5), (0, -0.3, 0.45), gemm, 0.1, 3, root)
    return root
