# 机构库

从需求找机构时，先记录固定件、活动件、轴的方向、两端状态和可用空间。按这组条件查机构，接着把选中的接口放到当前装配里，测量轴线、支承长度、运动间隙与装配路径。保留任务原图、来源和实际检查结果。

| 机构 | 当前能做的事 |
| --- | --- |
| 双耳铰链和 C 形止脱件 | [四件原生参数化样件](native/captured_hinge/README.md)。用支承长度、同轴、间隙和五个姿态检查名义装配与退销反例。 |
| 圆杆滑动与伸缩 | 导入 LM8UU 原始 STEP 或编辑 FreeCAD 源文件。用轴承内孔和包络约束圆杆与轴承座，再按任务定义完整滑动副。 |
| G1 车身凹座中的正交双轴转块 | [五件原生参数化样件](native/recessed_double_axis/README.md)。名义姿态、端口和两轴搭接已测，另有退销反例。原专利图 2、图 4 供结构参考。 |
| 有闸舌的可逆直线对接 | [原生插舌与闸门](native/reversible_dock/README.md)（兼容入口在 [examples/reversible_dock](../../examples/reversible_dock/README.md)）。开闸后连续插入及反向取出，落闸后验证轴向阻挡，含错误顺序和未就座反例。 |
| 燕尾滑槽、齿轮、四连杆、翻盖锁扣、球铰与止挡 | 用目录中的上游源代码或论文截面选结构。 |
| 八角定位关节 | 分别考虑八个刚性装配方向与就地弹性分度。前者需要轴向退出空间，后者需要弹性扣齿及释放动作。弹性装入与轴向保持可参考论文图 20，八角分度尚无跑过的样件。[SIGGRAPH 多轴拼块论文](https://web.engr.oregonstate.edu/~mjb/cs550/Projects/Papers/CTwistyJoints.pdf) |

## 从检查结果回到设计

在原生铰链里，叉座两耳承托销轴，中间活动环绕同一轴旋转。销底的帽沿和销顶槽中的 C 形件给出轴向挡面。名义病例在五个角度检查四个零件的每一对和三段轴孔的搭接。反例用一根无帽销沿轴上移 4 mm，保留两个工作姿态中的同轴配合关系，减少下耳实际支承。用无帽销是为了让失败只来自支承不足：带帽的销上移后，销帽会嵌进下耳，碰撞检查会顺带报错，反例就不再只测一件事。选型时可以用它识别仅看关节轴线容易漏掉的几何问题。止脱强度、装扣路径与连续碰撞需要独立验证。

对于 G1 肩部，从固定躯干凹座到转块再到活动臂，画出两条轴及各自承托面。先核对转块能藏入合拢位置，再测翻折外壳和车轮扫掠。照片里遮住的装法和公差作为设计参数记录。对照证据见 [G1 原始专利](https://patents.google.com/patent/US4516948A/en)。

## 按用途找机构

`uses` 是固定词表。查询完整用途词时只匹配 `uses`。其他查询仍可用名称、关键词和简介检索。搜索结果包含用途，`tier` 可以进一步筛选。

| 用途 | 含义 |
| --- | --- |
| 收纳 | 把零件收入现有壳体或收拢在本体旁 |
| 翻折 | 绕固定轴展开、折起或翻面 |
| 滑动遮盖 | 用直线位移遮住或露出另一区域 |
| 关节换位 | 切换关节中心的位置 |
| 单向限位 | 允许向一侧弯曲并约束反向运动 |
| 可拆 | 在设计的装配路径上移除并装回零件 |
| 两轴关节 | 提供两条独立转轴 |
| 末端切换 | 在不同用途的末端形态之间切换 |
| 直线导向 | 约束零件沿一条线移动 |
| 同步联动 | 把多个运动坐标按几何或传动关系耦合 |
| 轴向止脱 | 阻止零件沿装配轴退出 |
| 轴向旋转 | 使零件绕自身纵轴转动 |

```python
from mechharness.mechanism_library import action

result = action("search", {"query": "收纳", "tier": "reference"})
for item in result["entries"]:
    print(item["id"], item["title"], item["uses"])
details = action("get", {"id": "reference.demo3-hatch-stowed-head"})["entry"]
```

卡布达 demo3 的 10 项机构用 `reference` 收录。详情给出源文件、建模函数、关节表、限用条件，以及有记录时的量测。关节表和建模参数放在 `declared_ranges`，量测放在 `measured_ranges`。状态为「demo 级，未做反例」。运行 `verify` 返回 `not_checked`。本机来源见[目录](catalog.json)。

## 重跑

在 Harness 仓库目录使用配置好的 Python 环境。以下调用分别检索、检查整个原生样件和量测导入资产。传入 `output_dir` 可收集原生 STEP、碰撞记录、轴孔量测和装配渲染。

```python
from mechharness.mechanism_library import action

search = action("search", {"query": "滑轨"})
hinge = action("verify", {"id": "native.captured-hinge", "case": "all", "output_dir": "runs/mechanism-library", "render": True})
shoulder = action("verify", {"id": "native.recessed-double-axis", "case": "all", "output_dir": "runs/mechanism-library"})
dock = action("verify", {"id": "native.reversible-dock", "case": "all", "output_dir": "runs/mechanism-library"})
bearing = action("verify", {"id": "freecad.lm8uu"})
```

三个原生样件的 `case` 取值相同：`nominal` 只验名义件；单个反例名或 `bad` 验反例；`all` 两者都验。`all` 的通过条件是名义件的全部检查通过，并且每个反例都以它声明的原因失败、其余检查照常通过。反例因为别的原因失败，`all` 不算通过。单独验证反例会如实返回失败，并给出 `matches_expected`。刚性配合声明了 `axis_sense`，零件装反 180° 会被判为失败。目录可通过 `library_path` 指向另一份随附件复制的 `catalog.json` 所在目录。收录中的三个级别是可链接的参考、已检查的本地源资产、可生成和验证装配的原生模板。新增资产时记录一份固定版本、作者与许可文件、原始坐标与单位、已验证的接口和证据。已导入的轴承与许可在 [资产目录](assets/freecad-lm8uu/ATTRIBUTION.md)。

## 条目格式与复用

每个原生原子件目录 `methods/mechanism-library/native/<slug>/` 统一包含三个文件，并在 `catalog.json` 的 `files` 字段中登记 `{"entry", "checks", "readme"}`：

- `entry.py`：
  - `PARAMS`：`参数名 -> {"default", "unit", "range": [lo, hi], "doc"}`；
  - `build_parts(prefix: str = "", **params) -> dict`：返回标准 scene 片段 `{"definitions", "instances", "relations", "drivers", "states"}`（及可选的 `mates`/`modes`/`transitions`），所有 id 与引用统一加 `prefix`；
  - `PORTS`：安装端口表，`端口名 -> {"instance": <未加前缀的实例 id>, "position": [x, y, z], "axis": [x, y, z], "ref": [x, y, z]}`；
  - `INTERFACE`：一句话说明对外提供的运动与行程。
- `checks.py`：
  - `CASES`：`case 名 -> {"params": {...}, "expected": "pass" | "fail", "reason": <反例失败原因关键字或 None>}`，至少含一个名义正例和一个反例；
  - `run(case_name, output_dir) -> dict`：返回统一结果 `{"ok", "status", "coverage", "evidence_path", "reason"}`（`status ∈ {pass, fail, not_checked, error}`）。
- `README.md`：机构说明，以及参数、端口与正反例清单。

外部装配脚本通过 `instantiate(entry_id, prefix, params=None, at_port=None)` 与 `merge(*fragments)` 复用库条目。`instantiate` 会校验参数范围、将端口对齐到目标位姿，并把用到的 `entry.py`、`checks.py` 自动计入 build 缓存指纹与源码快照；`merge` 遇到重复 id 时直接报错并列出所有冲突 id。完整示例见 [examples/two_hinges/build.py](../../examples/two_hinges/build.py)：

```python
from mechharness.mechanism_library import instantiate, merge

def build() -> dict:
    left = instantiate(
        "native.captured-hinge",
        prefix="left_",
        at_port={
            "port": "axis",
            "position": [0.0, 0.0, 0.0],
            "axis": [0.0, 0.0, 1.0],
            "ref": [1.0, 0.0, 0.0],
        },
    )
    right = instantiate(
        "native.captured-hinge",
        prefix="right_",
        at_port={
            "port": "axis",
            "position": [40.0, 0.0, 0.0],
            "axis": [1.0, 0.0, 0.0],
            "ref": [0.0, 1.0, 0.0],
        },
    )
    return merge(left, right)
```
