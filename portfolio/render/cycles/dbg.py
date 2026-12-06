import sys
sys.argv=["x","draft"]
exec(open("serum.py").read().replace('C.render("serum")','pass'))
import bpy
for o in bpy.context.scene.objects: print(o.name,o.type,tuple(round(v,1) for v in o.location),o.hide_render,len(o.data.polygons) if o.type=="MESH" else "")
print(bpy.context.scene.camera, bpy.context.scene.camera.data.clip_end, bpy.context.scene.camera.data.lens)
