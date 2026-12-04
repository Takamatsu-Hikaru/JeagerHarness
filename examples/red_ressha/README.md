# Red Ressha / 红色烈车复刻

原生 Blender 模型包括整列车外壳、真实几何浮雕、连续网格头雕、独立透明护目镜，以及同一组零件驱动的折叠和头部收纳。绝对尺寸采用近似毫米，比例优先；底盘细节允许近似。用户授权主控直接编码。

当前用户验收版入口是 [整车安装验收](../../workspaces/red-ressha-final-20261106/acceptance.json) 和 [黑底变形成片记录](../../workspaces/red-ressha-first-demo/video-delivery.json)。[制作轨迹](../../docs/CRAFT_TRAJECTORIES.md) 连接原始参考、局部试验和最终安装。

历史静态交付 `D:/cadjeagerbench-runtime/red-ressha/delivery-head-surface-v3/` 含原图、候选、灰模、截面、可编辑整车和独立头雕。此前的 `delivery/`、`delivery-face-refined/` 与 `delivery-door-face-v2/` 也保留。下述 0.812 与门片构造记录属于 v2；v3 局部均值 0.822。[历史静态修订](HEAD_SURFACE_REFINEMENT.md)

本轮冻结八项局部区域与原相机，等权平均 IoU **0.665 → 0.812**：眼罩 0.808、左右眼 0.773 / 0.819、银色脸面 0.845、鼻部 0.799、嘴缝 0.744、额头徽章 0.826、头盔外形 0.883。面部外轮廓另列 0.924，不重复纳入均值。人工边界约有 5 px 不确定性；这是单照片区域重合指标。此次允许修改脸部轮廓、眼罩、眉梁和头盔槽口；上一轮“外边界位移为零”的结论只属于上一轮。

门片改为内部固定销轴 → 黑色旋转连接臂 → 灰色门片。CAD 与 Blender 共用 `door_mechanism.py` 的参数；横槽由真实布尔减材生成。视频证据明确支持带动关系，隐藏轴位采用运动推定的工作尺寸。CAD 405 项离散检查与 Blender 81 个同步 / 非同步姿态检查通过，整车另测 200 帧。头部以外 1418 个对象的几何、材质分配和局部变换保持一致。

## 部件和动作

```text
RED_RESSHA（单位与展示姿态）
└─ MID_car
   ├─ 中段固定外壳、闭合面与顶部承座
   ├─ JOINT_front_fold
   │  ├─ 中段前端短节（实际切分后的几何）
   │  ├─ TENDER_car + 伸入车头的固定支撑
   │  └─ JOINT_locomotive_fold
   │     └─ LOCOMOTIVE_car：壳体、浮雕、带避让的内骨架
   └─ JOINT_rear_fold
      └─ REAR_car
         └─ JOINT_head_carrier（活动屋顶）
            └─ HEAD_neck_mount
               └─ JOINT_head_flip（保留旧名，实际为 Z 轴转头）
                  └─ HEAD_sculpture + 左右门片
```

先折前车组，再转车头；后车折回后打开屋顶载板，转头、回落到中段顶部、打开门片。装饰跟随所属刚体，没有切换到另一套模型。轮辐和连杆按玩具固定浮雕建模，底面运行小轮为独立几何。

车头共用轴位于后部机身内部，后车厢的双支撑舌进入空腔。通用端横梁会阻挡这条路径，故由内部轴承腹板替代，转动内框架有圆弧避让。短节长度由正面遮挡检查修正为 20.5；直车位置不变，折叠后胸甲降低 15，让脸部露在胸甲上方。

工作尺寸：A 80、B 64、中段 138、E 82，车宽约 36–40。它们是建模参数，不是实物测量值。Blender 根缩放为 0.01，场景 `scale_length=0.1`；CAD 接口试件保持毫米。

## 工具和证据

参考依据、接受 / 拒绝候选、固定相机口径和工具清单见 [REFERENCE_DECISIONS.md](REFERENCE_DECISIONS.md)。沿用项目 [视觉复刻流程](../../docs/VISUAL_RECONSTRUCTION_WORKFLOW.md)。

| 源码 | 实际作用 |
| --- | --- |
| `geometry.py` / `head.py` / `train.py` | 原生几何、材质、连续面雕和独立透射眼罩 |
| `partition.py` | 切分中段短节，保留直车世界位置和身份 |
| `register_evidence.py` / `prepare_validation.py` / `score_head.py` | mechanical Runtime 参考登记、相机拟合、对照 |
| `render_head_evidence.py` | 材质、侧面、去眼罩、灰模、线框和照片相机渲染 |
| `face_features.py` / `face_detail_reference.json` | 连续网格的鼻口局部起伏；冻结人工参考区域和几何阈值 |
| `render_face_detail.py` / `score_face_details.py` | 同相机候选、实际局部网格区域投影、鼻口 IoU / 边界距离 / 叠加，调用 Runtime `reference.compare` |
| `check_face_preservation.py` | 对照修改前后全部头部对象，检查原外边界采样点与非脸部几何、变换 |
| `make_face_review.py` | 上一轮鼻口对照页 |
| `door_mechanism.py` / `cad_door_carriers.py` | 共享内部轴位、黑色连接臂、轴孔与槽口；可导出的真实 B-rep 接口 |
| `check_head_doors.py` / `render_door_movie.py` | 51 个同步和 30 个非同步姿态；刚性关系、表面穿插和原生开合近景 |
| `face_regions.json` / `render_face_regions.py` / `score_face_regions.py` | 冻结局部区域；投影实际几何、分区 IoU 与边界距离 |
| `check_revision_scope.py` / `make_door_face_review.py` | 保护头部以外的对象；本轮完整对照与交付页 |
| `audit_mesh_motion.py` | 200 个姿态、11 组指定对象的评估后三角网格交叉检查 |
| `check_front_occlusion.py` | 同正面相机下比较整车与仅头部的脸部 mask，检查胸甲遮挡 |
| `cad_interfaces.py` / `check_interfaces.py` | build123d/OCP 接口试件，5 组针轴与孔 × 19 角度 |
| `deliver.py` | 原生文件、动画、树、关节轨迹、实际网格及源哈希 |
| `publish_evidence.py` | 将部件树、原生驱动关系、版本、产物和检查登记到 mechanical Store |
| `inspect_model.py` | 按原生组件名称查询局部树、边界关系、检查摘要；完整依赖和日志另存文件 |

`red-ressha-visual` 按 Store 现有 `revolute` 类型索引转动关系，另存 `native_blender_driver` 适配标记、完整局部矩阵和动画路径。实际运动由 Blender 依赖图执行；通用 CAD 求解器对这套嵌套缩放与原生动画的执行标为 `not_checked`。`red-ressha-interfaces` 是真实 B-rep 接口项目。MCP 默认根目录与本任务不同时，使用同一 Runtime 的显式 `--root` CLI，不把默认项目返回当成本件证据。

最终数值以交付目录的 `motion-audit.json`、`front-bounds.json`、`head-comparison.json`、`cad-interface-check.json` 为准。头部外轮廓对照从 IoU 0.797 改善至 0.883，边界距离从 22.53 降至 14.77 px；该单视角人工轮廓指标不代表面雕或整车综合精度。几何检测覆盖离散采样，未声称连续碰撞证明、弹性卡扣及载荷验证。

## 重建

依赖在 `D:/cadjeagerbench-runtime/venv`；Blender 4.5.4 LTS，ffmpeg。产物不进 Git。

```powershell
$rrPython = 'D:/cadjeagerbench-runtime/venv/Scripts/python.exe'
$rrBlender = 'C:/Program Files/Blender Foundation/Blender 4.5/blender.exe'
$rrRoot = 'D:/cadjeagerbench-runtime/red-ressha'
& $rrBlender --background --python examples/red_ressha/build_model.py -- --out "$rrRoot/clearance-final" --no-render
& $rrBlender --background "$rrRoot/clearance-final/red-ressha.blend" --python examples/red_ressha/audit_mesh_motion.py -- "$rrRoot/clearance-final/motion-audit.json"
& $rrBlender --background "$rrRoot/clearance-final/red-ressha.blend" --python examples/red_ressha/check_front_occlusion.py -- "$rrRoot/front-height-corrected"
& $rrBlender --background --python examples/red_ressha/render_head_evidence.py -- $rrRoot
& $rrPython examples/red_ressha/score_head.py $rrRoot
& $rrPython examples/red_ressha/check_interfaces.py $rrRoot
& $rrBlender --background "$rrRoot/clearance-final/red-ressha.blend" --python examples/red_ressha/deliver.py -- --out "$rrRoot/delivery"
& $rrBlender --background "$rrRoot/clearance-final/red-ressha.blend" --python examples/red_ressha/deliver.py -- --out "$rrRoot/delivery" --animate
ffmpeg -framerate 24 -i "$rrRoot/delivery/frames/%04d.png" -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart "$rrRoot/delivery/transformation.mp4"
& $rrPython examples/red_ressha/publish_evidence.py $rrRoot
& $rrPython examples/red_ressha/make_review.py $rrRoot
```

已有相机基线时不重跑 `prepare_validation.py`，避免改变比较条件。旧的 `reference_head.py`、`refine_trial.py` 是留存的早期实验入口。原始参考含本机路径，迁移机器时先更新登记位置。

继续修改时用 `python examples/red_ressha/inspect_model.py D:/cadjeagerbench-runtime/red-ressha --delivery-dir D:/cadjeagerbench-runtime/red-ressha/delivery-face-refined --component HEAD_sculpture` 查询局部上下文。Store 保留全部依赖供失效追踪，摘要接口省略长依赖数组和逐帧日志，并返回完整 JSON 的路径。

鼻口修订采用独立构建 / 交付目录。使用 `publish_evidence.py ROOT --build-dir ROOT/detail-accepted --delivery-dir ROOT/delivery-face-refined --face-detail ROOT/face-detail/accepted` 登记，查询时传入 `inspect_model.py ROOT --delivery-dir ROOT/delivery-face-refined --component HEAD_sculpture`，确保树和证据对应这次交付。
