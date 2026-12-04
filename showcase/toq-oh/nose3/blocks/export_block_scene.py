"""Package block 1 (door zone, 0-29 %) as a workbench scene, clay only: export/scene_nose3_block1 in the main checkout."""
import json, shutil
from pathlib import Path
import numpy as np, trimesh
OUT=Path("D:/Craft/projects/toq-oh/export/scene_nose3_block1")
if OUT.exists(): shutil.rmtree(OUT)
(OUT/"meshes").mkdir(parents=True)
m=trimesh.load_mesh("D:/Temp/claude/door_block.stl")
parts=sorted(m.split(only_watertight=False),key=lambda p:p.bounds[0][0])
names=["nose_doors"]
pieces=[]
for p,n in zip(parts,names):
    p.export(OUT/"meshes"/f"{n}__clay.stl"); pieces.append(dict(name=n,material="clay",mesh=f"meshes/{n}__clay.stl"))
mats={"clay":{"color":[0.62,0.62,0.62],"metallic":0.0,"roughness":0.5}}
I=np.eye(4).ravel().tolist()
scene=dict(unit="mm",up="+Z",front="-Y",variant="nose3-block1",reflected=False,materials=mats,
           parts=[dict(id="block1",pieces=pieces)],joints=[],
           source=dict(cad="nose3/blocks/door_block.py (car section extruded 0-29 %, seam cut)"),
           warnings=["Block 1 only: door zone 0-29 % of the nose, straight extrusion of the car section; car side behind the seam cut away; seam arc top not yet tangent to the roof."])
(OUT/"scene.json").write_text(json.dumps(scene,indent=1),encoding="utf-8")
(OUT/"animation.json").write_text(json.dumps(dict(fps=30,frame_count=1,events=[{"name":"Block 1","frame":0}],tracks={"block1":[I]})),encoding="utf-8")
print("scene",OUT,len(pieces),"pieces",[round(float(p.volume),1) for p in parts])
