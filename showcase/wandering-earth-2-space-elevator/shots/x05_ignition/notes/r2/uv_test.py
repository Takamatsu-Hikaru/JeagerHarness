import sys; sys.path.insert(0,r"D:\Craft\projects\shot-replica")
import bpy, sr, os
HERE=os.path.dirname(os.path.abspath(__file__))
sc=sr.scene.reset(None,587,587)
sc.render.resolution_x=320; sc.render.resolution_y=200; sc.render.resolution_percentage=100
cam=sr.cam.make("cam", lens=50)
sr.cam.set_keys(cam,[{"f":587,"loc":(0,-20,0),"look":(0,0,0)}])
for coords in ("UV","Generated"):
    ob=sr.proj.quad_at("q_"+coords,cam,587,[(0,0),(320,0),(320,200),(0,200)],10.0)
    m=bpy.data.materials.new("m_"+coords); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
    o=nt.nodes.new("ShaderNodeOutputMaterial"); e=nt.nodes.new("ShaderNodeEmission")
    tc=nt.nodes.new("ShaderNodeTexCoord"); s=nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs[coords],s.inputs[0])
    r=nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color=(1,0,0,1)   # low value red
    r.color_ramp.elements[1].color=(0,0,1,1)   # high value blue
    nt.links.new(s.outputs["X"],r.inputs[0])
    nt.links.new(r.outputs[0],e.inputs[0]); nt.links.new(e.outputs[0],o.inputs["Surface"])
    ob.data.materials.append(m)
    ob.location.x = 8 if coords=="Generated" else -8
sc.render.filepath=os.path.join(HERE,"dbg","uvtest.png"); bpy.ops.render.render(write_still=True)
print("done")
