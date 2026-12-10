"""Hero + portrait renders of a finished character model (your GLB), lit like a studio character reveal.
   MODEL=/path/x.glb NAME=anime THEME=violet SHOT=hero|portrait W=1600 H=2000 /tmp/bpyenv/bin/python char_hero.py final
"""
import math, os
import bpy
import common as C

THEMES = {  # backdrop top, bottom, key, rim A, rim B
    "violet": ((0.20, 0.10, 0.34), (0.03, 0.02, 0.07), (1.0, 0.92, 0.85), (0.35, 0.55, 1.0), (1.0, 0.35, 0.65)),
    "teal":   ((0.05, 0.22, 0.26), (0.01, 0.04, 0.06), (1.0, 0.95, 0.88), (0.2, 0.9, 1.0), (1.0, 0.55, 0.2)),
    "ember":  ((0.30, 0.12, 0.05), (0.04, 0.015, 0.012), (1.0, 0.88, 0.72), (1.0, 0.5, 0.15), (0.3, 0.55, 1.0)),
    "slate":  ((0.12, 0.14, 0.2), (0.015, 0.018, 0.03), (1.0, 0.96, 0.9), (0.55, 0.7, 1.0), (1.0, 0.7, 0.45)),
    "rose":   ((0.32, 0.1, 0.18), (0.05, 0.015, 0.03), (1.0, 0.92, 0.9), (1.0, 0.4, 0.6), (0.4, 0.6, 1.0)),
}
MODEL = os.environ["MODEL"]; NAME = os.environ.get("NAME", "char"); TH = THEMES[os.environ.get("THEME", "slate")]
SHOT = os.environ.get("SHOT", "hero"); YAW = float(os.environ.get("YAW", "-24"))
s = C.reset()
if os.environ.get("W"):
    s.render.resolution_x, s.render.resolution_y = int(os.environ["W"]), int(os.environ["H"])
if os.environ.get("SAMPLES"):
    s.cycles.samples = int(os.environ["SAMPLES"])
C.world(TH[0], TH[1], 0.5)
s.view_settings.exposure = float(os.environ.get("EXP", "-0.2"))
bpy.ops.import_scene.gltf(filepath=MODEL)
from mathutils import Vector
HIDE = [h for h in os.environ.get("HIDE", "").split(",") if h]
for o in list(bpy.context.scene.objects):
    if o.name.split(".")[0] in HIDE:
        bpy.data.objects.remove(o)
root = bpy.data.objects.new("ROOT", None); bpy.context.collection.objects.link(root)
for o in list(bpy.context.scene.objects):
    if o.parent is None and o is not root:
        o.parent = root
bpy.context.view_layer.update()
def world_bbox():
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e18,) * 3); hi = Vector((-1e18,) * 3)
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            e = o.evaluated_get(dg)
            for c in e.bound_box:
                w = e.matrix_world @ Vector(c)
                lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
    return lo, hi
lo, hi = world_bbox()
sc = 5.0 / (hi.z - lo.z)
root.scale = (sc, sc, sc)
bpy.context.view_layer.update()
lo, hi = world_bbox()
root.location = (-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)
root.rotation_euler.z = math.radians(YAW)
for o in bpy.context.scene.objects:
    if o.type == "MESH":
        for p in o.data.polygons: p.use_smooth = True
# toon outline shells ("Borde" materials): only their back faces should show, as a dark outline
for m in bpy.data.materials:
    if m.name.startswith("Borde") and m.use_nodes:
        n, l = m.node_tree.nodes, m.node_tree.links
        for x in list(n): n.remove(x)
        out = n.new("ShaderNodeOutputMaterial"); mx = n.new("ShaderNodeMixShader"); tr = n.new("ShaderNodeBsdfTransparent"); df = n.new("ShaderNodeEmission"); g = n.new("ShaderNodeNewGeometry")
        df.inputs["Color"].default_value = (0.02, 0.012, 0.02, 1); df.inputs["Strength"].default_value = 1.0
        l.new(g.outputs["Backfacing"], mx.inputs["Fac"]); l.new(tr.outputs["BSDF"], mx.inputs[1]); l.new(tr.outputs["BSDF"], mx.inputs[2]); l.new(mx.outputs["Shader"], out.inputs["Surface"])
# floor: a dark glossy cyclorama so the character gets a soft reflection
floor = C.mat("floor", (0.02, 0.02, 0.026), 0.3, 0.0)
C.cyc(60, 14, 5.0, "cyc", floor, z=0)
c = TH[2]
C.area("key", (-5.5, -7.5, 7.5), (0, 0, 2.6), 4.5, 3000, c, sy=6)
C.area("fill", (6.5, -6, 3), (0, 0, 2.2), 5, 420, (0.8, 0.88, 1.0), sy=5)
C.area("rimR", (6.5, 5, 5.5), (0, 0, 2.8), 1.3, 5200, TH[3], sy=9)
C.area("rimL", (-6.5, 4.5, 5.5), (0, 0, 2.8), 1.3, 5200, TH[4], sy=9)
C.area("top", (0, -1, 11), (0, 0, 2.5), 3, 700, (1, 1, 1), sy=3)
for o in bpy.data.objects:
    if o.type == "LIGHT":
        o.visible_glossy = False
if SHOT == "hero":
    C.camera((2.8, -11.4, 2.7), (0, 0, 2.55), lens=60, fstop=8)
else:   # portrait: head and shoulders
    hz = float(os.environ.get("HEADZ", "4.15"))
    C.camera((1.7, -6.7, hz + 0.1), (0, 0, hz), lens=float(os.environ.get("LENS", "105")), fstop=3.2, focus=6.9)
if os.environ.get("ANIM"):   # turntable: a full turn on the spot, written as a numbered PNG sequence
    N = int(os.environ["ANIM"])
    s.frame_start, s.frame_end = 1, N
    root.rotation_euler.z = math.radians(YAW); root.keyframe_insert("rotation_euler", index=2, frame=1)
    root.rotation_euler.z = math.radians(YAW + 360); root.keyframe_insert("rotation_euler", index=2, frame=N + 1)
    fc = root.animation_data.action.fcurves if hasattr(root.animation_data.action, "fcurves") else None
    try:
        for f in fc: 
            for kp in f.keyframe_points: kp.interpolation = "LINEAR"
    except Exception: pass
    d = os.path.abspath(os.path.join(C.OUT, "turn_" + NAME)); os.makedirs(d, exist_ok=True)
    s.render.filepath = os.path.join(d, "f_")
    bpy.ops.render.render(animation=True)
    print("wrote", d)
else:
    C.render(NAME + "_" + SHOT)
