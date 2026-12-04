"""Review page with identical crops, exact metrics and current native motion."""
from pathlib import Path
import sys,json,shutil,subprocess,html
root=Path(sys.argv[1]);out=root/'delivery-door-face-v2';work=root/'door-face-refinement'
tool=Path('C:/Users/user/.codex/skills/image-tools/scripts/image_tools.py')
def crop(src,dst):
    subprocess.run([sys.executable,str(tool),'crop',str(src),str(dst),'--left','240','--top','360','--right','700','--bottom','980'],check=True,capture_output=True)
spec=json.loads(Path(__file__).with_name('face_regions.json').read_text())
crop(spec['reference'],out/'reference-face.png')
crop(root/'delivery-face-refined/head-photo11.png',out/'before-face.png')
crop(work/'candidate-04/photo11.png',out/'after-face.png')
subprocess.run([sys.executable,str(tool),'concat',str(out/'face-comparison.png'),str(out/'reference-face.png'),str(out/'before-face.png'),str(out/'after-face.png'),'--direction','horizontal','--gap','16'],check=True,capture_output=True)
before=json.loads((work/'baseline/metrics.json').read_text());after=json.loads((work/'candidate-04/metrics.json').read_text())
shutil.copy2(work/'baseline/metrics.json',out/'face-region-baseline.json')
shutil.copy2(work/'video/reference.json',out/'door-video-reference.json')
shutil.copy2(work/'video/sec-17.png',out/'reference-carrier.png')
shutil.copy2(work/'video/sec-31.png',out/'reference-open.png')
for p in (work/'door-check-final').glob('door-*.png'):shutil.copy2(p,out/p.name)
names={'helmet':'头盔外形（含银色冠饰）','badge':'额头徽章','goggles':'外置眼罩','eye_left':'左眼金色嵌件','eye_right':'右眼金色嵌件','silver_face':'露出的银色脸面','nose':'鼻部浮雕','mouth':'嘴缝','face_outline':'面部外轮廓（另列）'}
rows=''.join(f'<tr><td>{label}</td><td>{before["regions"][key]["iou"]:.3f}</td><td>{after["regions"][key]["iou"]:.3f}</td><td>{after["regions"][key]["boundary_px"]:.2f} px</td></tr>' for key,label in names.items())
checks=json.loads((out/'door-check.json').read_text());motion=json.loads((out/'motion-audit.json').read_text());front=json.loads((out/'front-bounds.json').read_text())
metric=after['mean_feature_iou'];index=json.loads((out/'harness-index.json').read_text())
cards=''.join(f'<figure><img src="{name}"><figcaption>{label}</figcaption></figure>' for name,label in [('reference-face.png','原照片'),('before-face.png','修改前'),('after-face.png','本轮结果')])
overlays=''.join(f'<figure><img src="region-{key}-overlay.png"><figcaption>{names[key]}</figcaption></figure>' for key in ['goggles','eye_right','silver_face','mouth'])
page=f'''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>红色烈车 · 门片机构与头雕</title>
<style>body{{margin:0;background:#f2f3f4;color:#242b33;font:16px/1.7 "Segoe UI","Microsoft YaHei",sans-serif}}main{{max-width:1180px;margin:auto;padding:40px 24px}}h1{{font-size:34px;line-height:1.3}}h2{{margin-top:48px}}.tag{{color:#b52638;font-weight:650;letter-spacing:.1em}}.lead{{font-size:20px;max-width:900px}}section{{background:white;padding:26px;border-radius:14px;margin:24px 0}}.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.two{{grid-template-columns:repeat(2,1fr)}}.four{{grid-template-columns:repeat(4,1fr)}}figure{{margin:0}}img,video{{width:100%;display:block;border-radius:8px;background:#20242a}}figcaption{{text-align:center;padding:8px}}a{{color:#a42136}}.links{{display:flex;gap:24px;flex-wrap:wrap}}table{{border-collapse:collapse;width:100%}}td,th{{padding:9px 15px;text-align:left;border-bottom:1px solid #e8e9eb}}.small{{color:#616971;font-size:14px}}.flow{{padding:18px;background:#f5f5f6;border-left:4px solid #c7263c}}@media(max-width:700px){{.grid,.two,.four{{grid-template-columns:1fr}}}}</style>
<main><div class="tag">RED RESSHA / NATIVE CAD + BLENDER</div><h1>黑色连接臂带门片转动，<br>头雕按局部区域逐项修正。</h1>
<p class="lead">八个局部特征平均 IoU：{before['mean_feature_iou']:.3f} → <b>{metric:.3f}</b>。同一照片、同一相机、同一人工标注；门片改用头盔内部的转轴与刚性连接臂。</p>
<div class="links"><a href="red-ressha.blend">完整可编辑模型</a><a href="head-study.blend">独立头雕</a><a href="transformation.mp4">20 秒完整变形</a><a href="door-motion.mp4">5 秒门片近景</a><a href="face-region-metrics.json">测量 JSON</a></div>
<section><h2>原图与本轮结果</h2><div class="grid">{cards}</div><p>收窄颊面和眉梁；调整眼罩下缘、眼睛位置与徽章开孔；嘴部保留薄凹缝，降低圆鼓下唇。银色脸面位于独立的烟黑透明眼罩后，灰色门片使用单独塑料材质。</p></section>
<section><h2>同一零件完成开合与整车变形</h2><div class="grid two"><figure><video controls loop preload="metadata" src="door-motion.mp4"></video><figcaption>分别打开左右门，再一起合拢</figcaption></figure><figure><video controls loop preload="metadata" src="transformation.mp4"></video><figcaption>同一模型完成全部姿态</figcaption></figure></div><p class="flow">视频逐帧参考 → CAD 连接臂 / 轴孔 / 横槽测量 → Blender 刚性连接树 → 门片扫掠 → 整车收纳与变形 → 固定相机局部修形 → 重新验证</p>
<p>黑色臂从红色头盔侧面的横槽伸出，与门片保持刚性连接。内部轴心按可见运动推定，未把遮住的销轴尺寸当成实测值。</p></section>
<section><h2>局部重合度与偏差</h2><table><tr><th>区域</th><th>修改前 IoU</th><th>本轮 IoU</th><th>本轮边界距离</th></tr>{rows}<tr><th>八项等权平均</th><td>{before['mean_feature_iou']:.3f}</td><th>{metric:.3f}</th><td>不含重复的面部外轮廓</td></tr></table>
<p class="small">照片 11，1024×1366，冻结相机；人工边界约有 5 px 不确定性。眼睛的几何位置 mask 暂时隐藏眼罩，透射外观另看材质图。此分数衡量这张照片上的区域重合，不能解释成整体 3D 还原百分比。</p>
<div class="grid four">{overlays}</div><p class="small">浅色：重合；绿色：参考中有而模型未覆盖；紫色：模型超出参考。候选失败与参数修改保存在 door-face-refinement。</p></section>
<section><h2>实际检查</h2><p>CAD：81 个姿态 × 5 组配对，405 项检查通过；轴孔径向间隙约 0.10 mm，横槽上下间隙约 0.30 mm。尺寸采用模型单位。</p><p>Blender：门片 {len(checks['samples'])} 个同步及非同步姿态，失败 {checks['failed_samples']}；整车 {motion['frame_count']} 帧 × {len(motion['pairs'])} 组配对，失败 {motion['failed_frames']}。同正面相机下，整车脸部可见面积 / 仅头部面积 = {front['frontal_face_visibility']['ratio']:.3f}。</p><p class="small">几何检查覆盖所列离散姿态与配对；未做连续碰撞或弹性卡扣力学。CAD 检查对象是实际连接臂、针轴和横槽局部包络，完整外观模型由 Blender 表示。</p><div class="grid two"><figure><img src="head-clay.png"><figcaption>实际网格灰模</figcaption></figure><figure><img src="head-wire.png"><figcaption>同版本网格线框</figcaption></figure></div></section>
<p class="small">Mechanical Store：{index['project_id']} / revision {index['revision']}。当前模型、树、轨迹和检查绑定同一版本。旧交付保留在 delivery-face-refined。</p></main></html>'''
(out/'index.html').write_text(page,encoding='utf8')
print(out/'index.html')
