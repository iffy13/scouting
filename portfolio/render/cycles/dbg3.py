import os, bpy, common as C
s = C.reset()
bpy.ops.import_scene.gltf(filepath=os.environ["MODEL"])
for o in bpy.data.objects:
    print("OBJ", o.name, o.type, o.parent.name if o.parent else None, [m.type for m in o.modifiers], tuple(round(v,2) for v in o.dimensions))
    if o.type == "MESH":
        print("  attrs", [a.name for a in o.data.color_attributes], "mats", [m.name if m else None for m in o.data.materials], "uv", [u.name for u in o.data.uv_layers])
for m in bpy.data.materials:
    print("MAT", m.name, [n.type + ":" + (n.image.name if getattr(n, "image", None) else "") for n in m.node_tree.nodes])
print("ANIM", [(a.name, a.frame_range[:]) for a in bpy.data.actions])
