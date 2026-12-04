# 变形运动复查样件

`swing_arm.py` 构建五个原生实体，包括带孔的翻臂、销、基座、一处中间挡块和末端对接座。走相同的两个物理末态时，经过零角的一侧轨迹撞到挡块，反向经半周的一侧可以到达对接端。两个关节动作范围均在同一模型中声明。

`tests/test_trajectory_review.py` 先用旧入口只查起止态，再用 `review_trajectory` 自动检查中间态，并用留存报告复查时间、角度、干涉实体与最近点。测试还包含错误终态、样本预算不够、导出时缺件、比例改变以及实体整体跳位。

## 方法依据与适用范围

- 每个姿态求解关节坐标与世界矩阵，再把同一份原生定义的 STEP 几何放到这些矩阵下。对刚体矩阵检查齐次末行、旋转正交且行列式为正一。[Modern Robotics 刚体齐次变换](https://modernrobotics.northwestern.edu/nu-gm-book-resource/3-3-1-homogeneous-transformation-matrices/)
- 使用 OpenCASCADE 的实际形体距离和交体积，记录见证帧的最近点和交叠量。对允许接触的零件按该零件对的距离和体积容差判断。[OCCT 形体距离](https://www.occt3d.com/dev/doc/refman/html/class_b_rep_extrema___dist_shape_shape.html)
- 每个关键帧间隔至少尝试插入中点。之后按时距、已解关节的位移和已测间隙加密。通过适用于本报告明确列出的有限采样，两帧间可能还有更短暂的事件。连续检测需要认证关节区间内的保守扫掠范围或采用覆盖该段真实插值的验证器。[OMPL 离散与连续运动验证](https://ompl.kavrakilab.org/core/stateValidation.html) · [FCL 连续检测的运动输入](https://github.com/flexible-collision-library/fcl)
- `transition_id` 复用现有的 modes 连接图与端口配合，校验两个实际终态是否满足已声明要求。当前中间状态的约束切换、弹性卡扣以及终态承重和保持仍待各自证据。路径由调用者给出，采样结果始终绑定这条路径和覆盖范围。

可另传独立导出的 `observed_frames`。每帧采用 `{t, parts: [{id, geometry_hash, transform}]}`，其中姿态是与原生刚体相同的毫米世界坐标和零件局部基准。`geometry_hash` 采用当前原生 BRep 身份字段。字段由导出方提供，检查器校验一致性，实际独立网格改形或隐藏状态需要导出器另外提供证据。
