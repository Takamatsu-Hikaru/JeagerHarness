# 视觉复刻工具清单

2026-11-05 下部头盔收口新增：`examples/red_ressha/refine_lower_helmet.py` 提供连续截面壳体、共享红银材质边界及原生选排微调；`review_lower_helmet.py` 输出同相机、同裁切的原图/前/后网格对照。每次原生平移先把局部位移经物体世界矩阵转换，再核对编辑区实际幅度与保护区；检查同时覆盖连通性、非流形边和其他对象。实际接受版本及拒绝试验见 [下盔验收记录](../examples/red_ressha/LOWER_HELMET_ACCEPTANCE.md)。

2026-11-05 新增门片机构与整脸复查工具，实际代码和验收见 [本轮记录](../examples/red_ressha/DOOR_FACE_REFINEMENT.md)：共享 CAD / Blender 关节参数、真实连接臂与横槽、同步及非同步扫掠、冻结相机的分区 mask、部件范围保护和新视频交付。局部视觉度量现在分别报告眼罩、眼睛、银色脸面、鼻口、徽章与头盔，避免全头轮廓分数掩盖面部偏差。

任务 `visual-refinement-tools-20261104`。服务于红色烈车及后续复刻，沿用 [执行流程 v0.1](VISUAL_RECONSTRUCTION_WORKFLOW.md)。照片、编辑源文件、修改参数和复查结果保存在本机工作区。工具实现完成后，以本文的实际验收记录为准。

## 三个入口

| 入口 | 操作 | 需要什么 | 返回什么 |
| --- | --- | --- | --- |
| `reference` | `register`、`fit`、`compare` | 原照片；拟合时提供当前模型的三维对应点和照片上的像素点；对照时提供同尺寸渲染 | 参考记录、相机参数、对应点误差、并排图、叠图和局部对照 |
| `refine` | `inspect`、`move`、`render` | `.blend`、对象名；修形区域、位移、影响半径、保护顶点组；渲染用保存的相机 | 对象摘要、独立候选 `.blend`、可重跑编辑记录、实际位移、保护区检查及固定视角渲染 |
| `review_motion` | 对给定姿态逐项复查 | CAD 项目、关节输入序列、要检查的部件对和容差 | 当前版本的真实实体距离和交体积、失败姿态、完整复查记录 |

CLI 共用 `python -m mechharness --root <工作区>`。MCP 暴露相同的三个入口；新增入口在服务重启或客户端重连后发现。当前会话可直接调用 CLI。

## 照片怎样变成可重复的对照

照片可以直接登记，不要求拍摄时有相机文件。登记保存原图哈希及按 EXIF 方向整理的副本，所有像素点以整理后的副本为准。

先用当前模型的拐点、孔心等位置与照片上的对应位置估计相机。透视拟合至少需要六个非共面的对应点，可以提供初始相机或已知焦距；侧面同一平面上的一排点不能独立确定全部深度。点不足时继续使用照片作人工轮廓与比例对照，不伪造标定结果。

拟合采用针孔模型，记录焦距、旋转、平移、主点和每个点的像素残差。这个误差描述当前几何与照片的配准程度。模型比例、镜头畸变和标点误差都可能影响它；绝对尺寸需要真实尺度依据。

相机确定后，前后候选沿用同一份相机、输出尺寸和姿态。`compare` 不重新拟合，不自动拉伸图片。遮罩由调用方明确提供时才计算轮廓重合度；普通照片的亮暗差异留作观察，不直接充当还原质量分数。需要判断局部时，给两个画面使用同一个裁切框。

## 局部修形怎样执行

第一版提供带平滑衰减的局部推拉。操作在对象局部坐标中指定 `center`、`radius` 和 `delta`，可用 `region_group` 限定影响权重，用 `protect_group` 固定接口或已做对的区域。网格外的对象、对象变换及面连接关系保持不变。

每次从输入 `.blend` 生成独立候选，并保存输入哈希和编辑参数。执行后统计实际移动的顶点及保护区漂移。没有顶点受到影响时记录为无变化。候选是否更像，需要用原参考视角复查后决定；生成了候选不等于接受候选。

这个入口修改 Blender 网格。CAD 实体继续由它的原生定义维护；视觉网格的修改不会自动变成 CAD 尺寸变化。影响机械边界的修改需要同步更新对应几何再测。Lattice、雕刻笔刷、重拓扑可随实际建模需要再接入。

## 动作复查怎样执行

输入包含具体关节状态和部件对。每个状态先执行现有运动学，再对变换后的原生实体计算距离和交体积，按调用方给定的容差判断。结果绑定 CAD 项目版本，保留失败时刻、关节输入和部件对。

复查中的关节输入覆盖项目保存的默认输入；未指定的关节保留默认值。实际执行的完整输入写入证据。默认输入或关系变化会使旧检查失效，每次重跑另存证据文件。

中途干涉需要把中间姿态纳入采样。第一版的覆盖范围是指定的离散姿态；连接切换、弹性卡扣、连续碰撞和受力行为仍按实际实现范围另测。接触允许量按明确的部件对给定，工具不会整体忽略邻件碰撞。

## 当前验收记录

2026-11-05：Windows 本机完整测试集 130 项通过，包含真实 Blender 4.5.4、原生 OpenCascade 几何和 MCP stdio 调用。实现使用已有 Claude Code／DeepSeek，主控进行了代码复查和独立 CLI 实测。

随后补测默认关节输入变化：修复部分输入复查时默认姿态丢失的问题，新增旧证据失效与重复运行保留证据的回归检查；受影响的运动复查和 runtime 测试 11 项通过。

| 验收项 | 实际结果 |
| --- | --- |
| 局部修形 | 独立曲面样例移动 611 个顶点，保护边缘漂移为 0；原 `.blend` 哈希不变，候选可重新打开 |
| 固定相机 | 原生 Blender 投影与保存参数最大误差约 0.00005 px；拟合相机后的独立保留点投影误差约 0.00008 px。这是合成样例的接口验证，不是实物照片还原精度 |
| 渲染条件 | 覆盖源场景半尺寸、非方形像素和裁切等设置；输出恢复指定相机的完整尺寸 |
| 对照 | 原生并排图、局部裁切和透明叠图；透明区保持原照片，尺寸不同直接报错；登记后的参考被更改时拒绝沿用旧记录 |
| 动作复查 | 两端无碰撞、中间交叠 1000 mm³ 的真实实体样例返回中途失败；未知关节和部件返回错误 |
| MCP／CLI | 新服务发现三个入口；实际登记、比较和原生 MCP 图片返回通过；CLI 完成建模文件修形、相机拟合、渲染和比较 |
| 烈车参考 | 用户首批 14 张照片已登记；后续头雕 photo11 相机已拟合并冻结，见 runtime 的 `validation/head-registration.json` |

（以下为历史路径，旧环境不再作为活动工作区，仅用于追溯）独立验收产物位于 `D:/cadjeagerbench-runtime/visual-tools-demo/`，包括 `acceptance.json`、`reference-acceptance.json` 和候选文件路径。烈车参考索引位于 `D:/cadjeagerbench-runtime/red-ressha/references.json`。原始运行日志与生成文件不进入 Git。

## 调用示例

把请求保存为 JSON 文件后运行，避免命令行转义影响参数：

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' -m mechharness --root 'D:/Craft/runtime/workspaces/red-ressha' reference --action register --spec 'D:/path/register.json'
& 'D:/Craft/runtime/venv/Scripts/python.exe' -m mechharness --root 'D:/Craft/runtime/workspaces/red-ressha' refine --action move --spec 'D:/path/move.json'
& 'D:/Craft/runtime/venv/Scripts/python.exe' -m mechharness --root 'D:/Craft/runtime/workspaces/red-ressha' review-motion --project-id red-ressha --inputs 'D:/path/poses.json' --checks 'D:/path/pairs.json'
```

`move.json` 示例，单位是对应 Blender 对象的局部坐标单位：

```json
{
  "blend_path": "D:/path/model.blend",
  "object_name": "shell",
  "center": [0, 0, 0.35],
  "radius": 1.6,
  "delta": [0, 0, 0.42],
  "protect_group": "mounting_border"
}
```

## 头雕表面检查补充（2026-11-05）

| 工具 | 输入与用途 | 已有实际证据 |
|---|---|---|
| `examples/red_ressha/check_head_surfaces.py` | 原生头雕 → 眼睛与眼罩的表面交叉、深度间隙、固定装饰支承 | 识别旧版左右眼各 36 组交叉及悬空凸点；新版间隙 0.38 mm，0 组交叉 |
| `head_surface_details.py` | 实际评估后的壳面 → 贴合基底、埋底凸点、折面冠饰与真实凹槽 | 固定装饰有支承重叠，门片扫掠另检 |
| `render_surface_inspection.py` | 原生文件 → 补光近景、灰模、去眼罩、实际网格截面 | 嘴唇和镜片深度另于照片 IoU 检查 |
| `make_surface_review.py` | 接受候选与检查 → 静态对照页、截面图、artifact 索引 | 本轮不生成视频，细节见 `examples/red_ressha/HEAD_SURFACE_REFINEMENT.md` |

## 原生编辑与短反馈会话（v0.2）

外观量测接收条件见 [超级头对照方法](../methods/appearance-gate/README.md)。在 `begin` 声明
`required_metrics`，在 `review` 用 `measurement_path` 指定 JSON。报告的
`candidate_sha256` 必须匹配当前试改候选，`metrics` 以指标名为键，每个通过指标须有
`status: "pass"` 和有限数值 `value`，跨度可用数值数组。可在 `sources` 提供
报告依赖的 `path` 和 `sha256`，复查时逐项核对。接收记录保留报告哈希和必测指标读数。
缺测、超差或没有声明必测项时，只有提供 `override: {"name": "…", "reason": "…"}` 才可接收。
记录的 `acceptance` 为 `override`，量测仍保留原判定。拒绝试改可直接记录。

2026-11-05。实现：`src/mechharness/blender_native_edit.py`、`feedback.py`。CLI、Runtime、MCP 共用 `refine`。新增动作 `edit`、`preview`、`feedback`；原有 `move` 保持兼容。`move` 是自写平滑衰减位移，下面的 `edit` 则实际执行 Blender 原生操作。

| 操作 | 底层实际行为 | 支持与边界 |
|---|---|---|
| `edit / proportional_translate` | Edit Mode 中 `bpy.ops.transform.translate(use_proportional_edit=True)` | 选择现有顶点、连接距离衰减、局部单位的半径/位移；保护点隐藏排除。非均匀物体缩放需先处理 |
| `edit / smooth_vertices` | `bpy.ops.mesh.vertices_smooth` | 原生顶点平滑，指定选区、强度、次数、X/Y/Z 开关；可只调深度而保持正面坐标 |
| `edit / lattice` | 原生 Lattice 数据与 LATTICE 修改器 | 显式控制笼、分辨率、控制点位移和受影响组；修改器与笼子保留，可在 Blender 中继续编辑 |
| `preview` | 一个 Blender 进程内渲染固定参考相机、可去遮挡灰模和辅助视角 | 保存每张图及相机、模型哈希。参考图像尺寸不变；侧面镜头使用独立的 36 mm 传感器设置 |
| `feedback` | 持久化的 begin/trial/review/status 会话 | 锁参考、相机、当前基线；自动前后预览与原图对照；未复查候选不自动接续 |

原生编辑的 selection 支持 `indices`、`group`、`bounds`、`nearest` 四选一；`region` 进一步限定允许范围；`protect_group` 固定边界。网格连接保持不变。对候选实际评估后的顶点检查位移、保护区和范围外漂移，并对其他网格的坐标/面连接/世界变换作哈希核对。拓扑改变的修改器、Shape Keys 暂不支持这一稳定顶点对应路径。

### 会话顺序

1. `begin`：输入 `blend_path`、`reference_path`、`camera_path`、局部 `crop=[x,y,width,height]`、`preview` 配置。`guides` 可提供来自原图的稀疏折线（`points`、`label`、`color`）；同一参考线叠在三栏上，用于观察偏差。它不是自动识别出的模型拓扑。
2. `trial`：提供 `session_path`、`expected_revision`、四项 intent 和 edit 操作。工具从当前已复查文件编辑，返回原图/修改前/候选三栏、灰模、辅助视角、保护记录和待审 ID。首次生成前后预览，之后复用同基线、同版本工具的预览。
3. `review`：看过实际图片后，提供 `trial_id`、`decision=accept/reject` 和四项 observations。接受时推进当前文件；拒绝时保持基线。更换基线后，旧基线的其他候选标为 superseded。工具核对预览和模型哈希，阻止旧 revision、失效证据和无变化候选被接受。
4. `status`：中断后恢复入口，返回当前文件、待审候选、最近决定。文件和会话使用短期排他锁，避免同时写入。

`intent` 必填：`reference_observation`、`target_change`、`protect`、`acceptance`。

`observations` 必填：`reference_comparison`、`depth_and_neighbors`、`protection`、`next_step`。这是执行者的视觉判断记录，工具不把填写文字当作自动验证过的相似度。

MCP 的 trial 直接返回原生图片内容（对照、灰模、辅助视角），不要求 agent 每轮只拿路径再找图片。工具说明变化后需在新服务进程/客户端重连中发现；本轮通过独立任务级 stdio MCP 验证，不改全局配置。

### 原生局部编辑示例

```json
{
  "object_name": "FACE_continuous_cast_sculpt",
  "operation": "proportional_translate",
  "selection": {"nearest": [-0.12, -12.4, 13.0]},
  "region": {"bounds": [[-3, -15, 10.5], [3, -8, 15.5]]},
  "protect_group": "silhouette_and_mounts",
  "radius": 2.5,
  "delta": [0, 0.35, 0],
  "connected": true
}
```

这是 `trial.edit` 的内容；直接调用 `edit` 时再提供 `blend_path`。位移和半径采用物体局部单位，头雕当前为建模毫米。保护区和硬选区边界可能影响过渡，必须看灰模，不能只验“没有越界”。

### 当前能力边界

2026-11-05 嘴角外侧填补已获用户局部接受：细分工作网格上，以干净颊面边界及切向建立临时桥接面，使用原生 Shrinkwrap PROJECT 填沟、压脊并接顺边界。实际脚本、参数、版本哈希及失败路径见 [嘴角填平接受记录](../examples/red_ressha/MOUTH_CORNER_FILL_ACCEPTANCE.md)。这是项目级操作，尚未封装为通用 MCP action；不能声称使用了 GUI 雕刻笔刷。

- 原生比例编辑、平滑、Lattice 已接入；Grab/Silhouette 等屏幕笔刷尚未封装，不能将本轮说成实际使用了雕刻笔刷或鼠标拖动。
- 曲面放样、布尔切槽、倒角继续复用现有建模代码。通用的控制线到切槽/边滑移操作尚未封装；不把这项写为完成。
- Depth Anything V2、MobileSAM 已在原照片跑过，结果用于辅助观察；反光脸面的嘴唇深度与分割不可靠，不能当几何真值。
- 分区 IoU 看投影区域，截面/灰模看深度，指定部件交叉检查处理邻件。`protection_pass` 不检查整头相似度或所有自相交。
- 当前头雕试改与回退记录见 `examples/red_ressha/NATIVE_FEEDBACK_ACCEPTANCE.md`。工具通过不等于头雕复刻完成。

底层依据：[Blender 原生 Transform API](https://docs.blender.org/api/4.4/bpy.ops.transform.html)、[Lattice 修改器](https://docs.blender.org/manual/en/4.4/modeling/modifiers/deform/lattice.html)。实际兼容性以本机 Blender 4.5.4 的执行结果为准。
