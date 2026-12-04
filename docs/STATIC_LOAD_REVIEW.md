# 关节静载复核

选定一根旋转轴后，按真实运动树找出轴外侧受它支撑的子装配。OpenCASCADE 对读取的闭合 STEP 实体积分出各零件的体积、重心和惯量。材料密度按实例提供。每个姿态重新应用关节世界矩阵，计算整个子装配的重心、惯量、重力和轴处力矩。

## 可验收的量

- **保持扭矩。** 每个零件的重力乘以相对轴心的力臂，分别合计并投影到轴向。保留正负方向、需求绝对值及产生最坏值的姿态。
- **支反力和弯矩。** 把反向重力合力分为轴向与径向，轴外的力矩计为弯矩。报告中的每件贡献可以追到原生零件和该姿态的世界坐标。
- **质量和惯量。** 使用 kg 与 kg·m²。局部中心惯量随姿态旋转，并用平行轴公式汇合到子装配的世界重心。轴向力与弯矩同样可以独立设门槛。

`review_static_load(manifest, spec, output_dir)` 用已有构建修订的 STEP 与运动图。`spec` 至少给 `joint` 和 `density_kg_m3`。后者需列明运动树内全部实例，密度 0 明确声明无质量的辅助实例。有 `mode_id` 时，对该模式和提交姿态检查端口，跨选定轴的额外支撑或传动会把容量结论记为 `not_checked`。未指定模式时，全部声明的跨轴配合视为可能的其他承载路径。求解仍为单一切口平衡。

```json
{
  "joint": "shoulder_rock_R",
  "density_kg_m3": {
    "upper_arm_R": 1050,
    "elbow_post_R": 7850,
    "elbow_R": 1050,
    "forearm_R": 1050
  },
  "gravity_m_s2": [0, 0, -9.80665],
  "samples": [{"t": 0, "drivers": {}}],
  "capacities": {
    "max_joint_torque_nm": 0.001,
    "max_radial_reaction_n": 0.05
  }
}
```

门槛由调用方给出，可来自部件额定值或样件实测。未提供容量时仅报告需求。工具覆盖离散姿态下的刚体重力平衡，接触分力、销强度、材料应力、冲击以及其他承载路径需分别验证。

## G1 交付机构的样件

方法脚本从 G1 项目实际 CAD 源码重新构建实体，读取 `poses.json` 中六个姿态并复查右肩横轴。

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/geometric-fidelity/g1_static_load_case.py --project-cad D:/Craft/projects/optimus-g1-classic/cad --output D:/Craft/runtime/verification/jaeger-g1-static-load-2026-11-17
```

| 给定密度 | 子装配质量 | 最大保持扭矩 | 最大径向反力 | 示例门槛 |
| --- | ---: | ---: | ---: | --- |
| 上臂和前臂采用示例塑料密度 | 2.59 g | 0.135 mN·m | 0.0254 N | 通过 |
| 仅前臂改为示例钢密度 | 10.98 g | 1.254 mN·m | 0.1077 N | 超过 1 mN·m 与 0.05 N |

密度和容量是验证工具的输入。原实物的材料、承载能力未在这组样件中测量。另有独立原生盒形双质量样件，与手算重心、平行轴惯量、水平和垂直姿态扭矩比较，并验证加入并联支撑后工具会主动保留容量结论。
