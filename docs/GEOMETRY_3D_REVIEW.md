# 零件三维复核

零件的正面轮廓贴近原图后，还可以比较有三维来源的对应表面，例如原生 STEP 和交付网格、同基准的扫描和修形候选、同姿态的前后两版。以每个零件分别量，尺寸偏差可定位到一处坐标和附近的剖面。

## 输入与量测

`mechharness.geometry_3d.geometry_review_3d(spec, output_dir)` 读取 `parts` 中的参考和候选文件。接受 STEP、STL、OBJ 和 PLY。两边用同一个毫米坐标系，也可以分别提供局部到对照坐标系的 4×4 刚体变换 `transform`。变换只接受平移和保向旋转。源文件使用其它长度单位时，在导出环节统一。由负责定义零件基准的一方提供对应关系和已知位姿。

| 量测 | 计算与适用范围 |
| --- | --- |
| 双向表面距离 | 按三角面面积确定采样数，逐点找对侧三角网格上的最近点。各方向输出均值、P95、采样最大值和一对最差坐标。对称 Chamfer 采用两个方向的非平方距离均值再取平均。 |
| 法线 | 比较最近点所属的三角面法线，保留朝向，输出两个方向的 P95。三角面接缝处法线不唯一，曲面结果受两份网格的离散密度影响。 |
| 拓扑 | STEP 用 OpenCASCADE 检查 B-rep 有效性并记录实体数。网格焊合重合顶点后，记录边界边、非流形边、退化面、重复面、绕序和有向体积。要求封闭时同时检查水密性、绕序和朝向。网格自交仍需单独检查。 |
| 剖面 | 用同一平面切开两个三角网格。输出交线端点、平面内包络、总交线长度及双向轮廓距离。按长度抽样计算 P95，再纳入全部线段端点寻找最差处，保存对应坐标。设置了门槛而双方均没有交线时，剖面返回 `not_checked`。 |

`max_directed_p95_mm`、`max_sampled_distance_mm`、`max_normal_p95_deg`、`require_closed` 和每个剖面的 `max_bound_delta_mm`、`max_contour_p95_mm`、`max_sampled_contour_distance_mm` 可分别声明。只填量测条件时，数值留档，判定为 `not_checked`。近距离求解对输入三角面进行，源面仍是有限采样，采样最大值覆盖报告中的点。STEP 的网格可用 `tessellation_mm` 控制，默认 0.03 mm。点密度由 `samples` 控制，默认每方向 4096。门槛应覆盖扫描质量、网格离散及坐标标定误差。

## 带符号的局部深度

在 `parts[].sections[]` 声明 `depth`。只量深度、目标采用毫米上下限时，零件可只给 `candidate`。可在 `parts[].regions` 将名称映射到几何输入，输入与 `candidate` 同格式，也可指定独立刚体变换。剖面 JSON 保存整体和命名区域交线。

```json
{
  "id": "mid_sagittal",
  "origin_mm": [0, 0, 0],
  "normal": [1, 0, 0],
  "depth": {
    "direction": [0, -1, 0],
    "datum": {"region": "brow", "anchors_mm": [[0, 0, 40.8]]},
    "probes": [
      {
        "id": "visor",
        "region": "visor",
        "span_mm": [[0, 0, 37.5], [0, 0, 39.5]],
        "samples": 5,
        "target": {"max": -1.5}
      }
    ]
  }
}
```

- `direction` 位于剖面内，归一化后定义毫米读数的正方向。每个 `location_mm` 或 `span_mm` 端点位于剖面内，决定与量测方向垂直的测站。默认取沿方向最远的交点，`side: "min"` 取相反侧。探针未填 `region` 时取整个候选的截面。
- 基准可用 `points_mm` 指定两点生成直线。命名区域默认逐站取交点，也可用一个 `anchors_mm` 测站冻结深度，或用两个测站的交点生成直线。读数为曲面交点减基准交点在指定方向上的分量。
- `target` 支持同时给带符号的 `min` 和 `max`，或使用 `{"reference": {"tolerance_mm": 0.3}}`。参考目标从 `parts[].reference` 或 `parts[].reference_regions` 在相同剖面和测站求值，可在参考目标中指定独立 `region` 或 `datum`。省略容差时取 0.3 mm 和参考深度绝对值的 15% 中的较大值。
- 每个测站保存实际交点、基准、深度及判定。跨度的每个采样点都满足目标才通过。无目标或缺少交点时，该测站为 `not_checked`。无效请求报错。

## 已复跑

在 Craft 仓库运行。

```powershell
& 'D:/Craft/runtime/venv/Scripts/python.exe' methods/geometric-fidelity/geometry_3d_cases.py --project-cad D:/Craft/projects/optimus-g1-classic/cad --output D:/Craft/runtime/verification/jaeger-geometry-3d-2026-11-17
```

脚本从交付的 `g1-robot.step` 重新读出 `forearm_R`。发布 STL 按项目存档的 frame 1 关节变换统一到装配坐标，样件的双向 P95 为 0.0012 mm，最大采样偏差为 0.0158 mm，法线角 P95 为 0.72°。从同一 STEP 裁掉腕端 2 mm 后，最大采样偏差为 2 mm，指定纵剖的对应边界变化 1.34 mm。脚本输出 `forearm-section-overlay.png`，局部误差可以按坐标回到腕部检查。这个对照支持 CAD 到发布网格一致性，原玩具的 3D 还原度需要另有实测或多视图证据。

独立轴孔反例保留相同外轮廓，只横移内孔 1 mm。剖面包络通过，剖面轮廓距离失败。闭合的网格把三角绕序全反转后，表面距离仍通过，带朝向的法线和封闭有向网格检查判为失败。
