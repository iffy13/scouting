import os, bpy, common as C
s = C.reset()
bpy.ops.import_scene.gltf(filepath=os.environ["MODEL"])
for i in bpy.data.images: print("IMG", i.name, i.size[:], i.source, i.packed_file is not None, i.colorspace_settings.name, i.alpha_mode)
m = bpy.data.materials[0]
for n in m.node_tree.nodes: print("NODE", n.type, [ (x.name, [l.from_node.type for l in x.links]) for x in n.inputs if x.is_linked])
