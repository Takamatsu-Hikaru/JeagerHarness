# 外观件怎样验收

每个外观件至少交一张所属形态的正面参考。一个部件承担两种外形时，两种形态各量一次。先登记要保住的接口和量测目标，再定包络。表里的阈值是首轮建议，随任务在比较前锁定。

| 步骤 | 现有工具和动作 | 交付与判定 |
| --- | --- | --- |
| 1. 登记参考 | `reference(action="register")` 写归一化图、尺寸和哈希。 | 存原图、参考记录、形态和零件 ID。标出遮挡。至少有一个正面视图，涉及侧向厚度时补侧视或有尺度的原件数据。 |
| 2. 拟合并锁定相机 | `reference(action="fit")` 接收至少六组 3D/2D 对应点，3D 点须非共面。可给独立的 `holdout_world_points`、`holdout_image_points`。 | 选不会随雕形改变的基准点，比如轴心和固定接缝。报告拟合与留出 RMS、最差点。建议 RMS 均 ≤ 图像短边的 0.5%，最差点 ≤ 1%。只有共面点时补点或补校准数据。锁住相机、裁切和姿态。 |
| 3. 同相机渲染 | `refine(action="feedback", spec={"operation": "trial", …})` 用锁定相机做 Blender 前后预览。也可用 `refine(action="render")` 加 `camera_path` 和对应的 `.blend`，再用 `reference(action="compare")` 出并排与叠图。 | CAD 转 Blender 时核对同版、世界坐标和姿态。候选与参考保持同分辨率和像素框。冻结接口时也在同框投影包络与避让体，标出差出在哪侧。 |
| 4. 轮廓与比例 | `engineering(action="geometry")` 调用 `geometry_review`。为目标区域传入同框的 `reference_mask_path` 和 `candidate_mask_path`。用 `landmarks` 和 `proportions` 定义比例。 | 主轮廓 IoU ≥ 0.90，预先界定的小件 ≥ 0.85。比例表报参考值、候选值、差值和阈值，建议绝对差 ≤ 0.03，例如 0.24 到 0.27。量肢宽/身宽、肢长/身高、头宽/肩宽，固定截取位置。需要原始 IoU 时，`reference compare` 也可接收成对掩膜。 |
| 5. 厚度与起伏 | `engineering(action="geometry_3d")` 读取毫米尺度的 STEP、STL、OBJ 或 PLY。调用方先对齐两套几何，也可传入刚体变换。用 `parts[].sections` 在同一平面取轮廓。 | 同截面给基准和量测方向，从轮廓读出护目镜相对眉檐的凹入、嘴甲相对面壳的凸出，报告候选和参考的带符号深度。建议深度差 ≤ 0.3 mm 或参考深度的 15%，取较大值。截面 contour P95 可先用 0.5 mm，单独记录。纯正面照片只能给投影比例，深度目标缺证据时记 `not_checked` 并补参考。 |
| 6. 决定是否接收 | `refine(action="feedback")` 用 `begin/status/trial/review` 管理已接受基线、候选和决定。每次带同版量测报告、原图/修改前/候选图、泥模及深度相关视图。 | 必测指标通过且人确认剩余差异可接受时，记录 `accept`。指标超差或剩余差异不可接受时，记录 `reject` 并回到对应局部。人若调整验收目标，要另记依据并重跑受影响指标。外观通过后，装配包络和运动照原检查继续验。 |

建议先选超级头验证流程。交接中记录护目镜约凹入 0.4 mm，局部浮雕约 0.3–0.55 mm。护目镜凹入 ≥ 1.5 mm、嘴甲前突 1.5–2 mm 可作为试改目标，来源是交接建议。照片本身还需补定标深度。 [正面参考](<D:/Craft/projects/kabutack-demo3/references/crops/S_head_front_toy.jpg>) · [头雕交接](<D:/Craft/projects/kabutack-demo3/HANDOFF.md>)

## 模型和人的工作

- 视觉模型看量测后剩下的差异，例如眉檐与护目镜的遮挡关系、拳头形态、分色是否落在正确表面。可协助标掩膜和对应点，由工具计算数值。
- 人确认参考来源、可见性和设计取舍，处理多张参考互相冲突的地方，签收变更。轮廓、比例和深度都保留量测记录。

## 读代码后确认的缺口

- `reference` 有针孔拟合、留出误差和双掩膜 IoU。掩膜及对应点由调用方提供。`geometry_review` 已有 IoU、双向边界误差和比例表，要求调用方先对齐像素框。它接收调用方给定的正交尺度，透视图保留像素量和比例。项目层还需把掩膜、相机、渲染和几何版绑定起来。 [reference](../../../src/mechharness/reference.py) · [geometry_review](../../../src/mechharness/geometry_review.py)
- `geometry_3d` 要求成对几何，已有截面轮廓和距离。需要增加按基准和测线直接输出带符号的局部深度及阈值。单张照片无法提供缺失的 3D 参考。 [geometry_3d](../../../src/mechharness/geometry_3d.py)
- `feedback` 的基线是 Blender 文件，锁住了参考和相机。它会查编辑保护和文件完整性。试样中的 `compare` 调用未传掩膜，`review accept` 也未检查量测结果。先人工核对量测证据再记录决定，后续把同版量测结果接入接收条件。CAD 源变更要带同版预览，CAD 自身的接收记录仍待接入。侧视或剖视可用固定机位预览，像素深度图和深度阈值尚需接入。 [feedback](../../../src/mechharness/feedback.py) · [渲染入口](../../../src/mechharness/refine.py) · [固定辅助视角](../../../src/mechharness/blender_native_edit.py) · [工程动作路由](../../../src/mechharness/runtime.py)
