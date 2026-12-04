# 外形复核

每个姿态先选不随候选重拟合的参考锚点。实拍按透视机位配准，检查锚点残差与未参与拟合的点。工程三视图使用同一原点、固定尺度和投影方向。当前普通 `render` 按内容自动取景，直接拿两张独立自动取景图对比会把一部分尺寸变化吸收掉。实拍尺度未知时，保留有意义的像素和同图相对比例。

| 方法 | 在 harness 中的用法 |
| --- | --- |
| 针孔配准 | 复用 `reference fit` 的固定焦距/相机及保留点残差。标定板多视角能约束内参和畸变，现有手持参考走项目自己的配准假设。[Zhang 相机标定原论文](https://www.microsoft.com/en-us/research/publication/a-flexible-new-technique-for-camera-calibration/) |
| 分区重合与边界 | 整体和零件在同一锁定画幅中对照。IoU 表示覆盖；双向轮廓最近距离的 P95、最大值和最差点连线定位局部偏差。橙色标缺位，青色标凸出。当前计算双向轮廓距离，Boundary IoU 论文是对边界敏感度取舍的依据。[Boundary IoU 原论文](https://openaccess.thecvf.com/content/CVPR2021/html/Cheng_Boundary_IoU_Improving_Object-Centric_Image_Segmentation_Evaluation_CVPR_2021_paper.html) · [欧氏距离变换原论文](https://theoryofcomputing.org/articles/v008a019/) |
| 关键点与轴向比值 | 点记录 `candidate − reference` 的 XY 方向与距离。比值选择两个有意义的标尺，例如「小臂终点低于保险杠的距离 ÷ 风挡宽度」。用同一个几何锚点定义所有候选。 |
| 3D Chamfer 与截面 | Chamfer 适用于已对齐的 3D 点集，等面积采样、统一尺度、分部件与法线或截面互查后才具可比性。单视角照片的隐藏深度按未知记录，先用第二视角和已知实体的关键截面缩小解空间。[Fan 等点集距离 §4.3](https://arxiv.org/pdf/1612.00603) |

## 输入与结果

`geometry_review(spec, output_dir)` 取同画幅、同姿态的遮罩，白色像素表示目标零件。每个视图可以有多个 `parts`，运行报告分别给每个零件的分数、缺位/多出像素、带符号宽高变化、两个方向的边界偏差和差异图。最大边界误差门槛取两方向中的较大值。`boundary_scope: "all"` 包含内孔边界，`"external"` 评估填充封闭内孔后的外缘。区域 IoU 与差异图始终使用原遮罩。

```json
{
  "views": [{
    "id": "front-closed",
    "parts": [{
      "id": "fender",
      "reference_mask_path": "D:/example/front-fender-reference.png",
      "candidate_mask_path": "D:/example/front-fender-candidate.png",
      "tolerances": {"min_iou": 0.85, "max_boundary_error_px": 5, "max_width_error_px": 2}
    }],
    "calibration": {"projection": "orthographic", "mm_per_px": 0.2, "evidence": "fixed CAD view, 5 px/mm"},
    "grid": {"step_mm": 2, "origin_px": [128, 108]}
  }]
}
```

对未标定照片可省略 `calibration`，使用 `grid.step_px`。毫米网格和投影尺寸要求明确的正交标定及来源，报告之外的真实三维深度仍由其他视角或剖面覆盖。像素门槛应据标注误差与决策所需精度设定。没有门槛的零件只记 `diagnostic`，观察到整块候选遮罩缺失时记失败。

`landmarks` 可以用于纯比例检查。每个点带 `id`、`reference:[x,y]`、`candidate:[x,y]`，可选 `tolerance_px`。`proportions` 中的 `numerator` 与 `denominator` 各指定两个点 ID，`numerator_axis`、`denominator_axis` 可选 `x`、`y` 或 `distance`。选择轴向时保留方向。透视照片的比值是投影比值。原图与模型可先用已知固定面统一像素尺度。

## 已复跑样件

在 `D:/Craft/repo` 运行。

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/geometric-fidelity/geometry_cases.py `
  --output 'D:/Craft/runtime/verification/geometric-fidelity' `
  --g1-landmarks 'D:/Craft/projects/optimus-g1-classic/evidence/arm-v4/front-arm-landmarks.json'
```

| 样件 | 检查结论 |
| --- | --- |
| 原生 CAD 轮拱，宽度收 0.2 mm | 正、右、顶三视图全通过。正面数字为 IoU 0.992、宽 −0.2 mm、最大轮廓偏差 1 px。 |
| 原生 CAD 轮拱，右端缩 5 mm | 右视通过，正面 IoU 0.790 达到样件门槛 0.75。正面和顶面的宽度及轮廓门槛均失败。最差偏差 25 px，差异图在右端呈橙色。 |
| G1 OP-11 与旧 V3 | 以存档实拍与同向渲染的标点，原件小臂壳末端低于保险杠下缘 0.2212 个风挡宽，旧 V3 为 0.0392。差值 −0.1820，触发本例 0.05 的诊断门槛。保留两张原图、标点出处与归一化方式，毫米尺度未知。 |
| 烈车 Photo 11 | 可加 `--ressha-compare 'D:/cadjeagerbench-runtime/red-ressha/validation/head-result.json'` 复用存档的相机与头部遮罩。IoU 与旧报告一致为 0.88048，候选外接宽比参考多 12 px，同时参考到候选的外缘 P95 偏差为 25.1 px。输出差异网格，保留 `diagnostic`。 |

运行目录保存 STEP、各姿态遮罩、输入和输出。轮拱是代表性原生实体试件，G1 为实际项目旧版的比例复查。下一轮应在固定相机中标出同一变形阶段的具体零件遮罩，并把定向偏差传回截面或轴座设计。

## 固定尺度与交付版 G1

CAD `observe` 的 `view` 可传入固定相机参数。默认简名继续提供自适应预览。固定相机返回世界基向量、画幅和毫米比例，几何超出画幅时返回错误。

```json
{"name":"front","center_mm":[0,0,0],"mm_per_px":0.5,"size_px":[800,600]}
```

`name` 也可由 `elev`、`azim` 替代。`up_world` 可显式设置画面朝上方向。CLI 使用 `observe --view-spec <JSON文件>`，MCP 直接传 `view` 对象。对 CAD／Blender 三角网格，可用同一投影器的 `rasterize_silhouette` 直接生成 `engineering geometry` 使用的前景遮罩。分部件遮罩是隔离投影，可测被邻件局部遮挡的形状。整场景遮罩是几何并集，透明材质仍计入几何。

在仓库根目录分别重开 G1 交付版两次，再比较实际求值的网格。下面的固定世界画幅是 G1 项目的毫米坐标约定。

```powershell
$out = 'D:/Craft/runtime/verification/jaeger-fixed-views'
$project = 'D:/Craft/projects/optimus-g1-classic'
$blender = 'C:/Program Files/Blender Foundation/Blender 4.5/blender.exe'
foreach ($sample in 'g1-blender','g1-repeat') {
  & $blender -b "$project/output/optimus-g1-classic.blend" --python-exit-code 1 --python methods/geometric-fidelity/export_blender_ortho_meshes.py -- --output "$out/$sample" --frames 1 185
  if ($LASTEXITCODE -ne 0) { throw 'Blender mesh evaluation failed' }
}
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/geometric-fidelity/g1_fixed_views.py --output $out --mesh-export "$out/g1-blender" --repeat-export "$out/g1-repeat" --photo-annotations "$project/evidence/arm-v4/front-arm-landmarks.json"
```

车形和人形各三视图通过复开一致性检查。把同一人形的左前臂求值网格向上平移 5 mm，正视和侧视失败，顶视通过。正视左前臂的最差轮廓点移动 20 px，宽高均未改变。这个反例检查的是定位与固定相机能力。OP-11 的腕端对比另存一张带原图的图板和量化结果。原件、旧 V3 和交付版的腕端下探分别为 0.2212、0.0392 和 0.0413 个风挡宽，交付版仍超出存档同一项 0.05 的归一化门槛。实拍缺少定标，这一项只报告正面投影比例。复开的侧视与顶视仍是模型间三视图测试，原件侧／顶匹配待独立照片或量测。

两张原件肩肘斜视可以继续使用之前按驾驶室窗角定下的透视机位。用同一个导出器重开交付版并导出第 84、61 帧，再运行 `g1_locked_arm_photo.py --output <输出目录> --mesh-export <导出目录> --arm-evidence <项目/evidence/arm-v4>`。脚本从实际求值的灯圈和肩徽位置投影到原照片，输出两张标点对照。两张历史机位的窗角残差分别约 20.4 px 和 14.7 px，姿态源于存档匹配，因此作为定位偏差的诊断，无通过门槛。
