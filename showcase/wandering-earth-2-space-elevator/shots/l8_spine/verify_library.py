"""Compare the evaluated in-shot library geometry with the saved shot after turntable changes."""
import sys; sys.path.insert(0, r"D:\Craft\projects\shot-replica"); import sr
import re
import bpy
import numpy as np

sc=bpy.context.scene
original=next(c for c in sc.collection.children if c.get("sr_asset")=="spine")
with bpy.data.libraries.load(sr.asset.path_of("spine"),link=False) as (src,dst):
    dst.collections=["spine"]
current=dst.collections[0]
sc.collection.children.link(current)

def meshes(coll):
    return {re.sub(r"\.\d{3}$","",o.name):o for o in coll.all_objects if o.type=="MESH"}

saved, library=meshes(original), meshes(current)
assert saved.keys()==library.keys(), "Mesh list differs"
largest=0.; visible_count=0
for frame in range(2805,2985):
    sc.frame_set(frame)
    for name,a in saved.items():
        b=library[name]
        assert a.hide_render==b.hide_render, (frame,name,"visibility")
        if a.hide_render: continue
        assert len(a.data.vertices)==len(b.data.vertices), (name,"topology")
        visible_count+=1
        delta=np.abs(np.asarray(a.matrix_world)-np.asarray(b.matrix_world)).max()
        largest=max(largest,delta)
        if delta>.0005:raise RuntimeError((frame,name,delta))
print(f"Verified {visible_count} visible mesh poses over all 180 frames. Largest transform difference {largest:.7f}.")
