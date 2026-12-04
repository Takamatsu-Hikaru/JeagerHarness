# demo3 经验

## 通用

| demo3 发生了什么 | 规则 | 进 harness 的位置 |
| --- | --- | --- |
| 分工前冻结三个接口包络。事后复盘指出其中两个偏离参考外形，头盔偏胖、脸偏浅。局部脚本仍能通过包络检查。 [接口定义](<D:/Craft/projects/kabutack-demo3/cad/interfaces.py>) · [复盘](<D:/Craft/projects/kabutack-demo3/notes/LESSONS_for_harness.md>) | 冻结前把包络投到参考轮廓上，同时标出支承、让位和活动空间。 | [外观验收](APPEARANCE_GATE.md)和[路线的原子条目契约](../../INFRA_ROADMAP.md) |
| demo3 自己出预览图，未走 harness 的外观工具。脸平、肢细、拳头像方块，由人复查指出。 [姿态预览](<D:/Craft/projects/kabutack-demo3/tools/render_pose.py>) · [复盘](<D:/Craft/projects/kabutack-demo3/notes/LESSONS_for_harness.md>) | 用 `reference`、`geometry_review` 和 `geometry_3d` 先查能量化的形状，再走 `feedback`。 | [外观验收](APPEARANCE_GATE.md) |
| 草案逐帧检查抓到舱门撞头等问题。最终几何的三个分片到约 38 秒时仍是零命中，随后停止。交接记录的端点检查和全片限位检查各有自己的覆盖范围。 [草案报告](<D:/Craft/projects/kabutack-demo3/checks/path_report_draft2.json>) · [最终分片 0](<D:/Craft/projects/kabutack-demo3/checks/path_final_s0.log>) · [交接](<D:/Craft/projects/kabutack-demo3/HANDOFF.md>) | 报实际完成的帧、零件对和几何版本。端点、限位、逐帧干涉各报各的结论。 | [逐帧干涉](PATH_CHECK.md) |
| 工作分支带验收脚本。超级头包络外体积为 0 mm³，普通头盔与避让体交量为 0 mm³。 [超级头记录](<D:/Craft/projects/kabutack-demo3/notes/super_head/verify_output.txt>) · [普通头记录](<D:/Craft/projects/kabutack-demo3/notes/normal_head/verify_out.txt>) | 把接口检查随零件交付。量测通过后，加一项只触发预期错误的反例，再晋升为原生条目。 | [机构库条目契约](../../INFRA_ROADMAP.md) |
| 复盘记录膝肘 1.45 rad 和外展 ±0.8 rad 来自扫查，关节表沿用了这些上限。 [复盘](<D:/Craft/projects/kabutack-demo3/notes/LESSONS_for_harness.md>) · [关节表](<D:/Craft/projects/kabutack-demo3/cad/assembly.py>) | 关节限位带上扫查条件。多轴联合活动时复查相邻件，实体止挡另验。 | [机构库](../../../methods/mechanism-library/README.md)和[逐帧干涉](PATH_CHECK.md) |
| 同一刚体包含多块有材质的实体。碰撞按刚体把它们组成 compound，场景包给各网格共用该刚体的矩阵。 [干涉脚本](<D:/Craft/projects/kabutack-demo3/checks/collide.py>) · [场景导出](<D:/Craft/projects/kabutack-demo3/tools/export_scene.py>) | 渲染保留材质子件，检查和运动都用同一刚体 ID。 | [查看器](VIEWER.md)和[逐帧干涉](PATH_CHECK.md) |
| 到出片阶段才集中收到外观意见。布尔和渲染也出现偶发故障，交接记录了坏帧。 [复盘](<D:/Craft/projects/kabutack-demo3/notes/LESSONS_for_harness.md>) · [交接](<D:/Craft/projects/kabutack-demo3/HANDOFF.md>) | 在第一版可动装配就展示短动作和检查结果。记录计算错误，有限重试并复查受影响的帧。 | [查看器](VIEWER.md)、[逐帧干涉](PATH_CHECK.md)和[视频原则](DEMO_VIDEO_PRINCIPLES.md) |
| demo3 为成片搭了天空和广场，增加时间和内存开销。 [交接](<D:/Craft/projects/kabutack-demo3/HANDOFF.md>) | 功能演示用黑底照明，让观众按顺序看清机构动作。镜头保持固定，遮挡时可慢速绕看。 | [功能演示视频](DEMO_VIDEO_PRINCIPLES.md) |

## 专用

| demo3 发生了什么 | 规则 | 进 harness 的位置 |
| --- | --- | --- |
| A、B 肢分别做成 60、43 mm 的固定长度。超级腿换作普通手臂以后偏长。加粗还受髋间距和机身侧隙约束。 [肢体尺寸](<D:/Craft/projects/kabutack-demo3/cad/limbs.py>) · [交接](<D:/Craft/projects/kabutack-demo3/HANDOFF.md>) | 变形玩具先对照两种形态的长宽比例。固定长度无法兼顾时，再比较伸缩或换位，并复查行程。 | [外观验收](APPEARANCE_GATE.md)的双形态比例表和[机构库](../../../methods/mechanism-library/README.md) |
| 整机翻面时，A、B 肢交换职责。脚板和拳头用同一个末端空间。头盔摘下以后也有单独轨迹。 [关节与端点](<D:/Craft/projects/kabutack-demo3/cad/assembly.py>) · [动作表](<D:/Craft/projects/kabutack-demo3/cad/choreo.py>) | 写清拆下、翻面和末端切换在哪一步发生。按实际状态记录每个刚体的位姿和配对。 | [机构库](../../../methods/mechanism-library/README.md)和[逐帧干涉](PATH_CHECK.md) |
