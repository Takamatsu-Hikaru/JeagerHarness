# 机构查看器

人能在建模和检查中途转动模型、定位故障、留下带上下文的意见。使用本地网页。启动命令拟挂在当前 CLI 下。

```powershell
mechharness view D:/Craft/projects/kabutack-demo3
```

| 位置 | 内容 |
| --- | --- |
| 左栏 | agent 的步骤、构建版本和检查结果。点一步切到它对应的版本。 |
| 中间 | 3D 视口和关节时间轴。可旋转、缩放和拖帧，显示这一步动了哪些关节。 |
| 右栏 | 当前帧的干涉对、交体积、关节值、限位和检查覆盖。点干涉对就高亮两件，有交体积位置时定位到现场。 |
| 底部 | 输入框。意见带版本、帧、相机、选中件和可选截图。 |

## MVP 四项

1. **读场景包。** 按时间轴播放和拖帧。步骤栏读取现有轨迹事件，外部包没有 harness 步骤时，显示导入版本和场景包自带的动作事件。两类事件都缺失时，只显示导入记录。可旋转和缩放。
2. **对齐检查。** 把碰撞和超限标在时间轴上，点标记跳帧和高亮零件。证据缺失、版本过期或只覆盖部分帧时直接显示范围。
3. **试拨关节。** 滑块向已有运动求解入口提交关节值，回显位姿及限位。静态场景包没有求解入口时可回放轨迹。试拨的姿态要有新的检查结果才能显示通过。
4. **回传意见。** 用输入框保存上下文和截图。agent 可读，并在有外观反馈会话时引用相应试样。

## 复用格式与分期

- **第一期做只读回放。** 复用 demo3 的 `scene.json`（刚体 ID、各材质网格、单位 mm、上 +Z、前 −Y）和 `animation.json`（fps、帧数、各刚体逐帧行主序 4×4 世界矩阵、事件）。网格沿用相对路径。用 demo3 包验两个端点和一个中间帧，矩阵与导出逐件对齐。 [包规范](<D:/Craft/projects/kabutack-demo3/SPEC.md>) · [导出脚本](<D:/Craft/projects/kabutack-demo3/tools/export_scene.py>) · [场景](<D:/Craft/projects/kabutack-demo3/export/scene/scene.json>) · [轨迹](<D:/Craft/projects/kabutack-demo3/export/scene/animation.json>)
- **第二期接检查和关节。** 现有包只给世界矩阵和事件。用版本化伴随记录补关节值、限位、检查帧映射和几何指纹。回放时按显示帧查记录。用一个真实中间碰撞检查跳帧、高亮和过期提示。 [CLI](../../../src/mechharness/cli.py) · [轨迹与工程入口](../../../src/mechharness/mcp_server.py) · [逐帧检查](PATH_CHECK.md)
- **第三期接反馈。** 在一个有错误的帧上写一条意见，从保存的记录回到相同版本、视角和零件。再用一条外观意见试接已有试样会话。 [反馈入口](../../../src/mechharness/feedback.py)

界面范围集中在功能复查。几何编辑、多人协作、账号、影片编辑和场景美术都在范围外。 [demo3 原提案](<D:/Craft/projects/kabutack-demo3/notes/PROPOSAL_viewer.md>)
