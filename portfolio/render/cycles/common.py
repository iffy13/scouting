"""Shared helpers for the Cycles (ray traced) samples. Run a scene with:  /path/to/venv/bin/python serum.py [draft|final]

Needs the `bpy` pip package (Blender as a Python module, needs Python 3.13 for bpy 5.x). Renders on the CPU with the OpenImageDenoise denoiser.
"""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out_cycles")
MODE = sys.argv[1] if len(sys.argv) > 1 else "draft"
SIZE, SAMPLES = {"draft": ((640, 360), 24), "final": ((1920, 1080), 192)}[MODE]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 14
    s.cycles.glossy_bounces = 8
    s.cycles.transmission_bounces = 12
    s.cycles.transparent_max_bounces = 12
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.cycles.sample_clamp_indirect = 8
    s.render.resolution_x, s.render.resolution_y = SIZE
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_depth = "16" if MODE == "final" else "8"
    s.view_settings.view_transform = "Khronos PBR Neutral"   # keeps product colours true (AgX washes oranges and golds to peach)
    return s


def world(top=(0.9, 0.9, 0.92), bottom=(0.5, 0.5, 0.55), strength=0.6):
    w = bpy.data.worlds.new("W")
    bpy.context.scene.world = w
    w.use_nodes = True
    n = w.node_tree.nodes
    l = w.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputWorld")
    bg = n.new("ShaderNodeBackground")
    ramp = n.new("ShaderNodeValToRGB")
    coord = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    mp = n.new("ShaderNodeMapRange")
    l.new(coord.outputs["Generated"], sep.inputs[0])
    l.new(sep.outputs["Z"], mp.inputs["Value"])
    l.new(mp.outputs["Result"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (*bottom, 1)
    ramp.color_ramp.elements[1].color = (*top, 1)
    l.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    l.new(bg.outputs["Background"], out.inputs["Surface"])


def mat(name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        k = k.replace("_", " ")
        if k in b.inputs:
            sock = b.inputs[k]
            if isinstance(v, tuple):
                sock.default_value = v if sock.type == "VECTOR" else (*v, 1)
            else:
                sock.default_value = v
    return m


def glass(name, color=(1, 1, 1), rough=0.0, ior=1.47, absorb=None, density=0.0):
    m = mat(name, color, rough, **{"Transmission Weight": 1.0, "IOR": ior})
    if absorb is not None:
        n = m.node_tree.nodes
        v = n.new("ShaderNodeVolumeAbsorption")
        v.inputs["Color"].default_value = (*absorb, 1)
        v.inputs["Density"].default_value = density
        m.node_tree.links.new(v.outputs["Volume"], n["Material Output"].inputs["Volume"])
    return m


def lathe(name, profile, steps=96, material=None, smooth=True, solidify=0.0, loc=(0, 0, 0)):
    """Revolve a profile [(radius, height), ...] about Z. Optional solidify gives glass a real wall thickness."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in profile]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=steps)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if solidify:
        md = ob.modifiers.new("solid", "SOLIDIFY")
        md.thickness = solidify
        md.offset = -1
    if material:
        ob.data.materials.append(material)
    return ob


def rounded(r, z, rad, n=8):
    """Quarter-circle corner points for profiles: from (r - rad, z) round to (r, z + rad)."""
    return [(r - rad + rad * math.sin(i / n * math.pi / 2), z + rad - rad * math.cos(i / n * math.pi / 2)) for i in range(n + 1)]


def cyc(width=40, depth_back=14, curve=3.0, name="cyc", material=None, z=0):
    """A seamless backdrop: floor that curves up into a wall (infinity cove)."""
    pts = [(-depth_back, 0)]
    pts += [(-curve + curve * math.sin(i / 12 * math.pi / 2) - 0.0, curve - curve * math.cos(i / 12 * math.pi / 2)) for i in range(13)]
    prof = [(-depth_back, 12)] + [(-depth_back, 0)][:0]
    # floor from front (y=+30) back to the cove, then up the wall
    P = [(-30, 0), (0, 0)]
    P += [(curve * math.sin(i / 14 * math.pi / 2), curve - curve * math.cos(i / 14 * math.pi / 2)) for i in range(1, 15)]
    P += [(curve, 14)]
    bm = bmesh.new()
    rows = [(bm.verts.new((-width / 2, y, h)), bm.verts.new((width / 2, y, h))) for y, h in P]
    for a, b in zip(rows[:-1], rows[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location.z = z
    if material:
        ob.data.materials.append(material)
    return ob


def area(name, loc, target, size, power, color=(1, 1, 1), shape="RECTANGLE", sy=None):
    d = bpy.data.lights.new(name, "AREA")
    d.shape = shape
    d.size = size
    if shape == "RECTANGLE":
        d.size_y = sy or size
    d.energy = power
    d.color = color
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_camera = False   # lights light the scene but never show up as bright panels in the shot
    ob.location = loc
    direction = Vector(target) - Vector(loc)
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return ob


def camera(loc, target, lens=85, fstop=None, focus=None, sensor=36):
    c = bpy.data.cameras.new("cam")
    c.lens = lens
    c.sensor_width = sensor
    ob = bpy.data.objects.new("cam", c)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    if fstop:
        c.dof.use_dof = True
        c.dof.aperture_fstop = fstop
        c.dof.focus_distance = focus or (Vector(target) - Vector(loc)).length
    return ob


def render(name):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.abspath(os.path.join(OUT, f"{name}_{MODE}.png"))
    bpy.context.scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    print("wrote", p)
    return p


def wrap_label(name, path, R, z0, z1, span_deg, loc=(0, 0, 0), alpha=False, rough=0.55):
    """A printed label wrapped round a cylinder, facing -Y (toward the camera). alpha=True lets a transparent png print directly on the surface."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    N, span = 48, math.radians(span_deg)
    cols = []
    for i in range(N + 1):
        th = -span / 2 + span * i / N
        cols.append((bm.verts.new((R * math.sin(th), -R * math.cos(th), z0)), bm.verts.new((R * math.sin(th), -R * math.cos(th), z1))))
    for i in range(N):
        f = bm.faces.new((cols[i][0], cols[i + 1][0], cols[i + 1][1], cols[i][1]))
        for lp, (u, v) in zip(f.loops, [(i / N, 0), ((i + 1) / N, 0), ((i + 1) / N, 1), (i / N, 1)]):
            lp[uv].uv = (u, v)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    m = mat(name, (1, 1, 1), rough)
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    b = m.node_tree.nodes["Principled BSDF"]
    m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    if alpha:
        m.node_tree.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    ob.data.materials.append(m)
    ob.location = loc
    return ob
