"""Static, evidence-linked head revision page and native cross-section plot."""
from pathlib import Path
import sys,json,shutil,subprocess,hashlib,os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root=Path(sys.argv[1]);work=root/'head-surface-refinement';trial=work/'candidate-03'
out=root/'delivery-head-surface-v3';out.mkdir(exist_ok=True)
old=root/'delivery-door-face-v2'
imagecli=Path('C:/Users/user/.codex/skills/image-tools/scripts/image_tools.py')
reference=Path(json.loads(Path(__file__).with_name('face_regions.json').read_text())['reference'])
for p in (trial/'inspection').iterdir():shutil.copy2(p,out/p.name)
shutil.copy2(work/'baseline-check.json',out/'surface-baseline.json')
shutil.copy2(old/'face-region-metrics.json',out/'face-region-baseline.json')
shutil.copy2(old/'door-interface.step',out/'door-interface.step')
shutil.copy2(Path('C:/Users/user/Pictures/Screenshots/屏幕截图 2026-11-05 144823.png'),out/'user-crown-feedback.png')
for crop,coords in [('face',(240,360,700,980)),('crown',(245,360,680,610)),('mouth',(335,790,590,935))]:
    paths=[]
    for label,path in [('reference',reference),('before',old/'region-photo11.png'),('after',trial/'photo11.png')]:
        dest=out/f'{crop}-{label}.png';x0,y0,x1,y1=coords
        subprocess.run([sys.executable,str(imagecli),'crop',str(path),str(dest),'--left',str(x0),'--top',str(y0),'--right',str(x1),'--bottom',str(y1)],check=True,capture_output=True)
        paths.append(dest)
    subprocess.run([sys.executable,str(imagecli),'concat',str(out/f'{crop}-comparison.png'),*[str(p) for p in paths],'--direction','horizontal','--gap','16'],check=True,capture_output=True)

sections=json.loads((out/'surface-sections.json').read_text())['samples']
fig,axes=plt.subplots(1,2,figsize=(12,4.6),layout='constrained')
for name,col in [('visor','#4c5965'),('eye_L','#b27c06'),('eye_R','#b27c06')]:
    s=sections[name];x=[p['x'] for p in s]
    axes[0].fill_between(x,[p['front_y'] for p in s],[p['back_y'] for p in s],color=col,alpha=.7,label=name)
axes[0].set(title='Actual mesh section at eye height z=14.2 mm',xlabel='Head X (mm)',ylabel='Depth Y (mm)')
axes[0].invert_yaxis();axes[0].legend();axes[0].grid(alpha=.2)
s=sections['face'];axes[1].plot([-p['front_y'] for p in s],[p['z'] for p in s],color='#526e85',lw=2)
axes[1].set(title='Actual centre lip section x=-0.41 mm',xlabel='Forward projection -Y (mm)',ylabel='Head Z (mm)',ylim=(4.8,8.4))
axes[1].grid(alpha=.2);fig.savefig(out/'surface-sections.png',dpi=160);plt.close(fig)

metrics=json.loads((trial/'metrics.json').read_text());base=json.loads((old/'face-region-metrics.json').read_text())
labels={'helmet':'头盔含冠饰','badge':'额头徽章','goggles':'护目镜','eye_left':'左眼','eye_right':'右眼','silver_face':'露出的银色脸面','nose':'鼻部','mouth':'嘴缝','face_outline':'脸部外轮廓（单列）'}
rows=''.join(f'<tr><td>{labels[k]}</td><td>{base["regions"][k]["iou"]:.3f}</td><td>{v["iou"]:.3f}</td></tr>' for k,v in metrics['regions'].items())
audit=json.loads((out/'motion-audit.json').read_text());door=json.loads((out/'door-check.json').read_text())
surface=json.loads((out/'surface-check.json').read_text())
assert surface['eyes_pass'] and surface['attachments_pass'] and audit['failed_frames']==0 and door['failed_samples']==0
page=f'''<!doctype html><meta charset="utf-8"><title>红色烈车 · 头雕表面修订</title>
<style>body{{font:17px/1.7 system-ui;background:#14202a;color:#e9eef1;max-width:1280px;margin:40px auto;padding:0 24px}}h1,h2{{font-weight:650}}p{{max-width:1000px}}img{{max-width:100%;border-radius:8px}}.pair{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}a{{color:#75d2ed}}table{{border-collapse:collapse;width:700px;max-width:100%}}td,th{{padding:8px 18px;border-bottom:1px solid #405060;text-align:left}}small{{color:#a9beca}}</style>
<h1>红色烈车 · 嘴唇、冠饰与透明眼罩</h1>
<p>本轮只交静态图与可编辑模型。嘴部保留连续脸面，补出薄上唇、宽下唇面和收拢的嘴角；冠饰改用有削角、凹槽和回折面的实体；凸点与斜方块按头盔实测表面贴合。眼睛顺着镜片曲率后退，增加用户指定的琥珀色弱发光。</p>
<p><a href="head-study.blend">独立头雕</a> · <a href="red-ressha.blend">完整烈车</a> · <a href="surface-check.json">实际间隙与嵌合记录</a> · <a href="door-interface.step">沿用的 CAD 关节接口</a></p>
<h2>相同相机：原件 / 上一版 / 本轮</h2><img src="face-comparison.png">
<p>相机与人工标注保持不变。八区域均值 {base['mean_feature_iou']:.3f} → {metrics['mean_feature_iou']:.3f}；这些分数衡量照片上的区域重合。嘴缝分数不包含嘴唇起伏，立体修形由下方近景、灰模与实际截面另行检查。</p>
<table><tr><th>区域</th><th>上一版</th><th>本轮</th></tr>{rows}</table>
<h2>嘴唇的面与嘴角</h2><img src="mouth-comparison.png"><div class="pair"><img src="mouth-close.png"><img src="mouth-clay.png"></div>
<p>上唇最高增量 0.10 mm，下唇平面最高 0.19 mm，属于近似建模单位。起伏直接位于同一闭合脸部网格上；没有独立圆管。近景使用额外检查柔光，区域比较图沿用原灯光。</p>
<h2>冠饰、凹槽和贴合</h2><img src="crown-comparison.png"><div class="pair"><img src="crown-close.png"><img src="crown-clay.png"></div>
<p>旧凸点和斜方块底部离头盔约 1.14 / 1.25 mm；本轮改成随曲面变化的底面，凸点埋入 0.10 mm，斜方块基底名义埋入 0.22 mm。冠饰与中央顶饰有实际支承重叠；局部嵌入是固定装饰的构造安排。</p>
<h2>眼睛与镜片</h2><div class="pair"><img src="photo11-lit.png"><img src="visor-removed.png"></div><img src="surface-sections.png">
<p>旧版左右眼各检测到 36 组三角面交叉，最小深度间隙约 -0.92 mm。本轮为 0 组，采样最小深度间隙 0.38 mm。实际眼罩仍是独立闭合透明壳；发光只改变可见度。</p>
<h2>装回同一辆车</h2><div class="pair"><img src="folded-hero.png"><img src="folded-front.png"></div>
<p>新头雕重跑 81 个门片姿态和整车 200 帧检查，所列配对未发现表面交叉；正面脸部可见比例 1.0。头部之外 1418 个对象的网格、材质分配与位置未变。CAD 黑臂、销轴、槽口参数未改，复用已验证的 405 项离散测量。</p>
<p><a href="surface-baseline.json">旧表面检查</a> · <a href="door-check.json">新门片检查</a> · <a href="motion-audit.json">整车检查</a> · <a href="revision-scope.json">修改范围</a> · <a href="harness-index.json">Harness 修订</a></p>
<small>人工边界约有 5 px 不确定性；检查涵盖所记录的离散姿态。原图中的磨损、光照与塑料表面不作为本轮几何分数。隐藏轴位延续视频推定尺寸。</small>'''
(out/'index.html').write_text(page,encoding='utf8')
# Explicit reuse proof for unchanged CAD sources.
prior=json.loads((old/'source-hashes.json').read_text());proof={}
for name in ('door_mechanism.py','cad_door_carriers.py'):
    current=hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    proof[name]={'sha256':current,'unchanged':current==prior[name]}
assert all(v['unchanged'] for v in proof.values())
(out/'cad-evidence-reuse.json').write_text(json.dumps({'sources':proof,'cad_revision':3,'check_count':405},indent=2))
import re
missing=[name for name in re.findall(r'(?:src|href)="([^"]+)"',page) if not (out/name).is_file()]
if missing:raise RuntimeError(f'Missing review assets: {missing}')
from mechharness.runtime import Runtime
rt=Runtime(root);idx=json.loads((out/'harness-index.json').read_text())
for file in out.iterdir():
    if file.is_file() and file.suffix in ('.html','.png','.json','.step'):
        rt.store.record_artifact(idx['project_id'],idx['revision'],file.suffix[1:],str(file),{'sha256':hashlib.sha256(file.read_bytes()).hexdigest()})
rt.store.record_state(idx['project_id'],idx['revision'],'static_head_delivery',{'page':str(out/'index.html'),'video':'deferred by user','candidate':'head-surface-refinement/candidate-03'})
rt.store.put_task(idx['project_id'],'head-surface-refinement',{'status':'complete','revision':idx['revision'],'scope':'lips, crown, conforming attachments, eye/visor separation and amber illumination','evidence':str(out/'index.html')})
print(json.dumps({'review':str(out/'index.html'),'mean_feature_iou':metrics['mean_feature_iou']}))
