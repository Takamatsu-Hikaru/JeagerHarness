"""Offline review page for the actual native artifacts."""
from pathlib import Path
import sys,json,shutil
root=Path(sys.argv[1]);out=root/'delivery'
audit=json.loads((out/'motion-audit.json').read_text());index=json.loads((out/'harness-index.json').read_text())
page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>红色烈车 · 模型与变形</title>
<style>*{box-sizing:border-box}body{margin:0;background:#10151b;color:#e9edf1;font:16px/1.7 "Segoe UI","Microsoft Yahei",sans-serif}main{max-width:1260px;margin:auto;padding:44px 28px}h1{font-size:42px;margin:8px 0}h2{font-size:25px;margin:48px 0 16px}p,figcaption{color:#b8c4d0}a{color:#a9d4ff}nav,.tabs{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}nav a,button{border:1px solid #384450;padding:9px 16px;border-radius:6px;background:#1b242d;color:#e9edf1;text-decoration:none;cursor:pointer}img,video{max-width:100%;display:block;border-radius:8px;background:#171d24}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:22px}figure{margin:0}figcaption{font-size:14px;margin:9px 0 18px}.headview{width:100%;max-height:740px;object-fit:contain}.badge{border-left:3px solid #ec384b;padding:10px 20px;background:#1c252e;margin:24px 0}footer{margin-top:48px;border-top:1px solid #34404c;padding-top:20px;color:#9ca9b6;font-size:13px}@media(max-width:700px){.grid{grid-template-columns:1fr}h1{font-size:31px}main{padding:24px 16px}}</style>
<main><small style="color:#ff6971;letter-spacing:.15em">NATIVE BLENDER · REFERENCE-LED RECONSTRUCTION</small><h1>红色烈车</h1><p>可编辑头雕、壳体浮雕和共用连接。整车与变形使用同一批零件；比例优先，底盘和内部支撑按可见运动做近似建模。</p>
<nav><a href="red-ressha.blend">整车 .blend</a><a href="head-study.blend">独立头雕 .blend</a><a href="#motion">完整变形</a><a href="REFERENCE_DECISIONS.md">参考与修订记录</a></nav>
<div class="grid"><figure><img src="head-front.png"><figcaption>红色头盔，完整银色脸与独立烟黑透明眼罩。</figcaption></figure><figure><img src="folded-hero.png"><figcaption>车头内置共用轴，前车组与头部载板均保留实际连接。</figcaption></figure></div>
<h2>头雕：材质、体积与网格</h2><div class="tabs">HEAD_BUTTONS</div><img class="headview" id="headimg" src="head-hero.png"><p id="headlabel">斜侧材质</p>
<h2>头部与胸甲的遮挡</h2><div class="grid"><figure><img src="folded-front.png"><figcaption>固定正面检查：眼罩、鼻梁、嘴与蓝色下巴在胸甲上方露出。</figcaption></figure><figure><img src="head-crop_side_by_side.png"><figcaption>照片 11 与固定照片相机渲染。人工外轮廓 IoU 0.883，边界距离 14.77 px；不作为综合还原分数。</figcaption><img src="head-crop_overlay.png"><figcaption>同尺寸叠加，未做非等比拉伸。</figcaption></figure></div>
<h2 id="motion">完整变形</h2><video controls preload="metadata" poster="folded-hero.png" src="transformation.mp4"></video><p>10 秒，24 fps。前车组翻折 → 内置共用轴转动车头 → 后车折回 → 取出头部载板 → 转头 → 放到中段上方 → 打开门片。</p>
<h2>列车与浮雕</h2><img src="train-side.png"><p>直车侧面。各段壳体、管线、轮组和饰带为实际几何。</p><div class="grid">DETAILS</div>
<h2>检查与可追溯文件</h2><div class="badge">MOTION_RESULT</div><p>网格检测覆盖指定部件对的离散姿态。CAD 的 5 组接口 × 19 角度以原生实体测量，最小径向间隙约 0.05 mm；这是接口试件，不是全车实体装配认证。未做弹性卡扣和载荷验证。</p><nav>FILES</nav><footer>INDEX_NOTE。原始参考为用户 31 张照片、2 段视频，官方说明书作辅助。建模与渲染由本地 Blender 完成。</footer></main>
<script>function head(src,label){document.getElementById('headimg').src=src;document.getElementById('headlabel').textContent=label}</script></html>'''
buttons=[('head-front.png','正面材质'),('head-hero.png','斜侧材质'),('head-side.png','侧面深度'),('head-visor-removed.png','去掉眼罩后的完整银色脸'),('head-clay.png','斜侧灰模，隐藏眼罩以检查体积'),('head-wire.png','同一斜侧相机的实际控制网格')]
page=page.replace('HEAD_BUTTONS',''.join(f'''<button onclick="head('{src}','{label}')">{label}</button>''' for src,label in buttons))
details=[('locomotive-detail.png','车头材质与浮雕'),('locomotive-clay.png','同相机灰模：曲面、管线、倒角与凹凸'),('train-hero.png','整列车'),('folded-reverse.png','反面与收纳载板，内部底盘为近似结构')]
page=page.replace('DETAILS',''.join(f'<figure><img src="{src}"><figcaption>{label}</figcaption></figure>' for src,label in details))
files=[('motion-audit.json','网格运动检查'),('front-bounds.json','正面遮挡检查'),('cad-interface-check.json','CAD 接口检查'),('assembly-tree.json','部件树'),('joint-trajectory.json','关节轨迹'),('source-hashes.json','源码哈希'),('harness-index.json','Harness 索引')]
page=page.replace('FILES',''.join(f'<a href="{src}">{label}</a>' for src,label in files))
page=page.replace('MOTION_RESULT',f"{audit['frame_count']} 个姿态 × {len(audit['pairs'])} 组指定部件对；检测到交叉的帧数：{audit['failed_frames']}。")
page=page.replace('INDEX_NOTE',f"mechanical Store 项目 {index['project_id']}，版本 {index['revision']}；{index['objects']} 个原生对象")
(out/'index.html').write_text(page,encoding='utf8')
for name in ('README.md','REFERENCE_DECISIONS.md'):shutil.copy2(Path(__file__).with_name(name),out/name)
workflow=Path(__file__).resolve().parents[2]/'docs/VISUAL_RECONSTRUCTION_WORKFLOW.md'
shutil.copy2(workflow,out/workflow.name)
readme=(out/'README.md').read_text(encoding='utf8').replace('../../docs/VISUAL_RECONSTRUCTION_WORKFLOW.md','VISUAL_RECONSTRUCTION_WORKFLOW.md')
(out/'README.md').write_text(readme,encoding='utf8')
print(out/'index.html')
