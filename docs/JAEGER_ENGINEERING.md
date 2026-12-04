# 变形机构设计与验收

一次复刻保留三份结论。外形以指定姿态在原图里的轮廓和比例为依据。运动以同一套实体、关节和实际动作路径为依据。工程配合以支承面、尺寸、公差和装配顺序为依据。每份结论附模型修订、检查范围与可定位的证据。

[实跑验收](JAEGER_ENGINEERING_VALIDATION.md)记录当前覆盖与项目失败项。[前次逐项复核](../archive/docs/JAEGER_ENGINEERING_AUDIT_2026-11-17.md)保留升级前的基线。

## 先定结构，再拟合尺寸

1. **拆原件和动作。** 从车形、转折姿态和人形标出固定件、活动件、兼任两种外壳的同一实体，以及允许拆装的物件。记录谁带着谁动、哪些面在终点齐平。原图看到的、说明书和专利支持的、由遮挡推断的结构，逐条写在动作旁。
2. **选机构并画剖面。** 按轴向、行程、凹座空间和装入方向查机构库。画出零件和关节图，再在正交剖面上标固定支承、动件、搭接、止挡和装配方向。G1 专利图 2 和图 4 给出了肩部上下支承捕获竖轴、转块横轴接活动后车壳的关系。前轮翼子板也由一组正交轴连接，头随顶盖一起翻 180°。照片约束壳体、接缝和收纳位置，隐藏尺寸仍需定标。[Takara 原始专利](https://patents.google.com/patent/US4516948A/en)
3. **拟合轴，再验证支承。** 已知是单固定轴时，用刚体配准对齐至少三个姿态的同一批 3D 标点，求共用轴线，再用受限旋转重放标点，定位残差最大的姿态。把轴写入 CAD 后，以轴孔实体查同轴、每侧的最小搭接与径向余量。[Kabsch–Umeyama 刚体配准](https://doi.org/10.6028/jres.124.028)
4. **走实体路径。** 用关节值驱动两端及中间姿态，检查实际近邻、允许接触和最小间隙。干涉时先看见证姿态、零件对与最近点，再决定改轴、换顺序或给外壳让位。状态切换有独立的释放、对接和端口检查。可拆拳头仍保留原实例身份，导出帧用于定位中途消失、替换、缩放或跳变。
5. **回原图复查外壳和动作。** 同姿态、同机位对照，固定尺度出三视图与网格，结合分区轮廓、定向误差、截面和标点比值。把偏差指回具体位置，例如轮拱右端过窄或腕位过高。每次微调留原图、上一版、候选和主控的视觉判定，再复查受影响的机构包络。
6. **补工程证据。** 轴孔通过后，按装配顺序检查销从哪边插、挡件何时装、工具能否进入。做实体样件之前，另给销剪切、孔壁承压、壁厚、扣件变形与手动负载定值。

参数化连杆的方法适合在拓扑确定后优化尺寸、动作和奇异位形。Kinematic Kitbashing 能把已有运动图和机构库接起来，其接口匹配思路可约束候选的初始放置，再以实体复核。已接入的拟合器处理单固定轴，双轴、滑块和多杆闭环的联合求解留作后续扩展。[Disney 连杆设计](https://la.disneyresearch.com/wp-content/uploads/Project_Linkages_Siggraph2014_paper.pdf) · [Disney 关节与闭环优化](https://la.disneyresearch.com/publication/optimal-robotic-kinematics/) · [Kinematic Kitbashing](https://arxiv.org/abs/2510.13048)

## 工作台入口

Mechanical MCP 的 `engineering(action, spec, project_id?, expected_revision?)` 与本地 `engineering --action ... --spec ...` 共用实现。运动与支承需要已构建项目。带上 `expected_revision` 防止旧检查套到新修订。绑定项目时，报告和结果进入该修订的检查和制作轨迹。`--require-pass` 使 CLI 在检查未通过时返回退出码 2。

| 操作 | 输入和当前覆盖 |
| --- | --- |
| `geometry` | 固定画幅的部件遮罩、标点、比例和门槛。输出分区 IoU、缺位与多出、双向边界误差、宽高与比例，MCP 返回差异图。正交标定后可以使用毫米网格。[外形复核与样件](../methods/geometric-fidelity/README.md) |
| `geometry_3d` | 对已对齐的 STEP、STL、OBJ 或 PLY，查表面、法线、拓扑和指定截面。[3D 量测](GEOMETRY_3D_REVIEW.md) |
| `trajectory` | `inputs`、零件对 `checks`，可附 `transition_id` 和 `observed_frames`。检查采样关节限位、B-rep 最近距离和交体积、声明的端口及导出帧是否吻合，记录时间、部件和最近点。[原生翻臂](../examples/transformation_motion/README.md) |
| `swept_clearance`、`plan_clearance` | 前者验证线性关节路径中声明部件对的连续正间隙。后者枚举单旋转轴的等价目标角，返回一条已经通过的路线或 `not_checked`。 |
| `blender_conservation` | 真正重开 Blender，检查声明时段每个整数帧的网格实例、指纹、可见性与约束姿态。[两件成品复跑](../methods/jaeger-blender-conservation/README.md) |
| `pin_fit` | `joint`、销实例和圆柱半径、公差、各支承的最少搭接段数与长度，以及可选姿态。由完整圆柱面测实际轴线、端部与各段搭接，考虑径向尺寸公差和偏轴。同一零件有多个同尺寸孔时，可用局部坐标 `feature.anchor_mm` 与 `feature.search_mm` 指定要查的孔组。 |
| `mobility`、`static_load` | 开链自由坐标计数及给定姿态的局部配合秩；或按实际 STEP 和声明密度计算重心、惯量与指定转轴的静载。[关节载荷](STATIC_LOAD_REVIEW.md) |
| `axis_fit` | 同一父坐标系和毫米单位的 3D 标点帧。给固定旋转轴、每帧角度及轴约束误差。共线或转动幅度不足会要求补采。 |
| `library` | `spec.operation` 取 `search`、`get` 或 `verify`。可检索原生模板、已核查的开放 CAD 和开放参考。[机构库与许可](../methods/mechanism-library/README.md) |

外形通过只覆盖指定视图、部件和门槛。`trajectory` 的通过只覆盖其采样姿态、零件对和声明端口。区间充分净空由 `swept_clearance` 另行验证，预算不足或名义接触阻止证明时保留 `not_checked`。`blender_conservation` 独立评估 Blender 网格，`trajectory` 的附带观测指纹仍采用输入端提供的原生标识。

## 复跑与验收

在 Craft 仓库用配置好的 Python 执行。可选参数接入固定三视图反例、G1 或烈车交付资产，以及预生成的三维与载荷用例。运行目录保存输入、JSON 证据和见证渲染。

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/verify_jaeger_engineering.py --output D:/Craft/runtime/verification/jaeger-engineering --geometry-spec D:/Craft/runtime/verification/geometric-fidelity/native-fender/too-narrow-spec.json --g1-cad D:/Craft/projects/optimus-g1-classic/cad
```

| 检查点 | 必须能区分的情况 |
| --- | --- |
| 外形 | 正常轮拱通过三视图。缩窄 5 mm 时正面 IoU 仍达门槛且右视不变，正面和顶面的宽度及边界检查失败。 |
| 支承 | 两耳各搭接 3 mm 的销通过。退销反例仍能旋转，下耳失去支承。 |
| 变形 | 同一组起终点，经过挡块的转向在 0.5 秒产生 12 mm³ 交体积，反向通过指定零件对及末端对接。 |
| 轴拟合 | 从原生翻臂姿态找回固定轴。一帧平移 0.8 mm 时刚体配准仍吻合，固定轴检查会定位到该帧。 |
| 开放资产 | 导入原始 LM8UU STEP，回读有效实体、8 mm 孔和 15 × 15 × 24 mm 包络。 |
| G1 交付版 | 原生右手臂从第 75 到第 123 帧，27 个采样姿态、4 组部件对在 0.05 mm³ 阈值下通过。躯干四个同半径孔段中按局部坐标选右肩两段，两耳各搭接 1.52 mm，按样例设定的销孔尺寸公差计算保守径向余量 0.05 mm。 |
