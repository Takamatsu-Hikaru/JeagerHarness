"""Read-only semantic cage projection for reference-led nose proportion review."""
from pathlib import Path
import argparse, json, sys, hashlib

def export(a):
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    base=Path(__file__).parent
    sys.path.insert(0,str(base.parents[1]/'src/mechharness'))
    from blender_worker import _load_camera,_setup_camera
    camera=json.loads((base/'head_reference_projection.json').read_text())['camera_path']
    _,w,h,f,p,r,t=_load_camera({'camera_path':camera});cam=_setup_camera(w,h,f,p,r,t)
    scene=bpy.context.scene;scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.render.resolution_percentage=100;scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
    bpy.context.view_layer.update();obj=bpy.data.objects['FACE_continuous_cast_sculpt']
    labels=json.loads(obj['control_rows']);rows=[]
    def project(v):
        q=world_to_camera_view(bpy.context.scene,cam,obj.matrix_world@v)
        return [q.x*w,(1-q.y)*h]
    for row in range(12,19):
        points=[]
        for col in range(7):
            v=obj.data.vertices[row*7+col].co.copy()
            left=Vector((-v.x,v.y,v.z))
            points.append({'column':col,'local':list(v),'left_px':project(left),'right_px':project(v),
                           'width_local_mm':2*v.x,'width_px':abs(project(v)[0]-project(left)[0])})
        rows.append({'name':labels[row],'index':row,'points':points})
    result={'blend':bpy.data.filepath,'sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
            'camera':camera,'image_size':[w,h],'rows':rows,
            'scope':'Authored cage front crest is column 2, lateral slope foot column 3. These are projected control guides, not a measured photographic boundary or the exact subdivided silhouette.'}
    a.out.mkdir(parents=True,exist_ok=True);(a.out/'cage-projection.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps([{'row':r['name'],'front_width_mm':r['points'][2]['width_local_mm'],'front_width_px':r['points'][2]['width_px'],'y':r['points'][2]['right_px'][1]} for r in rows],indent=2))

def plot(a):
    from PIL import Image,ImageDraw,ImageFont
    data=json.loads((a.out/'cage-projection.json').read_text())
    ref=Path('D:/Temp/codex-clipboard-32459e61-76d3-446a-b0fd-8e72f0749932.jpg')
    render=Path(a.render)
    bounds=(405,730,530,845);scale=4;pw=500;ph=460;header=82;footer=190
    canvas=Image.new('RGB',(pw*3+32,header+ph+footer),(20,25,33));draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18);small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',15)
    for k,(path,title) in enumerate([(ref,'原图：可见边界 + 10 px 网格'),(render/'reference_view.png','当前模型：同相机、同缩放'),(render/'clay_reference.png','去镜片：实际控制网格投影')]):
        ox=8+k*(pw+8);image=Image.open(path).convert('RGB').crop(bounds).resize((pw,ph),Image.Resampling.LANCZOS)
        canvas.paste(image,(ox,header));draw.text((ox,12),title,font=font,fill='white')
        def pt(xy):return(ox+(xy[0]-bounds[0])*scale,header+(xy[1]-bounds[1])*scale)
        for x in range(410,530,10):
            if x%20==0:draw.text((pt((x,730))[0]-12,53),str(x),font=small,fill='#a8c9dd')
            draw.line([pt((x,730)),pt((x,845))],fill='#4e6574',width=1)
        for y in range(740,845,10):draw.line([pt((405,y)),pt((530,y))],fill='#4e6574',width=1)
        if k==0:
            # Interpretation of visible planar edges, not an automatic depth estimate.
            # Four pixels per endpoint are deliberately retained as uncertainty.
            for y,x0,x1 in [(784,447,483),(810,448,484)]:
                draw.line([pt((x0,y)),pt((x1,y))],fill='#86ffab',width=3)
                for x in (x0,x1):draw.line([pt((x,y-3)),pt((x,y+3))],fill='#86ffab',width=3)
            draw.text((ox+12,header+20),'上段受镜片遮挡',font=font,fill='#ffc976')
        if k==2:
            rows=data['rows']
            for col,color in [(0,'#f5e6a6'),(2,'#ffac5d'),(3,'#d49bff')]:
                for side in ('left_px','right_px'):
                    line=[pt(r['points'][col][side]) for r in rows]
                    draw.line(line,fill=color,width=3)
                    for xy in line:
                        if header<=xy[1]<header+ph:draw.ellipse((xy[0]-3,xy[1]-3,xy[0]+3,xy[1]+3),fill=color)
            for r in rows:
                q=r['points'][2];draw.line([pt(q['left_px']),pt(q['right_px'])],fill='#ffac5d',width=2)
    lines=[
      '绿色：原图可见鼻前面，约 36 px；两侧各约 ±4 px 的人工判读范围。上端遮挡处不外推。',
      '橙色：模型鼻前面折边；紫色：鼻侧斜面坡脚。它们是控制线，不能冒充细分后实际轮廓。',
      '模型鼻前面：鼻端 1.92 → 上端 2.84（+48%）；再接眼窝过渡排为 3.70（+93%）。',
      '问题在上段外扩和宽侧坡。仅向前推鼻子不改变横向比例。三栏未分别拉伸或局部配准。'
    ]
    for i,line in enumerate(lines):draw.text((12,header+ph+14+38*i),line,font=font,fill='#e3e8ef')
    canvas.save(a.out/'nose-grid-comparison.png')
    measurements={'reference':{'method':'manual visible plane-edge interpretation','image':str(ref),'samples':[{'y':784,'x':[447,483],'width_px':36},{'y':810,'x':[448,484],'width_px':36}],'endpoint_uncertainty_px':4,'upper_occluded_bridge':'unknown'},
      'model_control_front_width_mm':{r['name']:r['points'][2]['width_local_mm'] for r in data['rows']},
      'model_control_slope_foot_width_mm':{r['name']:r['points'][3]['width_local_mm'] for r in data['rows']},
      'scope':'Local authoring mm are not measured toy dimensions. Pixel observations have perspective, visor refraction, shadow and manual-edge uncertainty; no ground-truth depth claim.'}
    (a.out/'measurements.json').write_text(json.dumps(measurements,ensure_ascii=False,indent=2),encoding='utf-8')
    print(a.out/'nose-grid-comparison.png')

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--plot',action='store_true');p.add_argument('--render')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]);(plot if a.plot else export)(a)

if __name__=='__main__':main()
