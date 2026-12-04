"""Package the local face revision without replacing the previous animation delivery."""
from pathlib import Path
import argparse, json, shutil, html

p=argparse.ArgumentParser();p.add_argument('root',type=Path)
a=p.parse_args();root=a.root;out=root/'delivery-face-refined';detail=root/'face-detail'
for source,name in [(detail/'reference-face-3x.png','reference-face.png'),
                    (detail/'baseline-face-3x.png','before-face.png'),
                    (detail/'accepted/face-3x.png','after-face.png'),
                    (detail/'face-comparison.png','face-comparison.png')]:
    shutil.copy2(source,out/name)
baseline=json.loads((out/'face-detail-baseline.json').read_text())
final=json.loads((out/'face-detail-metrics.json').read_text())
preserve=json.loads((out/'face-preservation.json').read_text())
motion=json.loads((out/'motion-audit.json').read_text())
front=json.loads((out/'front-bounds.json').read_text())
idx=json.loads((out/'harness-index.json').read_text())
rows=''
for key,label in [('nose','鼻梁与鼻尖'),('mouth','嘴部凹缝')]:
    b=baseline['features'][key];f=final['features'][key]
    rows+=f'<tr><td>{label}</td><td>{b["iou"]:.3f} → <b>{f["iou"]:.3f}</b></td><td>{b["symmetric_boundary_distance_px"]:.2f} → <b>{f["symmetric_boundary_distance_px"]:.2f} px</b></td></tr>'
def card(src,title,desc=''):
    return f'<figure><a href="{src}"><img src="{src}" alt="{html.escape(title)}" loading="lazy"></a><figcaption><b>{html.escape(title)}</b><p>{html.escape(desc)}</p></figcaption></figure>'
page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>红色烈车 · 鼻口修形对照</title><style>
*{box-sizing:border-box}body{margin:0;background:#111419;color:#e9edf1;font:16px/1.75 "Segoe UI","Microsoft YaHei",sans-serif}main{max-width:1380px;margin:auto;padding:45px 26px 70px}header{border-top:4px solid #e13d39;padding-top:24px}small,.muted{color:#a9b4c0}h1{font-size:clamp(27px,4vw,46px);line-height:1.25;margin:10px 0 20px}h2{font-size:24px;margin:34px 0 16px}p{margin:8px 0 16px}a{color:#91c9ed}nav{display:flex;flex-wrap:wrap;gap:12px;margin:22px 0}nav a{padding:8px 16px;border:1px solid #465361;border-radius:7px;text-decoration:none}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}.pair{grid-template-columns:repeat(2,1fr)}figure{margin:0;background:#1b2129;border:1px solid #303b47;border-radius:9px;overflow:hidden}img{display:block;width:100%;height:auto;background:#080b10}figcaption{padding:13px 17px}figcaption p{font-size:14px;color:#b4bfca;margin:3px 0}table{width:100%;border-collapse:collapse;margin:20px 0}td,th{text-align:left;padding:13px;border-bottom:1px solid #3a444f}th{color:#aab7c3}b{color:#fff}.note{border-left:3px solid #d34d47;padding:12px 18px;background:#1c232c}.facts{display:flex;gap:24px;flex-wrap:wrap;margin:20px 0}.facts span{padding:10px 16px;background:#1b232c;border-radius:7px}@media(max-width:700px){.grid,.pair{grid-template-columns:1fr}main{padding:24px 16px}td,th{padding:8px;font-size:14px}}
</style><main><header><small>RED RESSHA / LOCAL SCULPT REVISION</small><h1>鼻子收窄，嘴部改为薄凹缝</h1><p>按原头雕固定视角复查：缩窄鼻梁与鼻尖，保留平面折角；去掉圆鼓的下唇，把嘴角与细凹缝写进连续脸部网格。</p></header>
<nav><a href="red-ressha.blend">整车 Blender · 含变形时间轴</a><a href="head-study.blend">独立头雕 Blender</a><a href="face-detail-metrics.json">局部测量</a><a href="face-preservation.json">保护区域复查</a></nav>
<p class="muted">整车第 1 帧是直车，第 200 帧是折叠并展开头部。本次文件已接入修正后的脸部。上一版 MP4 保存在原 delivery 目录，本页展示本轮模型与图像。</p>
<h2>同一照片相机，相同裁剪范围</h2><div class="grid">'''
page+=card('reference-face.png','实物参考','照片 11 的原始局部，保留透视与光照。')
page+=card('before-face.png','修改前','鼻部影响区域太宽；唇线圆鼓。')
page+=card('after-face.png','修改后','窄鼻梁、较小鼻尖、薄凹缝与小平面转折。')
page+='</div><table><tr><th>特征</th><th>局部 IoU · 越高越好</th><th>对称边界距离 · 越低越好</th></tr>'+rows+'</table>'
page+='''<p class="note">这些数值衡量手工标注的可见鼻部浮雕与嘴缝区域，标注边界约有 5 px 不确定性。模型 mask 来自实际网格的局部起伏区域投影，鼻部阈值 0.20、嘴缝阈值 0.06 建模毫米。相机、标注和阈值在候选比较中固定。嘴缝 IoU 仍为约 0.49，嘴角范围和厚度还有差异；本表不作为整张脸的综合相似度。</p>'''
page+='<div class="grid pair">'+card('detail-nose-mask-overlay.png','鼻部区域叠加','红：参考独有；青：模型独有；绿：交集。')+card('detail-mouth-mask-overlay.png','嘴缝区域叠加','同一标注、同一相机；保留剩余偏差。')+'</div>'
page+='<h2>检查几何和保护区域</h2><div class="grid">'+card('head-front.png','正面材质')+card('detail-clay-hero.png','去眼罩的灰模','鼻口凹凸由实际几何形成。')+card('head-side.png','侧面体积')+'</div>'
page+=f'<div class="facts"><span>外轮廓 IoU <b>0.883</b></span><span>保护边界位移 <b>{preserve["protected_boundary_max_displacement_mm"]:.0f} mm</b></span><span>本轮只改 <b>脸部网格</b></span></div>'
page+='<p>第一候选的嘴缝偏高，局部 IoU 反而下降，已拒绝。修正嘴缝高度与折角后，保护项复查发现上缘附着点被带动 0.8 建模毫米；恢复该区域后收下当前版本。头盔、护目镜、侧片、外边界和机械接口保持原样。</p>'
page+='<h2>接回同一套整车与关节</h2><div class="grid pair">'+card('folded-front.png','头部位于胸甲上方')+card('folded-hero.png','折叠状态')+'</div>'
page+=f'<p>指定 11 组部件对 × {motion["frame_count"]} 个姿态：{motion["failed_frames"]} 个姿态发现三角面交叉。固定正面检查中，整车脸部可见面积 / 仅头部面积 = {front["frontal_face_visibility"]["ratio"]:.3f}。运动复查为离散网格交叉检查；CAD 轴孔试件沿用已有检查。</p>'
page+=f'<p class="muted">Mechanical Store: {idx["project_id"]} / revision {idx["revision"]} · 原生部件树、关节轨迹、源文件哈希和局部检测已登记。完整记录：<a href="harness-index.json">harness-index.json</a>。</p></main></html>'
if (out/'transformation.mp4').is_file():
    page=page.replace('上一版 MP4 保存在原 delivery 目录，本页展示本轮模型与图像。',
        '下方视频从本轮整车文件重新渲染，20 秒慢放，附动作阶段名称。')
    page=page.replace('<h2>同一照片相机，相同裁剪范围</h2>',
        '<h2>整车与完整变形</h2><video controls playsinline preload="metadata" poster="model-states.png" style="width:100%;max-height:80vh;background:#080b10" src="transformation.mp4"></video>'
        '<p><a href="transformation.mp4">打开变形视频</a> · <a href="model-states.png">直车 / 折叠形态</a></p>'
        '<h2>同一照片相机，相同裁剪范围</h2>')
(out/'index.html').write_text(page,encoding='utf8')
# Check every page link against actual files; visual verification uses the source renders.
import re
links=set(re.findall(r'(?:href|src)="([^"]+)"',page))
missing=[name for name in links if not (out/name).is_file()]
if missing:raise FileNotFoundError(missing)
print(json.dumps({'page':str(out/'index.html'),'assets_checked':len(links),'missing':missing},ensure_ascii=False))
