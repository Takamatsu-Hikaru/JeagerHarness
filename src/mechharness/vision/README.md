# `mechharness.vision`

| 工具 | 方向 | 一行用途 | CLI 例子 | 来源项目文件 | 不做什么 |
|---|---|---|---|---|---|
| `lines` | 图→代码 | 统一 2D 线文件读写、旧格式转换与双联图可视化（左叠图、右白底+图例） | `python -m mechharness.vision lines draw lines.json photo.jpg out.jpg` | `toq_tools/lineart.py`, `sr_tools/_lines.py`, `sr_tools/lines_draw.py` | 不自动识别语义类别，不接受词表外的未知 `kind` |
| `trace` | 图→代码 | 粗折线加密吸附（±5 px）、智能剪刀 livewire 与直线/样条清理 | `python -m mechharness.vision trace snap photo.jpg rough.json out.json` | `toq_nose_v2/trace.py`, `livewire.py`, `lwtrace.py` | 不跨过 5 px 外强行寻边，不做端到端无提示自动描线 |
| `sam` | 图→代码 | MobileSAM 点提示区域分割并提取平滑边界线 | `python -m mechharness.vision sam photo.jpg prompts.json --out-lines lines.json` | `toq_nose_v2/sam_regions.py`, `sam_lines.py` | 缺少模型或 `onnxruntime` 时不抛异常、不自动下载，返回 `not_checked` |
| `gridcrop` | 图→代码 | 带原图像素坐标网格的放大裁切，下方附梯度边缘图 | `python -m mechharness.vision gridcrop photo.jpg 100 100 500 400 out.jpg --zoom 1.5` | `toq_tools/gridcrop.py`, `toq_tools/lineart.py` | 不做透视矫正或尺寸换算 |
| `rectify` | 图→代码 | 2/3/≥4 点对拟合相似/仿射/单应变换，重采样正视图并画网格 | `python -m mechharness.vision rectify photo.jpg spec.json out.jpg --scale 10` | `toq_tools/blueprint.py` | 未给真实尺寸时不臆造毫米数，不做 3D 相机标定 |
| `multiview` | 图→代码 | 针孔相机投影/反投影、多视三角化与 pycolmap 稀疏重建薄封装 | `python -m mechharness.vision multiview triangulate cams.json obs.json out.json` | `toq_nose_v2/triang.py`, `sr_tools/sfm_scaffold.py`, `sr_lib/cam.py`, `sr_lib/proj.py` | 不做稠密 MVS 或 B 样条整皮曲面拟合 |
| `boards` | 对照 | 统一缩放、标签与白边的并排图、多组上下对照条、缩略图墙与百分比刻度尺对比板 | `python -m mechharness.vision boards ruler_compare ref.jpg ours.jpg 0 30 out.jpg` | `sr_tools/compare.py`, `ref_strip.py`, `toq_tools/compare.py`, `contact_sheet.py`, `toq_blocks/compare_block.py` | 不做像素分类评分，不做验收判定 |
| `glance` | 对照 | 眯眼大块差异、细化线稿叠加与具名线偏离/弯曲方向诊断 | `python -m mechharness.vision glance lines lines.json render.png --out diag.jpg` | `toq_nose_v2/glance.py`, `linecheck.py`, `lineviz.py` | 不返回 `pass`/`fail`，不作为验收闸门 |
| `render_views` | 代码→图 | 调 Blender 渲染固定视角灰模（正交/透视）和黑底纯灯光成品图 | `python -m mechharness.vision render_views clay model.stl out_dir --size 512,512` | `toq_blocks/render_block.py`, `toq_tools/_blender_ortho.py`, `_blender_beauty.py`, `beauty.py` | 不加天空环境、不加地面舞台、不修改源模型 |
| `scene_export` | 代码→图 | 网格或 `.blend`（复用 `scripts/blend_to_scene.py`）导出工作台场景包 | `python -m mechharness.vision scene_export model.blend out_scene` | `toq_blocks/export_block_scene.py`, `sr_tools/export_for_workbench.py`, `scripts/blend_to_scene.py` | 不重写 `blend_to_scene.py`，不烘焙形变动画 |
| `film/frames` | 图→代码 | 按帧号抽帧（优先 `FFMPEG` / PATH，缺失时自动退回 OpenCV） | `python -m mechharness.vision frames clip.mp4 out_frames --frames 0,10,20` | `sr_tools/ref_extract.py`, `sr_tools/_common.py` | 不做转码剪辑，不改原视频 |
| `film/continuity` | 对照 | 四项连续性检查：画面跳变、相机尖峰/CONSTANT 帧、挂相机实体与镜头内隐现跳变 | `python -m mechharness.vision continuity ours_dir ref_dir --blend scene.blend` | `sr_tools/continuity_check.py`, `sr_DESIGN_s14-16.md` §16 | 不改动原定阈值与镜头特效白名单，不自动修复 `.blend` |
| `film/grade` | 对照 | 分通道分位数单调 LUT 拟合、批量应用与复查对比表 | `python -m mechharness.vision grade fit ours_dir ref_dir grade.json --strength 0.8` | `sr_tools/grade_match.py`, `sr_tools/grade_review.py` | 不在场景线性合成器里改节点，不覆盖原始渲染图 |

**设计说明：** `glance` 的三类信号只用于快速定位“哪里不像”（如哪块明暗大块错位、哪条具名线缺失或弯曲方向相反），故意不返回 `pass`/`fail`，不能当作通过闸门。`rectify` 的测量网格默认以参考长度的百分比（`%`）为单位，避免在尚无标定实测尺度的阶段引入假精确的毫米数字；只有调用方明确提供真实尺寸（如 `--real-mm`）时才切换为毫米网格。`multiview` 明确不搬入原项目的 `model.py`/`base.py`，因为把复杂机械外观整体拟合成一张单一 B 样条皮在实践中已被证实是失败路线（会抹平分件缝、折边与硬特征），仅保留通用的针孔相机投影、多视三角化与 pycolmap SfM 封装。
