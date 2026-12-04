# 有闸舌的可逆直线对接

原生实体由固定导座（`housing`）、有通槽的插舌（`tongue`）和独立闸锁（`gate`）组成。导座限制插舌姿态，插舌沿 X 轴进入；闸锁沿 Z 轴抬起让路，插舌对齐后下落穿过通槽，沿 X 向拔出会被闸锁挡住。装配与拆卸使用同一组零件和关节路径。

下闸后的三个非共线基准（`seat_0`、`seat_1`、`seat_2`）验证插舌端态。三对实体的正向和反向扫掠均进入保守间隙检查，装配路径最低已证明间隙下界大于 0.05 mm（约 0.10624 mm），抽出后插舌离开导座 2 mm。

此样件验证固定姿态的直线装拆、名义尺寸和声明抽拔方向的刚性阻挡。闸锁由显式驱动保持，未验证手动弹簧、自锁、侧向取出、力、寿命与制造。

## 参数、端口、正反例

### 参数（`PARAMS`）

| 参数 | 默认值 | 单位 | 范围 | 说明 |
| --- | --- | --- | --- | --- |
| `slide_stroke_mm` | 20.0 | mm | `[14.0, 30.0]` | 插舌沿 -X 的直线抽出行程 |
| `gate_lift_mm` | 6.0 | mm | `[4.0, 10.0]` | 闸锁沿 +Z 的抬起行程 |
| `gate_width_mm` | 6.0 | mm | `[4.0, 6.4]` | 闸锁 Y 向宽度（导座通槽宽 6.6 mm） |

### 安装端口（`PORTS`）

- `mount`（实例 `housing`）：位置 `[0, 0, -5]`，轴向 `[0, 0, -1]`，参考方向 `[1, 0, 0]`（导座底面安装基准）
- `dock_axis`（实例 `housing`）：位置 `[0, 0, 0]`，轴向 `[1, 0, 0]`，参考方向 `[0, 0, 1]`（插舌滑入轴线）
- `tongue_end`（实例 `tongue`）：位置 `[-6, 0, 0]`，轴向 `[-1, 0, 0]`，参考方向 `[0, 0, 1]`（插舌外端面）

对外接口（`INTERFACE`）：`prismatic guided dock (-20–0 mm along X) with captive vertical gate (0–6 mm along Z)`

### 正反例（`CASES`）

- `nominal`（预期 `pass`）：开闸 → 插入就座 → 落闸锁紧（及逆序拆卸）全部扫掠净空、端态基准与释放试拔均通过，抽出间隙 2 mm。
- `premature_insertion`（预期 `fail`，原因 `solid_overlap`）：未抬闸即插入，中途在 0.75 s 处插舌与闸锁产生 30 mm³ 干涉。
- `partly_seated_gate_closure`（预期 `fail`，原因 `solid_overlap`）：插舌少入 1 mm 时落闸，插舌与闸锁产生 12 mm³ 干涉。
- `off_seat_datum`（预期 `fail`，原因 `mate_position_error`）：插舌偏离就座位置 1 mm，`seat_0`/`seat_1`/`seat_2` 三个刚性配合因位置误差失败。
- `locked_withdrawal_probe`（预期 `fail`，原因 `solid_overlap`）：落闸锁紧态下试拔 1 mm，插舌与闸锁产生 12 mm³ 阻挡干涉。
