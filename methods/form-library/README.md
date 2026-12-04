# 形体原子件库（Form Library）

本目录收录基于 `mechharness.form` 的可复用形体原子件。这套建模方法从做成的绿车脚端车头源码（`geometry.py`、`door_block.py`）中提炼而来，核心是**分体构造、命名曲线驱动、交线自然生成**。

## 这套写法是什么

1. **分体（Multi-body）**：把整体拆成各自有明确几何角色的闭合实体——例如扁宽带倒角的底座（`lower`）和骑在上面内收的圆顶隆起（`upper`），每个体由 `SectionBody` 独立放样并封口成闭合 `manifold3d.Manifold`，再通过 `union` / `subtract` / `intersect` 组合。
2. **命名形体曲线（Named FormCurve）**：每个体的截面不写死坐标表，而是由少量有物理与形体含义的曲线（如 `roof`、`deck`、`shoulder_foot`、`sill`、`half_width`）驱动。每条曲线都是 `FormCurve(name, [(u, value, slope), ...], doc)`，用三次 Hermite 插值，`u` 是沿长度的比例坐标，关键节点放在照片上可读出的特征比例处（例如 29% 门前框、70% 斜率折点、83% 收进位置）。
3. **交线自然得到（Natural Seams）**：分色线、台阶线、折边线不是事后画上去或强行刻出来的，而是两个闭合体相交或叠放后自然形成的表面交线。`mechharness.form.combine.seam(a, b, tol)` 直接提取这类交线并输出统一的 `mechharness.vision.lines` 格式（`kind="intersection"`），可直接交给 `mechharness.vision.glance.check_named_lines` 与参考线或照片描线对照。

## 和"一张皮"写法的区别

| 维度 | 一张皮（单壳拟合截面表） | 分体 + 命名曲线（本库写法） |
| --- | --- | --- |
| 截面来源 | 从描线点数值拟合出的大表，参数彼此耦合 | 少量带名字和斜率的 `FormCurve`，节点对应照片特征比例 |
| 棱线与台阶 | 靠局部揉点硬捏，容易出现长平削面、局部按瘪或凹沟 | 两个独立闭合体相交，交线与台阶随体位自然生成且处处平滑 |
| 改形与复用 | 改一处斜率常破坏周边截面，无法迁移到新车型/新零件 | 调整 `hump_inset_pct`、`slope_break_u`、`step_length_ratio` 等比例参数即可稳定变形 |
| 视觉检查 | 只能看外轮廓或手工画参考线 | `seam()` 直接产出 `kind="intersection"` 统一线格式，与 `vision.glance` 闭环验证 |

## 原子件清单

| 原子件 | 一句话形体说明 | 预览图（侧 / 正 / 俯 / 三四分） |
| --- | --- | --- |
| [`frustum-interlock`](frustum-interlock/README.md) | 两个圆角棱台嵌合：扁宽竖壁底座配渐宽倒角面，内收圆顶上体骑跨并在 `merge_u` 收进底座，自然生成侧视交线。 | [side](frustum-interlock/previews/side.png) · [front](frustum-interlock/previews/front.png) · [top](frustum-interlock/previews/top.png) · [3/4](frustum-interlock/previews/three_quarter.png) |
| [`stepped-block`](stepped-block/README.md) | 拉伸 + 三点圆弧斜切 + 后伸台阶：车身截面沿 X 拉伸，后端上半部以三点定圆弧削切，下半部向后伸出一级台阶。 | [side](stepped-block/previews/side.png) · [front](stepped-block/previews/front.png) · [top](stepped-block/previews/top.png) · [3/4](stepped-block/previews/three_quarter.png) |
| [`mirror-twin`](mirror-twin/README.md) | 平面镜像孪生体 + 显式例外表：沿指定平面镜像出包围盒严格对称的孪生件，同时声明并校验不镜像的单侧特征（如单侧孔）。 | [side](mirror-twin/previews/side.png) · [front](mirror-twin/previews/front.png) · [top](mirror-twin/previews/top.png) · [3/4](mirror-twin/previews/three_quarter.png) |

## 新件怎么写

在 `methods/form-library/<slug>/` 下按统一结构放置四个部分：

1. **`entry.py`**：
   - `PARAMS`：全部使用比例或相对量（尺度仅保留一个参考量如 `length`，不写死毫米），记录 `default`、`unit`、`range`、`doc`。
   - `CURVES`：返回该件用到的 `FormCurve` 列表（建议不超过 6 条，每条有清晰的 `name` 和 `doc`，支持 `curve.describe()` 输出一句话摘要）。
   - `build(**params) -> dict[str, manifold3d.Manifold]`：用 `SectionBody` 与 `union` / `subtract` / `intersect` 产出命名的闭合 manifold 字典，**不做单壳拟合**。
2. **`checks.py`**：
   - `CASES`：至少包含 1 个名义正例（`expected="pass"`）和 1 个反例（`expected="fail"`，声明失败 `reason`）。
   - `run(case, out_dir) -> dict`：返回统一格式 `{"ok", "status", "coverage", "evidence_path", "reason"}`，并将检查结果写入 `out_dir/check.json`。涉及体间交线的件直接调用 `seam()` 和 `mechharness.vision.glance.check_named_lines`。
3. **`README.md`**：一句话形体说明 + 参数表 + 预览图链接。
4. **`previews/`**：调用 `mechharness.form.export.save_parts(parts, out_dir)` 经 Blender 出 `side.png`、`front.png`、`top.png`、`three_quarter.png` 四张灰模预览并核对非黑、尺寸正确。
