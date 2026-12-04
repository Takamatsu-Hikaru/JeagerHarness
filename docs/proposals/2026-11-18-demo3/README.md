# demo3 回流提案

把卡布达 demo3 的经验用在后续机构任务。先管形状和运动证据，再做供人检查的界面。演示视频只用来说明机构怎么动。

| 文件 | 内容 |
| --- | --- |
| [经验](LESSONS.md) | 通用规则和变形玩具专用规则，各附 demo3 证据 |
| [外观验收](APPEARANCE_GATE.md) | 从正面参考到量测和局部验收 |
| [第二步实测](STEP2_REPORT.md) | 超级头深度正反对照、相机残差和外观判定 |
| [功能演示视频](DEMO_VIDEO_PRINCIPLES.md) | 出片范围和发布前检查 |
| [机构查看器](VIEWER.md) | 场景包、关节时间轴和人工反馈 |
| [逐帧干涉](PATH_CHECK.md) | 缓存、覆盖范围和状态 |
| [交付报告](REPORT.md) | 实测输出和待定问题 |
| [机构库](../../../methods/mechanism-library/README.md) | 按用途检索 demo3 的 10 个来源条目 |

## 实施顺序

路径指向改动入口。新增模块跟随对应入口所在目录。规模 S 为局部修改，M 为一个工具闭环，L 为跨工具联调。

| 顺序 | 做什么 | 涉及文件 | 验收 | 规模 | 依赖 |
| --- | --- | --- | --- | --- | --- |
| 1 | 收录参考级机构，统一用途词表 | [目录](../../../methods/mechanism-library/catalog.json)、[检索](../../../src/mechharness/mechanism_library.py)、[测试](../../../tests/test_mechanism_library.py)、[用法](../../../methods/mechanism-library/README.md) | 每个用途返回预期条目，所有条目有标签，demo3 条目验证返回 `not_checked`。本次已交付 | S | 无 |
| 2 | 用现有工具跑通一个头雕的外观验收，补齐深度和证据门槛 | [相机](../../../src/mechharness/reference.py)、[二维量测](../../../src/mechharness/geometry_review.py)、[三维量测](../../../src/mechharness/geometry_3d.py)、[反馈](../../../src/mechharness/feedback.py) | 同相机正例通过，偏薄或超包络的样件被拦下，缺参考深度时状态明确 | M | 无 |
| 3 | 为功能动作加带缓存的逐帧干涉检查 | [采样检查](../../../src/mechharness/motion_review.py)、[运行时](../../../src/mechharness/runtime.py)、[CLI](../../../src/mechharness/cli.py)、[MCP](../../../src/mechharness/mcp_server.py)、[运动测试](../../../tests/test_motion_review.py) | 中间碰撞定位到帧和零件对。带缓存与无缓存结果一致。分片缺失或版本不符时不给通过 | M | 无 |
| 4 | 从同一套场景证据做一段功能短片 | [视频原则](DEMO_VIDEO_PRINCIPLES.md)、[场景导出入口](<D:/Craft/projects/kabutack-demo3/tools/export_scene.py>)（格式参考） | 展示帧可逐一对应限位及干涉记录，首尾和过渡帧通过 QA | S | 3 |
| 5 | 做查看器，先播放，再接检查和关节，最后接反馈 | [CLI](../../../src/mechharness/cli.py)、[运行时](../../../src/mechharness/runtime.py)、[反馈](../../../src/mechharness/feedback.py)、[查看器方案](VIEWER.md) | 同版帧能定位故障。拖动一个关节并复算。选中零件后能把意见存回对应版本 | L | 播放可先做。检查依赖 3，外观意见回传用 2 |

[基础设施路线](../../INFRA_ROADMAP.md) · [demo3 交接](<D:/Craft/projects/kabutack-demo3/HANDOFF.md>)
