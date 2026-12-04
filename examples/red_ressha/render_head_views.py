"""Additional real geometry views for the user's under-chin references."""
from pathlib import Path
import sys,argparse,json
import bpy
from mathutils import Vector
BASE=Path(__file__).parent
sys.path.insert(0,str(BASE.parents[1]/'src/mechharness'))
from blender_native_edit import preview

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--samples',type=int,default=64);p.add_argument('--workbench',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
    root=bpy.data.objects['HEAD_sculpture'];mat=root.matrix_world.copy()
    pos=lambda xyz:list(mat@Vector(xyz))
    spec={'blend_path':bpy.data.filepath,'camera_path':json.loads((BASE/'head_reference_projection.json').read_text())['camera_path'],
          'output_dir':str(a.out),'samples':a.samples,'denoise':False,'threads':4,'clay':True,'hide_in_clay':['smoke transparent curved goggles'],
          'auxiliary_views':[{'name':'low_front_clay','position':pos((0,-100,-18)),'target':pos((0,-9,14)),'lens':60,'size':800},
                             {'name':'low_oblique_clay','position':pos((45,-95,-12)),'target':pos((0,-9,14)),'lens':65,'size':800}]}
    if a.workbench:
        from blender_worker import _load_camera,_setup_camera
        _,w,h,f,p,r,t=_load_camera(spec);cam=_setup_camera(w,h,f,p,r,t)
        scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.render.resolution_percentage=100
        scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.image_settings.file_format='PNG'
        shade=scene.display.shading;shade.light='STUDIO';shade.color_type='SINGLE';shade.single_color=(.62,.62,.62)
        shade.show_shadows=True;shade.show_cavity=True;shade.cavity_type='BOTH';shade.curvature_ridge_factor=1.3;shade.curvature_valley_factor=1.3
        scene.display.render_aa='16';bpy.data.objects['smoke transparent curved goggles'].hide_render=True
        paths=[]
        for v in [{'name':'front_clay'},*spec['auxiliary_views']]:
            if 'position' in v:
                cam.location=v['position'];cam.rotation_euler=(Vector(v['target'])-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=v['lens'];cam.data.sensor_width=36;cam.data.shift_x=cam.data.shift_y=0
                scene.render.resolution_x=scene.render.resolution_y=v['size']
            path=a.out/(v['name']+'.png');scene.render.filepath=str(path);bpy.ops.render.render(write_still=True);paths.append(str(path))
        r={'engine':'Workbench studio clay','source':bpy.data.filepath,'images':paths,'scope':'geometry review only; no optical/material acceptance'}
    else:r=preview(spec)
    (a.out/'views.json').write_text(json.dumps(r,indent=2))
if __name__=='__main__':main()
