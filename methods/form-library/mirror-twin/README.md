# mirror-twin

带显式例外清单的平面镜像孪生体：给定源件与镜像平面，镜像出包围盒严格对称的孪生件，同时按声明的例外列表保留不镜像的单侧特征（例如单侧安装孔/定位孔）。

## 参数表

| 参数 | 默认值 | 范围 | 说明 |
| --- | --- | --- | --- |
| `plane` | `"xz"` | `xz / yz / xy` | 镜像平面（`xz` 表示沿 Y 左右镜像） |
| `plane_offset_ratio` | `0.0` | `[-2.0, 2.0]` | 镜像平面沿法向的偏移比例 |
| `gap_ratio` | `0.06` | `[0.0, 0.50]` | 默认半壳与镜像面之间的分件缝隙比例 |
| `length` | `100.0` | `[20.0, 500.0]` | 默认半壳的参考长度（仅在 `source_entry=None` 时使用） |
| `height_ratio` | `0.52` | `[0.25, 0.90]` | 默认半壳高度占比 |
| `half_width_ratio` | `0.26` | `[0.12, 0.45]` | 默认半壳半宽占比 |
| `mirror_exceptions_bug` | `False` | `False / True` | 反例开关：为 `True` 时将例外特征错误地一并镜像 |

## 预览图

- [侧视图](previews/side.png) · [正视图](previews/front.png) · [俯视图](previews/top.png) · [三四分视图](previews/three_quarter.png)
