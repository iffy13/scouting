import sys
sys.argv=["x","draft"]
exec(open("knight.py").read().replace('C.render("knight")','pass'))
import bpy
for o in bpy.context.scene.objects:
    print(o.name,o.type,tuple(round(v,1) for v in o.location),tuple(round(v,1) for v in o.dimensions))
