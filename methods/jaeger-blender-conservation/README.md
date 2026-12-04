# Blender 零件守恒复查

`review_blender_conservation(spec, output_dir)` 以 Blender 正常后台打开实际作品，逐个求值声明区间中的整数帧。工具读取指定零件根节点的网格后代，从评估后的局部顶点、环索引和面边界重新算几何指纹。刚体转动和位移由世界矩阵量测。导出中的完整帧号、网格清单、渲染启用及视图可见状态各自检查。

| 可选约束 | 会查到什么 |
| --- | --- |
| `parts[].expected_meshes` | 起点是否缺件、换名或多了部件。指定另一个 `reference_blend_path` 时，使用该作品首帧求值结果作独立基线。未给固定清单或基线时，以候选首帧为基线。 |
| `parts[].anchor`、`coupled` | 部件是否始终随自己的刚体关节运动。对成对零件检查它们的相对姿态。 |
| `joint_checks` | 检查中间和最终角度、相邻采样最大转动及枢轴漂移。提供父坐标系 `axis` 时检查转动轴和正负方向。 |
| `expected_poses` | 以 `path` 指向毫米制 CAD 轨迹，用 `nodes` 映射 Blender 对象和 CAD 零件。比较两套世界矩阵。 |
| `exclude_if_property` | 排除明确标记的非交付网格，例如 G1 中仅供查阅的隐藏 CAD 代理。排除名记录在报告。 |
| `audit_scene_meshes` | 比较场景内全部网格与已分组网格。未分配部件或临时改变的排除清单会单独失败。 |

范围为当前 Blender 视图层下的显式网格对象与求值结果。材质变化、渲染专用修改器、集合实例展开、外部 STEP 的实体与网格几何等价、子帧连续碰撞与扣合保持需要各自的证据。指纹以局部顶点顺序和面索引为准，有意重拓扑的等形模型会报告网格变化。

## 复跑正式作品

使用 Craft 环境，在仓库执行。烈车脚本会另存故障副本，`--output` 使用新目录。

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/jaeger-blender-conservation/verify_ressha.py --blend D:/Craft/projects/red-ressha/models/red-ressha-final.blend --output D:/Craft/runtime/verification/ressha-blender-conservation
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/jaeger-blender-conservation/verify_g1.py --project D:/Craft/projects/optimus-g1-classic --output D:/Craft/runtime/verification/g1-blender-conservation
```

- **烈车。** 正式文件第 188–200 帧，四个组的 22 个网格均通过。左、右黑臂和灰门保持固定相对姿态，两个关节绕各自父坐标 Z 轴分别向 −100°、+100° 打开。故障副本在实际 Blender 求值中抓到缺门筋、隐藏黑臂、门板相对跳位、变形网格和缩放。另从通过的评估记录删第 194 帧，覆盖门槛拒绝。
- **G1。** 正式文件第 75–123 帧，两侧上下臂的 164 个外观网格保持刚体组成和可见性。四个活动节点分别和 CAD 轨迹对照，最大姿态差 2.46e−6（平移用该项目毫米制）。工程层里四个标记为 `CAD inspection mesh` 的静态隐藏代理没有纳入外观运动验收。

G1 加 `--all-parts` 会复查完整 1–185 帧的 425 个外观网格和 46 个 CAD 驱动节点，明确排除 64 个已标记的工程代理。此模式对当前正式文件返回失败。两只拳头从第 15 帧起同时被隐藏，自此其评估世界矩阵没有随 CAD 父节点更新。46 个 CAD 驱动节点仍在约定误差内，全部其他外观网格在本次检查中通过。拳头移除后的部件呈现需补验；本次保留发布文件作为基线。

`restore_g1_fist_visibility.py` 可生成保留原动作的候选文件。用 `verify_g1.py --all-parts --candidate <候选.blend>` 对原场景首帧独立复核，守恒检查通过。现有变形相机里两只拳头停在车头前方且没有承托，可在末帧预览里看到。候选用于定位问题与量测，视觉发布仍需给取出的拳头安排实际交接或停放。
