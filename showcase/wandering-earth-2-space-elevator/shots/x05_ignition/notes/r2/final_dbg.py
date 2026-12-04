import os, sys
sys.path.insert(0, r"D:\Craft\projects\shot-replica")
import bpy, sr
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
groups = [g.strip() for g in (argv[0] if argv else "").split(",") if g.strip()]
tag = argv[1] if len(argv) > 1 else "dbg"
HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
sr.scene.quality("final")
for ob in sc.objects:
    n = ob.name.lower()
    for g in groups:
        if g in n or (g == "light" and ob.type == 'LIGHT'):
            ob.hide_render = True
            break
sc.frame_set(587)
sc.render.filepath = os.path.join(HERE, "dbg", f"{tag}_0587.png")
bpy.ops.render.render(write_still=True)
print("done")
